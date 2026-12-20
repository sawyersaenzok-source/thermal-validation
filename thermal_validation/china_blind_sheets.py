"""Review sheets for the four plants: outlines on a photo, Landsat by day, ECOSTRESS by night. No generation data.

Run after china_blind nights: python -m thermal_validation.china_blind_sheets   (writes data/china/blind/*.png)
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.lines import Line2D
from rasterio.warp import Resampling, reproject

from thermal_validation.china_blind import KEYS, OUTLINES, ROOT, plant
from thermal_validation.china_gate_a import INDEX, PLANTS, average, fixed_water, geometry, load
from thermal_validation.china_gate_a_sheets import INK, LAND, water

STYLE = {"target": ("#0b0b0b", "-"), "background": ("#2a78d6", "--"), "placebo": ("#4a3aa7", "-")}


def night_map(path, grid, shape, bg):
    """One night on the 30 m Landsat grid, as degrees from the background median."""
    out = np.full(shape, np.nan, "float32")
    with rasterio.open(path) as d:
        k = np.where(d.read(2) == 0, d.read(1), np.nan).astype("float32")
        reproject(k, out, src_transform=d.transform, src_crs=d.crs, src_nodata=np.nan, dst_nodata=np.nan,
                  dst_transform=rasterio.transform.from_origin(grid[0], grid[1], 30, 30), dst_crs=f"EPSG:{int(grid[2])}",
                  resampling=Resampling.nearest)
    return out - np.nanmedian(out[bg])


def main() -> None:
    z, idx, obs = np.load(OUTLINES), pd.read_csv(INDEX), pd.read_csv("data/china/nights.csv", keep_default_na=False)
    obs["excess"] = pd.to_numeric(obs.excess)
    Path("data/china/blind").mkdir(exist_ok=True)
    for i, key in enumerate(KEYS, 1):
        p, s = plant(key), idx[(idx.key == key) & idx.ok]
        scenes, b, crs = load(s.file, True)
        day, wet = average(scenes), fixed_water(s.file)
        ext, _ = geometry(b, crs, day.shape, p.lon, p.lat)
        xs, ys = ext[0] + (np.arange(day.shape[1]) + 0.5) * 30, ext[3] - (np.arange(day.shape[0]) + 0.5) * 30
        m = {n: z[f"{key}_{n}"] for n in STYLE}
        use = obs[(obs.key == key) & (obs.reason == "")]
        maps = [np.where(wet, night_map(ROOT / key / f"{r.granule}.tif", z[f"{key}_grid"], day.shape, m["background"]), np.nan)
                for r in use.itertuples()]

        def lines(ax, names=STYLE, lw=2.0):
            for n in names:
                ax.contour(xs, ys, m[n].astype(float), levels=[0.5], colors=STYLE[n][0], linestyles=STYLE[n][1], linewidths=lw)
            ax.plot(0, 0, "^", ms=13, color="#e34948", mec="white", mew=2)
            ax.set(xlim=ext[:2], ylim=ext[2:])

        show = list(zip(use.itertuples(), maps))
        show = [show[j] for j in np.unique(np.linspace(0, len(show) - 1, min(12, len(show))).astype(int))] if show else []
        fig = plt.figure(figsize=(24, 19), layout="constrained")
        top, low = fig.subfigures(2, 1, height_ratios=[1.15, 1])
        ax = top.subplots(1, 3)
        ax[0].imshow(scenes[int(np.argmin(s.cloud.to_numpy()))]["rgb"], extent=ext)
        lines(ax[0])
        ax[0].set_title(f"True color, {s.date.iloc[int(np.argmin(s.cloud.to_numpy()))]}", fontsize=16)
        im = water(ax[1], day, ext)
        lines(ax[1])
        ax[1].set_title(f"Landsat by day, average of {len(scenes)}", fontsize=16)
        if maps:
            a = np.stack(maps)
            n = np.isfinite(a).sum(0)
            water(ax[2], np.where(n >= len(maps) / 2, np.nansum(a, 0) / np.maximum(n, 1), np.nan), ext)
        lines(ax[2])
        ax[2].set_title(f"ECOSTRESS by night, average of {len(maps)}", fontsize=16)
        top.colorbar(im, ax=ax, shrink=0.7, label="°C from background or water median")
        for q, (r, v) in zip(low.subplots(2, 6).ravel(), show + [(None, None)] * (12 - len(show))):
            if r is None:
                q.axis("off")
                continue
            water(q, v, ext)
            lines(q, ["target"], 1.2)
            q.set(xticks=[], yticks=[])
            q.set_title(f"{str(r.when)[:16]} UTC\ntarget {r.excess:+.1f} °C", fontsize=14)
        low.suptitle(f"Single nights ({len(show)} of {len(use)} usable, spread evenly over time)", fontsize=16)
        fig.suptitle(f"{PLANTS[key]}: outlines for checking", fontsize=21)
        fig.legend(handles=[Line2D([], [], color=c, ls=ls, lw=2.5, label=n) for n, (c, ls) in STYLE.items()]
                   + [Line2D([], [], marker="^", ls="", ms=13, color="#e34948", label="plant"),
                      Line2D([], [], marker="s", ls="", ms=13, color=LAND, mec="#999", label="land, shore, cloud or no data")],
                   loc="outside lower center", ncols=5, fontsize=14, labelcolor=INK)
        out = f"data/china/blind/{i:02d}_{key}.png"
        fig.savefig(out, dpi=65)
        plt.close(fig)
        print(out, flush=True)


if __name__ == "__main__":
    main()
