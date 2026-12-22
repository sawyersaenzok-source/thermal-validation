"""Data center Gate 0, step 3: is any heat difference visible? Three sites only, all left out of any later test.

Sites, chosen before any image was opened:
  DC03 Microsoft Goodyear + Stream Phoenix (AZ): running since 2023 (Epoch estimate).
  DC52 CoreWeave Muskogee (OK): Building 1 shell finished by June 2026, not yet running (Epoch, 2026-06-13).
  PLACEBO: largest OpenStreetMap warehouse 3-10 km from DC03 (way 687857174, 8.9 ha).
Target = Epoch "Building" + "Cooling" outlines (placebo: the warehouse). Background = pixels 250-1000 m from the
target, away from any of the site's outlined features. dT = 90th percentile target minus median background, as in
the power plant study. Pass kept if target and background are each >= 80% clear.
Landsat 8/9 by day, 2019-01 to 2026-11, scene cloud under 40% (fewer downloads). ECOSTRESS at night only, 2018-07
to 2026-11, location flag Best or Good. Descriptive only: nothing is scored.
Run: python -m thermal_validation.dc_sanity
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import pystac_client
import rasterio
import requests
from dotenv import load_dotenv
from rasterio.features import rasterize
from rasterio.warp import transform as warp_xy, transform_geom
from rasterio.windows import Window, from_bounds
from scipy.ndimage import distance_transform_edt

from thermal_validation import ecostress as eco
from thermal_validation import imagery
from thermal_validation.ecostress_score import sun_elevation
from thermal_validation.outlines import is_clear

D = Path("data/datacenters")
OSM_WAY = 687857174
SITES = {"DC03": "running", "DC52": "construction", "PLACEBO": "placebo"}
TARGET_TYPES = {"Building", "Cooling"}
MIN_CLEAR = 0.8


def placebo_feature() -> dict:
    path = D / "placebo_outline.geojson"
    if not path.exists():
        q = f"[out:json];way({OSM_WAY});out geom tags;"
        e = requests.post("https://overpass-api.de/api/interpreter", data={"data": q},
                          headers={"User-Agent": "research-script"}, timeout=120).json()["elements"][0]
        ring = [[p["lon"], p["lat"]] for p in e["geometry"]]
        path.write_text(json.dumps({"type": "Feature", "properties": {"type": "Building", "osm": e["tags"]},
                                    "geometry": {"type": "Polygon", "coordinates": [ring]}}))
    return json.loads(path.read_text())


def site_features() -> dict:
    g = json.loads((D / "outlines.geojson").read_text())["features"]
    out = {s: [f for f in g if f["properties"]["site_id"] == s] for s in SITES if s != "PLACEBO"}
    out["PLACEBO"] = [placebo_feature()]
    return out


def centre(feats) -> tuple[float, float]:
    tgt = [f for f in feats if f["properties"]["type"] in TARGET_TYPES]
    pts = np.array([p for f in tgt for p in f["geometry"]["coordinates"][0]])
    return float(pts[:, 0].mean()), float(pts[:, 1].mean())


def masks(feats, crs, shape, transform) -> tuple[np.ndarray, np.ndarray]:
    def burn(fs):
        geoms = [transform_geom("EPSG:4326", crs, f["geometry"]) for f in fs]
        return rasterize(geoms, out_shape=shape, transform=transform, fill=0, default_value=1).astype(bool) if geoms \
            else np.zeros(shape, bool)
    px = abs(transform.a)
    tgt = burn([f for f in feats if f["properties"]["type"] in TARGET_TYPES])
    dist = distance_transform_edt(~tgt) * px
    away = distance_transform_edt(~burn(feats)) * px > 60
    return tgt, (dist >= 250) & (dist <= 1000) & away


def landsat_rows(sid, feats, lon, lat) -> list[dict]:
    imagery.OUT, imagery.BANDS = D / "imagery", ["lwir11", "qa_pixel"]
    cl = pystac_client.Client.open(imagery.STAC)
    items = [i for i in cl.search(collections=["landsat-c2-l2"], intersects={"type": "Point", "coordinates": [lon, lat]},
                                  datetime="2019-01-01/2026-11-30",
                                  query={"platform": {"in": ["landsat-8", "landsat-9"]}, "eo:cloud_cover": {"lt": 40}}).items()
             if i.properties["landsat:collection_category"] == "T1"]
    with ThreadPoolExecutor(16) as ex:
        idx = list(ex.map(lambda i: imagery.fetch_scene(i, sid, lon, lat), items))
    rows = []
    for r in idx:
        if r["error"]:
            rows.append(dict(site=sid, sensor="landsat", t=r["datetime"], reason="download " + r["error"]))
            continue
        with rasterio.open(r["file"]) as src:
            st, qa = src.read(1), src.read(2)
            tgt, bg = masks(feats, src.crs, src.shape, src.transform)
        k = imagery.st_kelvin(st)
        clear = is_clear(qa) & np.isfinite(k)
        rows.append(measure(sid, "landsat", r["datetime"], r["path"], k, clear, tgt, bg))
    return rows


def fetch_eco(granule: str, sid: str, lon: float, lat: float) -> str:
    """As ecostress.fetch, but off-tile pixels get cloud = 2, so they aren't mistaken for cloud.
    Codes: cloud 1 = NASA cloud (temperature blanked); 0 with no temperature = off-swath; 2 = off-tile."""
    path, err = eco.OUT / sid / f"{granule}.tif", ""
    if path.exists():
        return ""
    for attempt in range(4):
        try:
            layers = []
            for band in ("LST", "cloud"):
                with rasterio.open(f"{eco.DATA}/{granule}/{granule}_{band}.tif") as src:
                    if not layers:
                        (x,), (y,) = warp_xy("EPSG:4326", src.crs, [lon], [lat])
                        w = from_bounds(x - imagery.HALF_M, y - imagery.HALF_M, x + imagery.HALF_M, y + imagery.HALF_M,
                                        src.transform)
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


def eco_rows(sid, feats, lon, lat, flags, token) -> list[dict]:
    eco.OUT, eco.DROP_TILES, eco.PERIOD = D / "ecostress_v2", set(), "2018-07-01T00:00:00Z,2026-11-30T23:59:59Z"
    d = eco.latest(eco.granules(lon, lat))
    d["when"] = pd.to_datetime(d.t, format="%Y%m%dT%H%M%S")
    d["location"] = [flags.get((o, s), "none") for o, s in zip(d.orbit, d.scene)]
    d = d[np.array([sun_elevation(x, lon, lat) < 0 for x in d.when]) & d.location.isin(["Best", "Good"]).to_numpy()]
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_USE_HEAD="NO",
                      GDAL_HTTP_HEADERS=f"Authorization: Bearer {token}", GDAL_HTTP_MAX_RETRY=3):
        with ThreadPoolExecutor(16) as ex:
            d["error"] = list(ex.map(lambda g: fetch_eco(g, sid, lon, lat), d.granule))
    rows = []
    for r in d.itertuples():
        if r.error:
            rows.append(dict(site=sid, sensor="eco_night", t=str(r.when), orbit=r.orbit, reason="download " + r.error))
            continue
        with rasterio.open(eco.OUT / sid / f"{r.granule}.tif") as src:
            k, cloud = src.read()
            tgt, bg = masks(feats, src.crs, src.shape, src.transform)
        rows.append(measure(sid, "eco_night", str(r.when), r.orbit, k, (cloud == 0) & np.isfinite(k), tgt, bg,
                            valid=np.isfinite(k) | (cloud == 1)))
    return rows


def measure(sid, sensor, t, key, k, clear, tgt, bg, valid=None) -> dict:
    """valid: pixels the sensor imaged (ECOSTRESS fills off-swath pixels as cloud, which is not cloud)."""
    row = dict(site=sid, sensor=sensor, t=t, orbit=key, px=int(tgt.sum()),
               target_clear=clear[tgt].mean(), bg_clear=clear[bg].mean(), reason="")
    if valid is not None and min(valid[tgt].mean(), valid[bg].mean()) < MIN_CLEAR:
        row["reason"] = "not imaged"
    elif row["target_clear"] < MIN_CLEAR or row["bg_clear"] < MIN_CLEAR:
        row["reason"] = "cloud"
        return row
    b = np.median(k[bg & clear])
    return row | dict(bg_k=b, dT=np.nanpercentile(np.where(clear, k, np.nan)[tgt], 90) - b)


def main() -> None:
    load_dotenv()
    feats = site_features()
    which = sys.argv[1:] or list(SITES)
    qa = D / "eco_location_qa.txt"
    if not qa.exists():
        qa.write_text(requests.get(f"{eco.DOCS}/qa_20250423-present.txt", timeout=600).text, encoding="utf8")
    flags = eco.location_flags(qa.read_text(encoding="utf8").splitlines())
    rows = []
    for sid in which:
        lon, lat = centre(feats[sid])
        rows += landsat_rows(sid, feats[sid], lon, lat)
        rows += eco_rows(sid, feats[sid], lon, lat, flags, os.environ["EARTHDATA_TOKEN"])
    d = pd.DataFrame(rows)
    d["t"] = pd.to_datetime(d.t, utc=True, format="mixed").dt.tz_convert(None)
    # one observation per site per pass: adjacent Landsat rows share a day, ECOSTRESS scenes share an orbit
    d["pass"] = np.where(d.sensor == "landsat", d.t.dt.strftime("%Y-%m-%d"), d.orbit.astype(str))
    d["cover"] = d.target_clear.fillna(0) + d.bg_clear.fillna(0)
    d = d.sort_values("cover").drop_duplicates(["site", "sensor", "pass"], keep="last").sort_values("t")
    d.to_csv(D / f"sanity_obs_{'_'.join(which)}.csv", index=False)
    print(d.groupby(["site", "sensor"]).agg(n=("t", "size"), kept=("dT", "count"), dT_median=("dT", "median")))


if __name__ == "__main__":
    main()
