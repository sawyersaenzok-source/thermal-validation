"""Download cropped ECOSTRESS surface temperature for the lake plants. Rules in PLAN.md 2.6.

Needs EARTHDATA_TOKEN in .env. Two-band GeoTIFF (kelvin, cloud) per scene in
data/ecostress/<plant_id>/, plus data/ecostress/index.csv with NASA's location flag.
Run: python -m thermal_validation.ecostress
"""
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import requests
from dotenv import load_dotenv
from rasterio.warp import transform as warp_xy
from rasterio.windows import Window, from_bounds

from thermal_validation.imagery import HALF_M

CMR = "https://cmr.earthdata.nasa.gov/search/granules.umm_json"
DATA = "https://data.lpdaac.earthdatacloud.nasa.gov/lp-prod-protected/ECO_L2T_LSTE.002"
DOCS = "https://data.lpdaac.earthdatacloud.nasa.gov/lp-prod-public/documents"
OUT = Path("data/ecostress")
PERIOD = "2023-01-01T00:00:00Z,2026-09-30T23:59:59Z"
NAME = re.compile(r"LSTE_(\d+)_(\d+)_(\w{5})_(\d{8}T\d{6})_(\d+)_(\d+)$")
# Seminole is in two overlapping tiles; 14SPD holds all of its window.
DROP_TILES = {"14SQD"}


def granules(lon: float, lat: float) -> list[str]:
    out, head = [], {}
    while True:
        r = requests.get(CMR, params={"short_name": "ECO_L2T_LSTE", "version": "002", "point": f"{lon},{lat}",
                                      "temporal": PERIOD, "page_size": 2000}, headers=head, timeout=120)
        r.raise_for_status()
        items = r.json()["items"]
        out += [z["umm"]["GranuleUR"] for z in items]
        if "CMR-Search-After" not in r.headers or not items:
            return out
        head = {"CMR-Search-After": r.headers["CMR-Search-After"]}


def latest(names: list[str]) -> pd.DataFrame:
    """One row per orbit and scene: the newest processing build."""
    d = pd.DataFrame([(n, *NAME.search(n).groups()) for n in names],
                     columns=["granule", "orbit", "scene", "tile", "t", "build", "iter"])
    d = d[~d.tile.isin(DROP_TILES)].sort_values(["build", "iter"])
    return d.drop_duplicates(["orbit", "scene", "tile"], keep="last").sort_values("t")


def location_flags(lines) -> dict:
    """(orbit, scene) -> flag from the newest build in NASA's summary file."""
    best = {}
    for line in lines:
        m = re.search(r'GEO_(\d+)_(\d+)_\w+?_(\d+)_(\d+)\.h5 GeolocationAccuracyQA="(\w+)"', line)
        if m:
            k, v = (m[1], m[2]), (m[3] + m[4], m[5])
            best[k] = max(best.get(k, v), v)
    return {k: v[1] for k, v in best.items()}


def obstructed(lines) -> set:
    return {(m[1], m[2]) for x in lines if (m := re.search(r"ORB=(\d+) SCN=(\d+)", x))}


def fetch(granule: str, pid: int, lon: float, lat: float) -> str:
    """Download one crop. Returns '' or the error type."""
    path, err = OUT / str(pid) / f"{granule}.tif", ""
    if path.exists():
        return ""
    for attempt in range(4):
        try:
            layers = []
            for band in ("LST", "cloud"):
                with rasterio.open(f"{DATA}/{granule}/{granule}_{band}.tif") as src:
                    if not layers:
                        (x,), (y,) = warp_xy("EPSG:4326", src.crs, [lon], [lat])
                        w = from_bounds(x - HALF_M, y - HALF_M, x + HALF_M, y + HALF_M, src.transform)
                        w = Window(round(w.col_off), round(w.row_off), round(w.width), round(w.height))
                        crs, tr = src.crs, src.window_transform(w)
                    # off-tile pixels: no temperature, counted as cloud
                    layers.append(src.read(1, window=w, boundless=True, fill_value=np.nan if band == "LST" else 1)
                                  .astype("float32"))
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".part")
            with rasterio.open(tmp, "w", driver="GTiff", width=w.width, height=w.height, count=2, dtype="float32",
                               crs=crs, transform=tr, compress="deflate", nodata=np.nan) as dst:
                dst.write(np.stack(layers))
            os.replace(tmp, path)
            return ""
        except Exception as e:  # network errors: retry, then record. Never print e: its text can hold signed links.
            err = type(e).__name__
            time.sleep(3 * (attempt + 1))
    return err


def main() -> None:
    load_dotenv()
    token = os.environ["EARTHDATA_TOKEN"]
    OUT.mkdir(parents=True, exist_ok=True)
    flags = location_flags(requests.get(f"{DOCS}/qa_20250423-present.txt", timeout=300).text.splitlines())
    obst = obstructed(requests.get(f"{DOCS}/obst_all_sort.txt", timeout=300).text.splitlines())
    plants = pd.read_csv("config/plants.csv").set_index("plant_id")
    parts = []
    for pid, p in plants[plants.group == "cooling lake"].iterrows():
        d = latest(granules(p.lon, p.lat)).assign(pid=pid)
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_USE_HEAD="NO",
                          GDAL_HTTP_HEADERS=f"Authorization: Bearer {token}", GDAL_HTTP_MAX_RETRY=3):
            with ThreadPoolExecutor(24) as ex:
                d["error"] = list(ex.map(lambda g: fetch(g, pid, p.lon, p.lat), d.granule))
        key = list(zip(d.orbit, d.scene))
        d["location"], d["obstructed"] = [flags.get(k, "none") for k in key], [k in obst for k in key]
        parts.append(d)
        pd.concat(parts).to_csv(OUT / "index.csv", index=False)
        print(pid, p["name"], "scenes", len(d), "failed", int((d.error != "").sum()),
              d.error[d.error != ""].value_counts().to_dict(), flush=True)


if __name__ == "__main__":
    main()
