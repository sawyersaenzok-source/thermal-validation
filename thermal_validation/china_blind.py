"""Blind checks for the four Gate A plants: outlines, then ECOSTRESS nights. Rules in PLAN.md 2.8.

No generation data is read anywhere in this file.
Run: python -m thermal_validation.china_blind outlines   (writes config/china_outlines.npz; refuses to overwrite)
     python -m thermal_validation.china_blind download   (needs EARTHDATA_TOKEN)
     python -m thermal_validation.china_blind nights
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import requests
from dotenv import load_dotenv
from rasterio.warp import Resampling, reproject
from scipy import ndimage

from thermal_validation import ecostress as eco
from thermal_validation.china_gate_a import INDEX, PLANTS, average, fixed_water, geometry, load, plume, summer
from thermal_validation.china_scope import PX_KM2, largest_patch
from thermal_validation.ecostress_score import sun_elevation, why_dropped

KEYS = ["laizhou", "qingdao", "binhai", "changsha"]
OUTLINES = Path("config/china_outlines.npz")
ROOT = Path("data/ecostress_china")
MIN_PX_KM2 = 10 * 0.07**2


def plant(key):
    return pd.read_csv("data/china/plants_1gw.csv").set_index("plant").loc[PLANTS[key] + " Power Station"]


def target_of(mean, hot):
    """Core of the patch: at or above half its 95th percentile warmth, and never below 1 C."""
    core = largest_patch(hot & (np.nan_to_num(mean, nan=-9) >= max(1.0, np.nanpercentile(mean[hot], 95) / 2)))
    return core if core.sum() * PX_KM2 >= MIN_PX_KM2 else hot


def background_of(mean, target):
    """Same water, 2 to 6 km from the target, close to the water median."""
    d = ndimage.distance_transform_edt(~target) * 0.03
    return np.isfinite(mean) & (np.abs(np.nan_to_num(mean, nan=9)) <= 0.5) & (d >= 2) & (d <= 6)


def placebo_of(background, water, target):
    """A compact, target-sized piece of background at the target's typical distance from land."""
    shore = ndimage.distance_transform_edt(water)
    want, n = np.median(shore[target]), int(target.sum())
    off = np.where(background, np.abs(shore - want), np.inf)
    r, c = np.indices(water.shape)
    near = np.argwhere(off <= off.min() + 2)
    best, score = None, np.inf
    for y, x in near[:: max(1, len(near) // 200)]:
        dist = np.where(background, np.hypot(r - y, c - x), np.inf)
        pick = np.zeros(water.size, bool)
        pick[np.argsort(dist, axis=None)[:n]] = True
        pick = pick.reshape(water.shape)
        s = np.abs(shore[pick] - want).mean() + dist[pick].max() / 10
        if s < score:
            best, score = pick, s
    return best


def outlines() -> None:
    if OUTLINES.exists():
        raise SystemExit("Outlines are already drawn. They are not redrawn.")
    idx, out = pd.read_csv(INDEX), {}
    for key in KEYS:
        p, files = plant(key), idx[(idx.key == key) & idx.ok].file
        scenes, b, crs = load(files, True)
        mean = average(scenes)
        _, km = geometry(b, crs, mean.shape, p.lon, p.lat)
        t = target_of(mean, plume(mean, scenes, km)[0])
        bg = background_of(mean, t)
        pl = placebo_of(bg, fixed_water(files), t)
        bg &= ~pl
        out |= {f"{key}_target": t, f"{key}_background": bg, f"{key}_placebo": pl,
                f"{key}_grid": np.array([b.left, b.top, crs.to_epsg()], float)}
        print(key, *(f"{n} {m.sum() * PX_KM2:.2f} km2" for n, m in (("target", t), ("background", bg), ("placebo", pl))),
              f"target mean {np.nanmean(mean[t]):.1f} C")
    np.savez_compressed(OUTLINES, **out)


def download() -> None:
    load_dotenv()
    token = os.environ["EARTHDATA_TOKEN"]
    eco.OUT, eco.PERIOD = ROOT, "2019-01-01T00:00:00Z,2022-12-31T23:59:59Z"
    ROOT.mkdir(parents=True, exist_ok=True)
    names = ["qa_20250423-present.txt", "obst_all_sort.txt"]
    listing = requests.get(f"{eco.DOCS}/", timeout=60)
    print("location files:", names, "| listing status", listing.status_code)
    flags = eco.location_flags(requests.get(f"{eco.DOCS}/{names[0]}", timeout=300).text.splitlines())
    obst = eco.obstructed(requests.get(f"{eco.DOCS}/{names[1]}", timeout=300).text.splitlines())
    parts = []
    for key in KEYS:
        p = plant(key)
        d = eco.latest(eco.granules(p.lon, p.lat)).assign(key=key)
        when = pd.to_datetime(d.t, utc=True)
        d["night"] = [sun_elevation(t, p.lon, p.lat) < 0 for t in when]
        d = d[d.night].copy()
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_USE_HEAD="NO",
                          GDAL_HTTP_HEADERS=f"Authorization: Bearer {token}", GDAL_HTTP_MAX_RETRY=3):
            with ThreadPoolExecutor(24) as ex:
                d["error"] = list(ex.map(lambda g: eco.fetch(g, key, p.lon, p.lat), d.granule))
        ids = list(zip(d.orbit, d.scene))
        d["location"], d["obstructed"] = [flags.get(k, "none") for k in ids], [k in obst for k in ids]
        parts.append(d)
        pd.concat(parts).to_csv(ROOT / "index.csv", index=False)
        print(key, "night scenes", len(d), "failed", int((d.error != "").sum()), "tiles", d.tile.value_counts().to_dict(),
              "location", d.location.value_counts().to_dict(), flush=True)


def on_grid(m, grid, shape, transform, crs):
    """Outline (30 m grid) -> True where over half of an ECOSTRESS pixel is inside."""
    out = np.zeros(shape, "float32")
    reproject(m.astype("float32"), out, src_transform=rasterio.transform.from_origin(grid[0], grid[1], 30, 30),
              src_crs=f"EPSG:{int(grid[2])}", dst_transform=transform, dst_crs=crs, resampling=Resampling.average)
    return out > 0.5


def measure(key, scenes, z) -> pd.DataFrame:
    rows = []
    for s in scenes.itertuples():
        with rasterio.open(ROOT / key / f"{s.granule}.tif") as d:
            k, cloud = d.read()
            m = {n: on_grid(z[f"{key}_{n}"], z[f"{key}_grid"], d.shape, d.transform, d.crs)
                 for n in ("target", "background", "placebo")}
        clear = (cloud == 0) & np.isfinite(k)
        have = {n: np.isfinite(k[v]).mean() for n, v in m.items()}
        row = {"key": key, "orbit": s.orbit, "granule": s.granule, "when": pd.Timestamp(s.t, tz="UTC"), "location": s.location,
               "px": int(m["target"].sum()), "covered": have["target"] + have["background"],
               "reason": why_dropped((cloud == 0)[m["background"]].mean(), (cloud == 0)[m["target"]].mean(),
                                     have["background"], have["target"])}
        if not row["reason"]:
            b = np.median(k[m["background"] & clear])
            row |= {"excess": np.mean(k[m["target"] & clear]) - b, "dT": np.percentile(k[m["target"] & clear], 90) - b}
            if clear[m["placebo"]].mean() >= 0.8:
                row["placebo"] = np.mean(k[m["placebo"] & clear]) - b
        rows.append(row)
    d = pd.DataFrame(rows)
    return d.sort_values("covered").drop_duplicates("orbit", keep="last").sort_values("when")


def night_verdict(d: pd.DataFrame) -> dict:
    u = d[d.reason == ""]
    show = u.excess >= 1.0
    s = u.when.dt.month.map(summer).astype(bool)
    out = {"usable": len(u), "shown": int(show.sum()), "shown_summer": int((show & s).sum()), "shown_winter": int((show & ~s).sum()),
           "excess": u.excess.median(), "placebo": u.placebo.median() if "placebo" in u else np.nan}
    out["pass"] = bool(len(u) >= 6 and show.mean() >= 2 / 3 and (show & s).any() and (show & ~s).any()
                       and out["excess"] > out["placebo"])
    return out


def nights() -> None:
    z = np.load(OUTLINES)
    idx = pd.read_csv(ROOT / "index.csv", dtype={"orbit": str, "scene": str, "error": str}, keep_default_na=False)
    idx = idx[idx.error == ""]
    good = idx[idx.location.isin(["Best", "Good"]) & (idx.obstructed.astype(str) == "False")]
    for title, sel, name in (("MAIN: location Best or Good", good, "nights"), ("SECONDARY: every night scene", idx, "nights_all")):
        obs = pd.concat([measure(k, g, z) for k, g in sel.groupby("key", sort=False)])
        obs.to_csv(f"data/china/{name}.csv", index=False)
        print(f"\n{title}\n", pd.DataFrame({k: night_verdict(g) for k, g in obs.groupby("key", sort=False)}).T.to_string())
        print(obs.assign(reason=obs.reason.replace("", "usable")).groupby("key").reason.value_counts().unstack(fill_value=0).to_string())


if __name__ == "__main__":
    {"outlines": outlines, "download": download, "nights": nights}[sys.argv[1]]()
