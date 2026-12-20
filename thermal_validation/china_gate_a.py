"""Gate A: do the named Chinese plants show a warm plume? Rules in PLAN.md 2.8.

Uses Landsat only, 2019-2022. No generation data is read anywhere in this file.
Run: python -m thermal_validation.china_gate_a download
     python -m thermal_validation.china_gate_a score       (first rule)
     python -m thermal_validation.china_gate_a rescore     (amended rule: water area fixed from many dates)
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import pystac_client
import rasterio
from rasterio.warp import transform as warp_xy

from thermal_validation.china_scope import PX_KM2, erode, largest_patch
from thermal_validation.imagery import STAC, fetch_scene, st_kelvin

PLANTS = {"laizhou": "Huadian Laizhou", "qingdao": "Qingdao", "wuhu": "Wuhu", "changde": "Changde",
          "caojing": "Shanghai Caojing", "binhai": "Yancheng Binhai", "fengsheng": "Shantou Fengsheng",
          "wujing": "Wujing Cogen", "waigaoqiao": "Waigaoqiao", "changsha": "Changsha"}
N, MIN_HALF, MIN_COUNT = 12, 4, 6
MIN_AREA, MIN_C, MAX_KM, SHARE = 0.1, 1.0, 4.0, 2 / 3
INDEX = Path("data/china/gate_a_scenes.csv")


def summer(month: int) -> bool:
    return 4 <= month <= 9


def pick(s: pd.DataFrame, n=N, min_half=MIN_HALF) -> pd.DataFrame:
    """The n clearest scenes, with at least min_half from each half-year."""
    s = s.sort_values("cloud")
    must = pd.concat([s[s.summer].head(min_half), s[~s.summer].head(min_half)])
    return pd.concat([must, s.drop(must.index).head(n - len(must))]).sort_values("date")


def search(client, lon, lat):
    items = list(client.search(collections=["landsat-c2-l2"], intersects={"type": "Point", "coordinates": [lon, lat]},
                               datetime="2019-01-01/2022-12-31", query={"platform": {"in": ["landsat-8", "landsat-9"]}}).items())
    s = pd.DataFrame([{"item": i, "date": i.datetime.date().isoformat(), "cloud": i.properties["eo:cloud_cover"],
                       "summer": summer(i.datetime.month), "tier": i.properties["landsat:collection_category"],
                       "pr": i.properties["landsat:wrs_path"] + i.properties["landsat:wrs_row"]} for i in items])
    s = s[s.tier == "T1"]
    # the path and row with the most scenes under 20% cloud
    best = s[s.cloud < 20].pr.value_counts().index[0]
    return pick(s[s.pr == best].drop_duplicates("date").reset_index(drop=True))


def download() -> None:
    g = pd.read_csv("data/china/plants_1gw.csv").set_index("plant")
    client, rows = pystac_client.Client.open(STAC), []
    for key, name in PLANTS.items():
        p = g.loc[name + " Power Station"]
        s = search(client, p.lon, p.lat)
        with ThreadPoolExecutor(8) as ex:
            got = list(ex.map(lambda i: fetch_scene(i, f"china/gate_a/{key}", p.lon, p.lat), s["item"]))
        s = s.drop(columns="item").assign(key=key, file=[r["file"] for r in got],
                                          ok=[Path(r["file"]).exists() for r in got])
        rows.append(s)
        pd.concat(rows).to_csv(INDEX, index=False)
        print(key, len(s), "scenes, failed", int((~s.ok).sum()), "path/row", s.pr.iloc[0], "cloud max", s.cloud.max(),
              "summer", int(s.summer.sum()), flush=True)


def fixed_water(files, share=0.75) -> np.ndarray:
    """Amended rule: NDWI above 0 on at least `share` of cloud-free looks, 90 m in from the edge."""
    wet, looks = 0, 0
    for f in files:
        with rasterio.open(f) as d:
            q, green, nir = (d.read(i)[:400, :400] for i in (3, 6, 8))
        clear = (q & 0b11111) == 0
        # NDWI > 0 is the same as green reflectance > near-infrared (equal scaling, positive sum)
        wet, looks = wet + (clear & (green > nir)), looks + clear
    return erode((looks >= len(files) / 2) & (wet >= share * np.maximum(looks, 1)))


def load(files, fixed=False):
    """Per scene: water temperature minus that scene's water median (NaN off water), clear mask, optical; plus the grid."""
    out, area = [], fixed_water(files) if fixed else None
    for f in files:
        with rasterio.open(f) as d:
            a, b, crs = d.read()[:, :400, :400], d.bounds, d.crs
        q = a[2]
        clear, water = (q & 0b11111) == 0, area if fixed else erode((q >> 7) & 1 == 1)
        k = np.where(clear & water, st_kelvin(a[0]), np.nan)
        rgb = np.clip((np.moveaxis(a[4:7], 0, 2) * 2.75e-5 - 0.2) / 0.3, 0, 1) ** 0.7
        out.append({"anom": k - np.nanmedian(k) if np.isfinite(k).any() else k, "clear": clear, "water": water, "rgb": rgb})
    return out, b, crs


def average(scenes) -> np.ndarray:
    """Mean anomaly where at least half the scenes have clear water."""
    a = np.stack([s["anom"] for s in scenes])
    n = np.isfinite(a).sum(0)
    m = np.nansum(a, 0) / np.maximum(n, 1)
    return np.where(n >= len(scenes) / 2, m, np.nan)


def plume(mean, scenes, km):
    """Largest warm patch near the plant, and its warmth in each countable scene (NaN if not countable)."""
    hot = largest_patch((np.nan_to_num(mean, nan=-9) >= MIN_C) & (km <= MAX_KM))
    per = [np.nanmean(s["anom"][hot]) if hot.any() and np.isfinite(s["anom"][hot]).mean() >= 0.8 else np.nan for s in scenes]
    return hot, np.array(per)


def verdict(area, per, is_summer) -> dict:
    ok = np.isfinite(per)
    show = ok & (np.nan_to_num(per, nan=-9) >= MIN_C)
    is_summer = np.asarray(is_summer, bool)
    share = show.sum() / ok.sum() if ok.any() else 0.0
    return {"countable": int(ok.sum()), "shown": int(show.sum()), "shown_summer": int((show & is_summer).sum()),
            "shown_winter": int((show & ~is_summer).sum()),
            "pass": bool(area >= MIN_AREA and ok.sum() >= MIN_COUNT and share >= SHARE
                         and (show & is_summer).any() and (show & ~is_summer).any())}


def geometry(b, crs, shape, lon, lat):
    (x,), (y,) = warp_xy("EPSG:4326", crs, [lon], [lat])
    ext = (b.left - x, b.left - x + 30 * shape[1], b.top - y - 30 * shape[0], b.top - y)
    r, c = np.indices(shape)
    return ext, np.hypot(ext[0] + (c + 0.5) * 30, ext[3] - (r + 0.5) * 30) / 1000


def score(fixed=False) -> None:
    g = pd.read_csv("data/china/plants_1gw.csv").set_index("plant")
    idx, rows = pd.read_csv(INDEX), []
    for key, name in PLANTS.items():
        p, s = g.loc[name + " Power Station"], idx[(idx.key == key) & idx.ok]
        scenes, b, crs = load(s.file, fixed)
        mean = average(scenes)
        ext, km = geometry(b, crs, mean.shape, p.lon, p.lat)
        hot, per = plume(mean, scenes, km)
        area = hot.sum() * PX_KM2
        rows.append({"key": key, "mw": p.mw, "water_km2": round(np.isfinite(mean).sum() * PX_KM2, 1), "area_km2": round(area, 2),
                     "mean_C": round(float(np.nanmean(mean[hot])), 1) if hot.any() else np.nan,
                     "nearest_km": round(float(km[hot].min()), 1) if hot.any() else np.nan, **verdict(area, per, s.summer)})
    d = pd.DataFrame(rows)
    out = Path("data/china/gate_a_amended.csv" if fixed else "data/china/gate_a.csv")
    if fixed and out.exists():
        raise SystemExit("The amended rule is run once, and it has been.")
    d.to_csv(out, index=False)
    print(d.to_string())


if __name__ == "__main__":
    {"download": download, "score": score, "rescore": lambda: score(True)}[sys.argv[1]]()
