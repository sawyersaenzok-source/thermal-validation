"""Download cropped Landsat 8/9 C2 L2 windows from Planetary Computer.

One multi-band GeoTIFF of raw DNs per scene in data/imagery/<plant_id>/.
Every scene is kept whatever its cloud cover; cloud is judged later, from the
background area only.
Run: python -m thermal_validation.imagery 2023-01-01 2024-12-31 -- 6095 55687
Scenes from 2025 on go in <plant_id>_index_test.csv, never in the 2023-2024 index.
"""
import csv
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import planetary_computer
import pystac_client
import rasterio
from rasterio.warp import transform as warp_xy
from rasterio.windows import Window, from_bounds

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
BANDS = ["lwir11", "qa", "qa_pixel", "cdist", "red", "green", "blue", "nir08"]
HALF_M = 6000
OUT = Path("data/imagery")


def st_kelvin(dn: np.ndarray) -> np.ndarray:
    """Landsat C2 L2 surface temperature; DN 0 is no data."""
    return np.where(dn == 0, np.nan, dn * 0.00341802 + 149.0)


def fetch_scene(item, plant_id: int, lon: float, lat: float) -> dict:
    path = OUT / str(plant_id) / f"{item.id}.tif"
    row = {"plant_id": plant_id, "scene": item.id, "datetime": item.properties["datetime"],
           "path": item.properties["landsat:wrs_path"], "tier": item.properties["landsat:collection_category"],
           "scene_cloud": item.properties["eo:cloud_cover"], "file": path.as_posix(), "error": ""}
    if path.exists():
        return row
    for attempt in range(4):
        try:
            layers = []
            for b in BANDS:
                href = planetary_computer.sign(item.assets[b].href)
                with rasterio.open(href) as src:
                    if not layers:
                        (x,), (y,) = warp_xy("EPSG:4326", src.crs, [lon], [lat])
                        w = from_bounds(x - HALF_M, y - HALF_M, x + HALF_M, y + HALF_M, src.transform)
                        w = Window(round(w.col_off), round(w.row_off), round(w.width), round(w.height))
                        crs, tr = src.crs, src.window_transform(w)
                    fill = src.nodata if src.nodata is not None else 0
                    layers.append(src.read(1, window=w, boundless=True, fill_value=fill).astype("int32"))
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".part")
            with rasterio.open(tmp, "w", driver="GTiff", width=w.width, height=w.height, count=len(BANDS),
                               dtype="int32", crs=crs, transform=tr, compress="deflate", predictor=2) as dst:
                for i, (b, a) in enumerate(zip(BANDS, layers), 1):
                    dst.write(a, i)
                    dst.set_band_description(i, b)
            os.replace(tmp, path)
            return row
        except Exception as e:  # network errors: retry, then record the failure
            row["error"] = type(e).__name__
            time.sleep(3 * (attempt + 1))
    return row


def main() -> None:
    split = sys.argv.index("--")
    start, end = sys.argv[1:split]
    if start < "2025" <= end:
        raise SystemExit("keep 2023-2024 and the test period in separate runs")
    plants = pd.read_csv("config/plants.csv").set_index("plant_id")
    client = pystac_client.Client.open(STAC)
    for pid in map(int, sys.argv[split + 1:]):
        lon, lat = float(plants.lon[pid]), float(plants.lat[pid])
        items = list(client.search(
            collections=["landsat-c2-l2"], intersects={"type": "Point", "coordinates": [lon, lat]},
            datetime=f"{start}/{end}", query={"platform": {"in": ["landsat-8", "landsat-9"]}}).items())
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY=3):
            with ThreadPoolExecutor(8) as ex:
                rows = list(ex.map(lambda i: fetch_scene(i, pid, lon, lat), items))
        bad = [r for r in rows if not Path(r["file"]).exists()]
        for r in rows:
            if r not in bad:
                r["error"] = ""
        OUT.mkdir(parents=True, exist_ok=True)
        with open(OUT / (f"{pid}_index_test.csv" if start >= "2025" else f"{pid}_index.csv"), "w", newline="") as f:
            wr = csv.DictWriter(f, rows[0].keys())
            wr.writeheader()
            wr.writerows(sorted(rows, key=lambda r: r["datetime"]))
        print(pid, "scenes", len(rows), "failed", len(bad), [(r["scene"], r["error"]) for r in bad][:5], flush=True)


if __name__ == "__main__":
    main()
