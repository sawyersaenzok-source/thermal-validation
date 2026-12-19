"""China scoping: do sampled coal plants near big water show a warm plume?

Rule in PLAN.md 2.2. Run: python -m thermal_validation.china_scope
"""
from concurrent.futures import ThreadPoolExecutor

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pystac_client
import rasterio
from rasterio.warp import transform as warp_xy

from thermal_validation.imagery import STAC, fetch_scene, st_kelvin

PX_KM2 = 0.0009


def erode(m, n=3):
    """Shrink a True mask by n pixels on every side."""
    for _ in range(n):
        p = np.pad(m, 1, constant_values=False)
        m = m & p[2:, 1:-1] & p[:-2, 1:-1] & p[1:-1, 2:] & p[1:-1, :-2]
    return m


def largest_patch(m):
    """Largest 4-connected True region, as a mask."""
    seen, best = np.zeros_like(m), []
    for s in zip(*np.nonzero(m)):
        if seen[s]:
            continue
        seen[s], stack, cells = True, [s], []
        while stack:
            i, j = stack.pop()
            cells.append((i, j))
            for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if 0 <= a < m.shape[0] and 0 <= b < m.shape[1] and m[a, b] and not seen[a, b]:
                    seen[a, b] = True
                    stack.append((a, b))
        if len(cells) > len(best):
            best = cells
    out = np.zeros_like(m)
    if best:
        out[tuple(zip(*best))] = True
    return out


def scenes(client, r, n=8):
    items = client.search(collections=["landsat-c2-l2"], intersects={"type": "Point", "coordinates": [r.lon, r.lat]},
                          datetime="2023-01-01/2025-12-31", query={"platform": {"in": ["landsat-8", "landsat-9"]}}).items()
    items = [i for i in items if i.properties["landsat:collection_category"] == "T1"]
    # one path, so every window shares a grid
    paths = pd.Series([i.properties["landsat:wrs_path"] for i in items])
    keep = [i for i in items if i.properties["landsat:wrs_path"] == paths.mode()[0]]
    rows = pd.Series([i.properties["landsat:wrs_row"] for i in keep])
    keep = [i for i in keep if i.properties["landsat:wrs_row"] == rows.mode()[0]]
    return sorted(keep, key=lambda i: i.properties["eo:cloud_cover"])[:n]


def anomaly(files):
    t, w = [], []
    for f in files:
        with rasterio.open(f) as d:
            dn, q, b, crs = d.read(1)[:400, :400], d.read(3)[:400, :400], d.bounds, d.crs
        ok = erode(((q >> 7) & 1 == 1)) & ((q & 0b11111) == 0)
        k = np.where(ok, st_kelvin(dn), np.nan)
        if np.isfinite(k).sum() * PX_KM2 < 0.3:
            continue
        t.append(k - np.nanmedian(k))
        w.append(ok)
    if len(t) < 3:
        return None, len(t), b, crs
    m = np.nanmean(t, 0)
    m[np.mean(w, 0) < 0.5] = np.nan
    return m, len(t), b, crs


def main() -> None:
    g = pd.read_csv("data/china/plants_1gw.csv")
    s = g[g.w2 >= 0.5].sample(12, random_state=0).reset_index(drop=True)
    client = pystac_client.Client.open(STAC)
    fig, axes = plt.subplots(3, 4, figsize=(24, 18), layout="constrained")
    out = []
    for ax, (n, r) in zip(axes.ravel(), s.iterrows()):
        pid = f"china/{n:02d}"
        items = scenes(client, r)
        with ThreadPoolExecutor(8) as ex:
            rows = list(ex.map(lambda i: fetch_scene(i, pid, r.lon, r.lat), items))
        files = [x["file"] for x in rows if not x["error"]]
        m, used, b, crs = anomaly(files)
        name = f"{n}: {r.plant.replace(' Power Station', '').replace(' power station', '')[:34]}"
        if m is None:
            ax.set_title(f"{name}: too little clear water")
            out.append({"n": n, "plant": r.plant, "prov": r.prov, "mw": r.mw, "scenes": used, "plume": False})
            continue
        (x,), (y,) = warp_xy("EPSG:4326", crs, [r.lon], [r.lat])
        ext = (b.left - x, b.left - x + 30 * m.shape[1], b.top - y - 30 * m.shape[0], b.top - y)
        rr, cc = np.indices(m.shape)
        km = np.hypot(ext[0] + (cc + 0.5) * 30, ext[3] - (rr + 0.5) * 30) / 1000
        patch = largest_patch(np.nan_to_num(m, nan=-9) >= 1.0)
        hot = largest_patch((np.nan_to_num(m, nan=-9) >= 1.0) & (km <= 4))
        area = hot.sum() * PX_KM2
        out.append({"n": n, "plant": r.plant, "prov": r.prov, "mw": r.mw, "scenes": used, "plume": area >= 0.1,
                    "km2": round(area, 2), "mean_C": round(float(np.nanmean(m[hot])), 1) if area else np.nan,
                    "water_km2": round(np.isfinite(m).sum() * PX_KM2, 1), "whole_patch_km2": round(patch.sum() * PX_KM2, 2)})
        with rasterio.open(files[0]) as d:
            rgb = np.clip((np.moveaxis(d.read([5, 6, 7])[:, :400, :400], 0, 2) * 2.75e-5 - 0.2) / 0.35, 0, 1) ** 0.7
        ax.imshow(rgb.mean(2), extent=ext, cmap="gray", vmin=0, vmax=1.2)
        im = ax.imshow(m, extent=ext, cmap="viridis", vmin=-1, vmax=3, interpolation="nearest")
        ax.plot(0, 0, "r^", ms=12, markeredgecolor="white")
        ax.set_title(f"{name}, {r.prov}, {r.mw} MW, n={used}, {area:.2f} km2", fontsize=12)
    fig.colorbar(im, ax=axes, shrink=0.5, label="water temperature minus median water, °C (mean over clear scenes)")
    fig.savefig("data/china/sample_plumes.png", dpi=62)
    o = pd.DataFrame(out)
    o.to_csv("data/china/sample.csv", index=False)
    print(o.to_string())


if __name__ == "__main__":
    main()
