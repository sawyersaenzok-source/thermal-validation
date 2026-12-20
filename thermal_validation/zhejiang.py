"""Plan B, Zhejiang: images for the six sites. Rules in PLAN.md 2.10. No generation data here.

Run: python -m thermal_validation.zhejiang landsat 2019-01-01 2022-12-31
     python -m thermal_validation.zhejiang nights 2019-01-01 2022-12-31     (needs EARTHDATA_TOKEN)
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import planetary_computer
import pystac_client
import rasterio
import requests
from dotenv import load_dotenv
from rasterio.warp import transform as warp_xy
from rasterio.windows import Window, from_bounds

from thermal_validation import ecostress as eco
from thermal_validation.ecostress_score import sun_elevation
from thermal_validation.imagery import HALF_M, STAC
from thermal_validation.plan_b import candidates

SITES = ["beilun", "yueqing", "yuhuan", "ninghai", "wushashan", "liuheng"]
KEYS = {"yueqing": "zheneng_yueqing", "liuheng": "zheneng_liuheng"}
ROOT = Path("data/zhejiang")


def site(key):
    return candidates().loc[KEYS.get(key, key)]


def fetch(item, key, lon, lat) -> str:
    """Thermal and cloud layers only. Returns '' or the error type."""
    path, err = ROOT / "landsat" / key / f"{item.id}.tif", ""
    if path.exists():
        return ""
    for attempt in range(4):
        try:
            layers = []
            for band in ("lwir11", "qa_pixel"):
                with rasterio.open(planetary_computer.sign(item.assets[band].href)) as src:
                    if not layers:
                        (x,), (y,) = warp_xy("EPSG:4326", src.crs, [lon], [lat])
                        w = from_bounds(x - HALF_M, y - HALF_M, x + HALF_M, y + HALF_M, src.transform)
                        w = Window(round(w.col_off), round(w.row_off), round(w.width), round(w.height))
                        crs, tr = src.crs, src.window_transform(w)
                    # qa_pixel fill is bit 0, so off-scene pixels count as not clear
                    layers.append(src.read(1, window=w, boundless=True, fill_value=0 if band == "lwir11" else 1).astype("uint16"))
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".part")
            with rasterio.open(tmp, "w", driver="GTiff", width=w.width, height=w.height, count=2, dtype="uint16",
                               crs=crs, transform=tr, compress="deflate", predictor=2) as d:
                d.write(np.stack(layers))
            os.replace(tmp, path)
            return ""
        except Exception as e:  # never print e: its text can hold signed links
            err = type(e).__name__
    return err


def append(rows: pd.DataFrame, out: Path, on: list) -> None:
    """Add to an index without dropping earlier periods."""
    if out.exists():
        rows = pd.concat([pd.read_csv(out, dtype=str, keep_default_na=False), rows.astype(str)])
    rows.drop_duplicates(on, keep="last").to_csv(out, index=False)


def landsat(start, end) -> None:
    client = pystac_client.Client.open(STAC)
    for key in SITES:
        p = site(key)
        items = [i for i in client.search(collections=["landsat-c2-l2"], intersects={"type": "Point", "coordinates": [p.lon, p.lat]},
                                          datetime=f"{start}/{end}", query={"platform": {"in": ["landsat-8", "landsat-9"]}}).items()
                 if i.properties["landsat:collection_category"] == "T1"]
        with ThreadPoolExecutor(16) as ex:
            err = list(ex.map(lambda i: fetch(i, key, p.lon, p.lat), items))
        d = pd.DataFrame({"key": key, "scene": [i.id for i in items], "t": [i.datetime.isoformat() for i in items],
                          "path": [i.properties["landsat:wrs_path"] for i in items], "row": [i.properties["landsat:wrs_row"] for i in items],
                          "cloud": [i.properties["eo:cloud_cover"] for i in items], "error": err})
        append(d, ROOT / "landsat.csv", ["key", "scene"])
        print("landsat", key, len(d), "failed", int((d.error != "").sum()), flush=True)


def nights(start, end) -> None:
    load_dotenv()
    token = os.environ["EARTHDATA_TOKEN"]
    eco.OUT, eco.PERIOD = ROOT / "ecostress", f"{start}T00:00:00Z,{end}T23:59:59Z"
    flags = eco.location_flags(requests.get(f"{eco.DOCS}/qa_20250423-present.txt", timeout=300).text.splitlines())
    obst = eco.obstructed(requests.get(f"{eco.DOCS}/obst_all_sort.txt", timeout=300).text.splitlines())
    for key in SITES:
        p = site(key)
        d = eco.latest(eco.granules(p.lon, p.lat)).assign(key=key)
        d = d[[sun_elevation(t, p.lon, p.lat) < 0 for t in pd.to_datetime(d.t, utc=True)]].copy()
        ids = list(zip(d.orbit, d.scene))
        d["location"], d["obstructed"] = [flags.get(k, "none") for k in ids], [k in obst for k in ids]
        d = d[d.location.isin(["Best", "Good"]) & ~d.obstructed].copy()  # the rules use nothing else
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_USE_HEAD="NO",
                          GDAL_HTTP_HEADERS=f"Authorization: Bearer {token}", GDAL_HTTP_MAX_RETRY=3):
            with ThreadPoolExecutor(24) as ex:
                d["error"] = list(ex.map(lambda g: eco.fetch(g, key, p.lon, p.lat), d.granule))
        append(d, ROOT / "ecostress.csv", ["key", "granule"])
        print("nights", key, len(d), "failed", int((d.error != "").sum()), flush=True)


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    {"landsat": landsat, "nights": nights}[sys.argv[1]](*sys.argv[2:4])
