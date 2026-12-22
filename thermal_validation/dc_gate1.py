"""Data center Gate 1: does any running campus show night heat? Rules: PLAN.md 2.13, Gate 1 (locked before download).

Steps, each its own command:
  python -m thermal_validation.dc_gate1 select   sites and warehouse placebos, from metadata only
  python -m thermal_validation.dc_gate1 fetch    ECOSTRESS night crops (site and placebo windows)
  python -m thermal_validation.dc_gate1 score    once; refuses to run again
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import requests
from dotenv import load_dotenv
from rasterio.features import rasterize
from rasterio.warp import transform as warp_xy, transform_geom
from rasterio.windows import Window, from_bounds
from scipy.ndimage import distance_transform_edt

from thermal_validation import ecostress as eco
from thermal_validation.ecostress_score import sun_elevation

D = Path("data/datacenters/gate1")
SITES_CSV = Path("config/datacenters.csv")
OUTLINES = Path("config/datacenter_outlines.geojson")
SELECTION = Path("config/dc_gate1_sites.csv")
PLACEBOS = Path("config/dc_gate1_placebos.geojson")
SANITY = {"DC03", "DC52"}
GAS_NOW = {"on-site", "nearby"}
LAST_START = "2026-06-01"        # a site needs running time after the 90-day guard
PERIOD = ("2018-07-01", "2026-11-30")
PRE_GUARD, POST_GUARD = pd.Timedelta(days=60), pd.Timedelta(days=90)
RING = (250, 1000)
MIN_CLEAR, MIN_PX, MIN_PASSES = 0.8, 10, 8
TARGET_TYPES = {"Building", "Cooling"}
PLACEBO_TYPES = "warehouse|industrial|commercial|retail|manufacture"


# ---------- selection (metadata only) ----------
def select(sites: pd.DataFrame) -> pd.DataFrame:
    """Half the running campuses (sanity sites out), on-site or nearby gas first, then by planned MW."""
    run = sites[(sites.status == "operational") & ~sites.site_id.isin(SANITY)]
    n = int(np.ceil(len(run) / 2))
    ok = run[run.first_power <= LAST_START].copy()
    ok["gas_first"] = ok.gas.isin(GAS_NOW)
    return ok.sort_values(["gas_first", "planned_mw"], ascending=False).head(n).reset_index(drop=True)


def _area_m2(ring, lat0):
    a = np.array(ring, float)
    x, y = a[:, 0] * 111320 * np.cos(np.radians(lat0)), a[:, 1] * 110540
    return 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))


def pick_placebo(elements, lon, lat, avoid_xy) -> dict | None:
    """Largest OSM building of an ordinary type, 3-15 km away, >= 2 ha, not a data center, >= 1.5 km from any campus."""
    best = None
    k = 111320 * np.cos(np.radians(lat))
    for e in elements:
        tags, g = e.get("tags", {}), e.get("geometry")
        if not g or len(g) < 4 or tags.get("telecom") == "data_center" or "data" in tags.get("name", "").lower():
            continue
        ring = [[p["lon"], p["lat"]] for p in g]
        c = np.array(ring).mean(0)
        dist = np.hypot((c[0] - lon) * k, (c[1] - lat) * 110540)
        near = np.hypot((avoid_xy[:, 0] - c[0]) * k, (avoid_xy[:, 1] - c[1]) * 110540).min()
        a = _area_m2(ring, lat)
        if 3000 <= dist <= 15000 and a >= 20000 and near >= 1500 and (best is None or a > best[0]):
            best = (a, e["id"], ring, tags)
    if best is None:
        return None
    return {"type": "Feature", "properties": {"type": "Building", "osm_way": best[1], "area_ha": round(best[0] / 1e4, 1),
                                              "building": best[3].get("building"), "name": best[3].get("name", "")},
            "geometry": {"type": "Polygon", "coordinates": [best[2]]}}


def run_select() -> None:
    sites = pd.read_csv(SITES_CSV)
    sel = select(sites)
    feats = json.loads(OUTLINES.read_text())["features"]
    allxy = np.array([p for f in feats for p in _flat(f["geometry"]["coordinates"])])
    out = []
    for s in sel.itertuples():
        f = pick_placebo(osm_buildings(s.site_id, s.lon, s.lat), s.lon, s.lat, allxy)
        if f:
            f["properties"]["site_id"] = s.site_id
            out.append(f)
        print(s.site_id, s.entries[:40], f["properties"] if f else "NO PLACEBO", flush=True)
    sel[["site_id", "entries", "state", "planned_mw", "first_power", "date_kind", "gas", "lon", "lat"]].to_csv(SELECTION, index=False)
    PLACEBOS.write_text(json.dumps({"type": "FeatureCollection", "features": out}))


def osm_buildings(sid, lon, lat) -> list:
    """OSM buildings of ordinary types within 15 km, cached per site."""
    path = D / "osm" / f"{sid}.json"
    if not path.exists():
        q = f'[out:json][timeout:120];way["building"~"{PLACEBO_TYPES}"](around:15000,{lat},{lon});out geom tags;'
        servers = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
        for attempt in range(8):
            try:
                r = requests.post(servers[attempt % 2], data={"data": q}, headers={"User-Agent": "research-script"},
                                  timeout=240)
                if r.ok and r.text.startswith("{"):
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(r.text, encoding="utf8")
                    break
            except requests.RequestException:
                pass
            time.sleep(15 * (attempt + 1))
        else:
            raise RuntimeError(f"Overpass failed for {sid}")
        time.sleep(5)
    return json.loads(path.read_text(encoding="utf8"))["elements"]


def _flat(c):
    return [c[:2]] if isinstance(c[0], (int, float)) else [p for x in c for p in _flat(x)]


# ---------- fetch ----------
def windows_for(site_feats, placebo) -> dict:
    """Half-widths (m): the outline's reach from its centre plus the 1 km ring and a margin."""
    out = {}
    for name, fs in (("site", site_feats), ("placebo", [placebo] if placebo else [])):
        if not fs:
            continue
        pts = np.array([p for f in fs for p in _flat(f["geometry"]["coordinates"])])
        lon, lat = pts.mean(0)
        reach = np.hypot((pts[:, 0] - lon) * 111320 * np.cos(np.radians(lat)), (pts[:, 1] - lat) * 110540).max()
        out[name] = (float(lon), float(lat), float(reach + RING[1] + 500))
    return out


def fetch_crop(granule: str, key: str, lon: float, lat: float, half: float) -> str:
    """Crop of LST + cloud. Cloud codes: 1 NASA cloud; 0 with no temperature = off-swath; 2 = off-tile."""
    path, err = D / "eco" / key / f"{granule}.tif", ""
    if path.exists():
        return ""
    for attempt in range(4):
        try:
            layers = []
            for band in ("LST", "cloud"):
                with rasterio.open(f"{eco.DATA}/{granule}/{granule}_{band}.tif") as src:
                    if not layers:
                        (x,), (y,) = warp_xy("EPSG:4326", src.crs, [lon], [lat])
                        w = from_bounds(x - half, y - half, x + half, y + half, src.transform)
                        w = Window(round(w.col_off), round(w.row_off), round(w.width), round(w.height))
                        crs, tr = src.crs, src.window_transform(w)
                    layers.append(src.read(1, window=w, boundless=True, fill_value=np.nan if band == "LST" else 2)
                                  .astype("float32"))
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".part")
            with rasterio.open(tmp, "w", driver="GTiff", width=w.width, height=w.height, count=2, dtype="float32",
                               crs=crs, transform=tr, compress="deflate", nodata=np.nan) as dst:
                dst.write(np.stack(layers))
            os.replace(tmp, path)
            return ""
        except Exception as e:  # never print e: its text can hold signed links
            err = type(e).__name__
            time.sleep(3 * (attempt + 1))
    return err


def night_granules(lon, lat, flags) -> pd.DataFrame:
    eco.DROP_TILES, eco.PERIOD = set(), f"{PERIOD[0]}T00:00:00Z,{PERIOD[1]}T23:59:59Z"
    for attempt in range(5):  # the catalog sometimes drops the connection
        try:
            names = eco.granules(lon, lat)
            break
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(20 * (attempt + 1))
    d = eco.latest(names)
    d["when"] = pd.to_datetime(d.t, format="%Y%m%dT%H%M%S")
    d["location"] = [flags.get((o, s), "none") for o, s in zip(d.orbit, d.scene)]
    night = np.array([sun_elevation(t, lon, lat) < 0 for t in d.when])
    return d[night & d.location.isin(["Best", "Good"]).to_numpy()].reset_index(drop=True)


def run_fetch(ids: list[str]) -> None:
    load_dotenv()
    token = os.environ["EARTHDATA_TOKEN"]
    qa = Path("data/datacenters/eco_location_qa.txt")
    flags = eco.location_flags(qa.read_text(encoding="utf8").splitlines())
    sel = pd.read_csv(SELECTION)
    feats = json.loads(OUTLINES.read_text())["features"]
    plac = {f["properties"]["site_id"]: f for f in json.loads(PLACEBOS.read_text())["features"]}
    for s in sel[sel.site_id.isin(ids) if ids else slice(None)].itertuples():
        win = windows_for([f for f in feats if f["properties"]["site_id"] == s.site_id], plac.get(s.site_id))
        g = night_granules(*win["site"][:2], flags)
        D.mkdir(parents=True, exist_ok=True)
        g.to_csv(D / f"{s.site_id}_granules.csv", index=False)
        jobs = [(gr, f"{s.site_id}_{k}", *v) for gr in g.granule for k, v in win.items()]
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_USE_HEAD="NO",
                          GDAL_HTTP_HEADERS=f"Authorization: Bearer {token}", GDAL_HTTP_MAX_RETRY=3):
            with ThreadPoolExecutor(16) as ex:
                errs = list(ex.map(lambda j: fetch_crop(*j), jobs))
        print(s.site_id, "granules", len(g), "crops", len(jobs), "failed", sum(bool(e) for e in errs), flush=True)


# ---------- measure and score ----------
def masks(target_feats, avoid_feats, crs, shape, transform):
    def burn(fs):
        geoms = [transform_geom("EPSG:4326", crs, f["geometry"]) for f in fs]
        return rasterize(geoms, out_shape=shape, transform=transform, fill=0, default_value=1).astype(bool) \
            if geoms else np.zeros(shape, bool)
    px = abs(transform.a)
    tgt = burn(target_feats)
    dist = distance_transform_edt(~tgt) * px
    away = distance_transform_edt(~burn(avoid_feats)) * px > 60
    return tgt, (dist >= RING[0]) & (dist <= RING[1]) & away


_MASKS: dict = {}


def measure(path, target_feats, avoid_feats) -> dict:
    with rasterio.open(path) as src:
        k, c = src.read()
        key = (id(target_feats), id(avoid_feats), src.crs.to_string(), tuple(src.transform)[:6], src.shape)
        if key not in _MASKS:  # same grid, same outlines: same masks (speed only)
            _MASKS[key] = masks(target_feats, avoid_feats, src.crs, src.shape, src.transform)
        tgt, bg = _MASKS[key]
    imaged = np.isfinite(k) | (c == 1)
    clear = np.isfinite(k) & (c == 0)
    row = dict(px=int(tgt.sum()), target_clear=clear[tgt].mean() if tgt.any() else np.nan,
               bg_clear=clear[bg].mean(), reason="")
    if not tgt.any() or min(imaged[tgt].mean(), imaged[bg].mean()) < MIN_CLEAR:
        row["reason"] = "not imaged"
    elif row["target_clear"] < MIN_CLEAR or row["bg_clear"] < MIN_CLEAR:
        row["reason"] = "cloud"
    else:
        b = np.median(k[bg & clear])
        row |= dict(bg_k=b, dT=float(np.mean(k[tgt & clear]) - b))
    return row


def season_adjust(d: pd.DataFrame, fit: pd.Series) -> pd.Series:
    """Residual dT after day of year and background temperature (plus hour if >= 30 fitting passes), fitted on fit rows."""
    doy = 2 * np.pi * d.when.dt.day_of_year / 365.25
    hr = 2 * np.pi * (d.solar_hour / 24)
    cols = [np.ones(len(d)), np.sin(doy), np.cos(doy), (d.bg_k - d.bg_k[fit].mean()) / d.bg_k[fit].std()]
    if fit.sum() >= 30:
        cols += [np.sin(hr), np.cos(hr)]
    X = np.column_stack(cols)
    if fit.sum() < 15:
        return d.dT - d.dT[fit].median()
    beta, *_ = np.linalg.lstsq(X[fit.to_numpy()], d.dT[fit].to_numpy(), rcond=None)
    return d.dT - X @ beta


def auc(pos, neg) -> float:
    pos, neg = np.asarray(pos), np.asarray(neg)
    if not len(pos) or not len(neg):
        return np.nan
    return float(((pos[:, None] > neg[None, :]) + 0.5 * (pos[:, None] == neg[None, :])).mean())


def score_one(d: pd.DataFrame, first_power: str, rng) -> dict:
    """d: usable passes of one target (when, dT, bg_k, solar_hour). AUC of running vs pre-operation, season-adjusted."""
    fp = pd.Timestamp(first_power)
    pre = d.when < fp - PRE_GUARD
    run = d.when >= fp + POST_GUARD
    out = dict(n_pre=int(pre.sum()), n_run=int(run.sum()), n_late=int((pre & (d.when >= fp - pd.Timedelta(days=365))).sum()))
    if out["n_pre"] < MIN_PASSES or out["n_run"] < MIN_PASSES:
        return out | dict(auc=np.nan)
    r = season_adjust(d, pre)
    a, b = r[run].to_numpy(), r[pre].to_numpy()
    out["auc"] = auc(a, b)
    out["shift_k"] = float(np.median(a) - np.median(b))
    boots = [auc(rng.choice(a, len(a)), rng.choice(b, len(b))) for _ in range(1000)]
    out["lo"], out["hi"] = np.percentile(boots, [2.5, 97.5])
    both, n = np.r_[a, b], len(a)
    perm = [auc(*np.split(rng.permutation(both), [n])) for _ in range(2000)]
    out["p"] = float((np.sum(np.array(perm) >= out["auc"]) + 1) / 2001)
    late = pre & (d.when >= fp - pd.Timedelta(days=365))
    out["auc_vs_late"] = auc(a, r[late]) if late.sum() >= MIN_PASSES else np.nan
    return out


def run_score() -> None:
    res = D / "results.csv"
    if res.exists():
        raise SystemExit(f"{res} exists: Gate 1 is scored once")
    sel = pd.read_csv(SELECTION)
    feats = json.loads(OUTLINES.read_text())["features"]
    plac = {f["properties"]["site_id"]: f for f in json.loads(PLACEBOS.read_text())["features"]}
    rng = np.random.default_rng(0)
    rows, obs = [], []
    for s in sel.itertuples():
        mine = [f for f in feats if f["properties"]["site_id"] == s.site_id]
        g = pd.read_csv(D / f"{s.site_id}_granules.csv", parse_dates=["when"])
        targets = {"site": [f for f in mine if f["properties"]["type"] in TARGET_TYPES]}
        gen = [f for f in mine if f["properties"]["type"] == "Power generator"]
        if gen:
            targets["generators"] = gen
        if s.site_id in plac:
            targets["placebo"] = [plac[s.site_id]]
        for name, tf in targets.items():
            key = f"{s.site_id}_{'placebo' if name == 'placebo' else 'site'}"
            avoid = feats if name != "placebo" else feats + tf
            _MASKS.clear()  # keys use object ids, which can be reused once a list is freed
            m = []
            for r in g.itertuples():
                p = D / "eco" / key / f"{r.granule}.tif"
                if p.exists():
                    m.append(dict(site_id=s.site_id, target=name, granule=r.granule, orbit=r.orbit, when=r.when,
                                  **measure(p, tf, avoid)))
            m = pd.DataFrame(m)
            if m.empty:
                rows.append(dict(site_id=s.site_id, name=s.entries, target=name, auc=np.nan, note="no crops"))
                continue
            m["cover"] = m.target_clear.fillna(0) + m.bg_clear.fillna(0)
            m = m.sort_values("cover").drop_duplicates("orbit", keep="last").sort_values("when")  # one per orbit
            lon = s.lon
            m["solar_hour"] = (m.when.dt.hour + m.when.dt.minute / 60 + lon / 15) % 24
            obs.append(m)
            u = m.dropna(subset=["dT"])
            px = int(u.px.median()) if len(u) else 0
            row = dict(site_id=s.site_id, name=s.entries, target=name, gas=s.gas, date_kind=s.date_kind,
                       first_power=s.first_power, px=px, orbits=len(m), usable=len(u),
                       cloud=int((m.reason == "cloud").sum()), not_imaged=int((m.reason == "not imaged").sum()))
            row |= score_one(u, s.first_power, rng) if px >= MIN_PX else dict(auc=np.nan, note="target under 10 px")
            rows.append(row)
            print(row, flush=True)
    pd.concat(obs).to_csv(D / "obs.csv", index=False)
    r = pd.DataFrame(rows)
    r.to_csv(res, index=False)
    verdict(r)


def verdict(r: pd.DataFrame) -> None:
    site, plc = r[r.target == "site"].dropna(subset=["auc"]), r[r.target == "placebo"].dropna(subset=["auc"])
    n = len(site)
    hits = site[(site.auc >= 0.75) & (site.p < 0.05 / max(n, 1))]
    hits = hits[~hits.site_id.isin(plc[plc.auc >= 0.60].site_id)]
    gate = (n >= 6 and site.auc.median() >= 0.70 and (site.auc >= 0.75).mean() >= 1 / 3
            and site.auc.median() > plc.auc.median() and (site.auc >= 0.75).sum() > (plc.auc >= 0.75).sum())
    print(f"\nscored sites {n}; median AUC {site.auc.median():.2f} (placebo {plc.auc.median():.2f}); "
          f"sites >= 0.75: {(site.auc >= 0.75).sum()} (placebo {(plc.auc >= 0.75).sum()})")
    print("per-site heat:", list(hits.site_id) or "none")
    print("GATE 1:", "PASS" if gate else "FAIL", "| track:",
          "continue" if gate else ("stop; per-site leads for the user" if len(hits) else "close"))


if __name__ == "__main__":
    step = sys.argv[1]
    {"select": run_select, "fetch": lambda: run_fetch(sys.argv[2:]), "score": run_score}[step]()
