"""Stage 2 outlines for the other 15 plants, and one review sheet per plant.

Same convention as outlines.py: metres east/north of the plant coordinates.
Drawn from aerial photos plus, for lakes, the mean and the spread over time of
water temperature across clear passes. Load was NOT consulted. "placebo" is a
non-plant site of broadly similar kind.
Run: python -m thermal_validation.outlines_stage2   (writes data/review2/*.png)
"""
import glob
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.lines import Line2D
from rasterio.warp import transform as warp_xy

from thermal_validation.imagery import st_kelvin
from thermal_validation.outlines import box, is_clear, mask, to_crs

# view = close-up window (x0, x1, y0, y1)
STAGE2 = {
    # --- cooling lakes ---
    6178: {"epsg": 32614, "view": (1800, 5200, 900, 5500), "pair": "lake discharge",
           "target": [(2620, 4480), (2950, 4480), (2980, 4950), (2720, 4950)],
           "background": box(3000, 1400, 3700, 1750), "placebo": box(4460, 3900, 4590, 4900)},
    2956: {"epsg": 32614, "view": (-1500, 2300, -2300, 1500), "pair": "lake discharge",
           "target": [(330, 820), (480, 590), (850, 560), (930, 750), (620, 690)],
           "background": box(300, -1800, 1400, -1400), "placebo": box(-1150, -950, -850, -720)},
    3452: {"epsg": 32614, "view": (-500, 3600, -2100, 2000), "pair": "lake discharge",
           "target": [(250, 700), (380, 700), (700, 1600), (330, 1600), (230, 1250), (180, 900)],
           "background": box(2200, -300, 3400, 1200), "placebo": box(720, -1900, 1100, -1300)},
    3490: {"epsg": 32614, "view": (-2000, 1400, -1300, 2100), "pair": "lake discharge",
           "target": box(400, -280, 850, 450),
           "background": box(-1000, 200, -500, 800),
           "placebo": [(-1700, -800), (-1450, -850), (-1000, -500), (-1200, -350)]},
    3504: {"epsg": 32615, "view": (-2000, 2000, -500, 4000), "pair": "lake discharge",
           "target": [(-700, 2600), (-600, 2400), (-380, 2150), (-180, 2150), (-200, 2600)],
           "background": box(250, 50, 900, 450), "placebo": box(-900, 3300, -450, 3800)},
    3491: {"epsg": 32614, "view": (-700, 2500, -3000, 200), "pair": "lake discharge",
           "target": [(250, -2280), (250, -2130), (650, -2050), (650, -2380)],
           "background": box(700, -1700, 1300, -1000), "placebo": box(1700, -1200, 2050, -950)},
    # --- coal/steam with wet towers: boiler and turbine block, not the towers ---
    2952: {"epsg": 32615, "view": (-900, 400, -950, 350), "pair": "power block",
           "target": [(-400, -235), (-130, -170), (-130, 100), (-390, 80)],
           "background": box(500, -5000, 3000, -3300), "placebo": box(-325, -855, -140, -575)},
    6772: {"epsg": 32615, "view": (-600, 600, -200, 1050), "pair": "power block",
           "target": box(-120, -130, 30, 110),
           "background": box(-2300, 2500, -1000, 3700), "placebo": box(30, 845, 210, 965)},
    6183: {"epsg": 32614, "view": (-500, 700, -600, 600), "pair": "power block",
           "target": box(0, -70, 270, 150),
           "background": box(-2300, -1700, -700, -500), "placebo": box(300, -150, 450, 70)},
    6194: {"epsg": 32613, "view": (-700, 500, -650, 550), "pair": "power block",
           "target": box(-190, -250, 30, 140),
           "background": box(-500, -4000, 3000, -1500), "placebo": box(-380, -450, 30, -320)},
    6177: {"epsg": 32612, "view": (-850, 350, -600, 600), "pair": "power block",
           "target": box(-260, -130, -40, 130),
           "background": box(200, 1000, 1300, 2100), "placebo": box(-700, -250, -360, 50)},
    # --- dry-cooled: condenser and turbines ---
    59812: {"epsg": 32614, "view": (-500, 700, -600, 600), "pair": "condenser + turbines",
            "target": box(-130, 150, 175, 385),
            "background": box(-2500, 500, -800, 2000),
            "placebo": [(30, 60), (130, -60), (235, 40), (130, 95)]},
    55514: {"epsg": 32611, "view": (-450, 750, -700, 500), "pair": "condenser + turbines",
            "target": box(110, -320, 265, -120),
            "background": box(-900, -300, -250, 900), "placebo": box(100, 240, 400, 400)},
    # --- wet-cooled combined cycle: turbines and towers, which are interleaved ---
    55463: {"epsg": 32614, "view": (-550, 450, -450, 550), "pair": "power block + towers",
            "target": [(-190, -30), (-140, 225), (10, 225), (80, 70), (40, -40), (0, -120), (-90, -165), (-140, -70)],
            "background": box(600, -1700, 1500, -500),
            "placebo": [(-310, 80), (-240, 50), (-200, 290), (-240, 310)]},
    55129: {"epsg": 32612, "view": (-550, 650, -850, 350), "pair": "power block + towers",
            "target": box(-140, -130, 100, 20),
            "background": box(-1600, 2600, 200, 4600), "placebo": box(250, -800, 400, -650)},
}
STYLE = {"target": ("#eb6834", "-"), "background": ("#2a78d6", "--"), "placebo": ("#1baf7a", ":")}


def clearest(idx, months):
    """Clearest Tier 1 pass in these months. Load is not consulted."""
    best = (-1.0, None)
    for r in idx[(idx.tier == "T1") & pd.to_datetime(idx.datetime).dt.month.isin(months)].itertuples():
        with rasterio.open(r.file) as d:
            score = (is_clear(d.read(3)) & (d.read(1) > 0)).mean()
        best = max(best, (score, r.file))
    return best[1]


def sheet(pid, plants, out):
    cfg, lake = STAGE2[pid], plants.group[pid] == "cooling lake"
    lon, lat = plants.lon[pid], plants.lat[pid]
    idx = pd.read_csv(f"data/imagery/{pid}_index.csv")
    scenes = [clearest(idx, (6, 7, 8, 9)), clearest(idx, (11, 12, 1, 2))]
    fig, ax = plt.subplots(2, 3, figsize=(21, 13), layout="constrained")
    vx0, vx1, vy0, vy1 = cfg["view"]

    def finish(a, crs, x0, y0, close, title):
        for kind, (color, ls) in STYLE.items():
            p = [(x - x0, y - y0) for x, y in to_crs(cfg[kind], lon, lat, cfg["epsg"], crs)]
            a.plot(*zip(*(p + p[:1])), color=color, ls=ls, lw=2.5,
                   path_effects=[pe.Stroke(linewidth=5, foreground="white"), pe.Normal()])
        a.set(xlim=(vx0, vx1) if close else (-6000, 6000), ylim=(vy0, vy1) if close else (-6000, 6000), title=title)
        a.set_facecolor("#f3e9d8")

    for j, scene in enumerate(scenes):
        with rasterio.open(scene) as d:
            s, crs, b = d.read(), d.crs, d.bounds
        (x0,), (y0,) = warp_xy("EPSG:4326", crs, [lon], [lat])
        ext = (b.left - x0, b.right - x0, b.bottom - y0, b.top - y0)
        date = pd.to_datetime(Path(scene).stem.split("_")[3]).date()
        c = st_kelvin(s[0]) - 273.15
        rows, cols = np.indices(c.shape)
        X, Y = ext[0] + (cols + 0.5) * 30, ext[3] - (rows + 0.5) * 30
        near = (X > vx0) & (X < vx1) & (Y > vy0) & (Y < vy1)
        if j == 0:
            rgb = np.clip((np.moveaxis(s[4:7], 0, 2) * 2.75e-5 - 0.2) / 0.35, 0, 1) ** 0.7
            ax[0, 0].imshow(rgb, extent=ext)
            finish(ax[0, 0], crs, x0, y0, False, f"Landsat optical, 12 km, {date}")
            if lake:
                ax[1, 0].imshow(rgb, extent=ext)
                finish(ax[1, 0], crs, x0, y0, True, f"Landsat optical close-up, {date}")
            else:
                with rasterio.open(glob.glob(f"data/naip/{pid}_*.tif")[0]) as d:
                    n, nb, ncrs = np.moveaxis(d.read(), 0, 2), d.bounds, d.crs
                (nx,), (ny,) = warp_xy("EPSG:4326", ncrs, [lon], [lat])
                ax[1, 0].imshow(n, extent=(nb.left - nx, nb.right - nx, nb.bottom - ny, nb.top - ny))
                finish(ax[1, 0], ncrs, nx, ny, True, "Aerial photo close-up (different date)")
        water = np.where((s[2] >> 7) & 1, c, np.nan)
        for i, (img, vals) in enumerate(((c, c), ((water, water[near]) if lake else (c, c[near])))):
            lo, hi = np.nanpercentile(vals, [2, 95 if lake and i else 99])
            im = ax[i, j + 1].imshow(img, extent=ext, cmap="gray", vmin=lo, vmax=hi, interpolation="nearest")
            fig.colorbar(im, ax=ax[i, j + 1], shrink=0.75, label="°C")
            finish(ax[i, j + 1], crs, x0, y0, bool(i),
                   ("Water temperature only (land in tan)" if lake and i else "Surface temperature") + f", {date}")
    fig.suptitle(f"{plants.name[pid]} ({pid}): {cfg['pair']}. Axes: meters from plant point", fontsize=18)
    fig.legend(handles=[Line2D([], [], color=c, ls=ls, lw=2.5, label=k) for k, (c, ls) in STYLE.items()],
               loc="outside lower center", ncols=3, fontsize=14)
    fig.savefig(out, dpi=70)
    plt.close(fig)


def main() -> None:
    plants = pd.read_csv("config/plants.csv").set_index("plant_id")
    Path("data/review2").mkdir(parents=True, exist_ok=True)
    for pid in map(int, sys.argv[1:] or STAGE2):
        sheet(pid, plants, f"data/review2/{pid}.png")
        cfg, idx = STAGE2[pid], pd.read_csv(f"data/imagery/{pid}_index.csv")
        with rasterio.open(clearest(idx, range(1, 13))) as d:
            q = d.read(3)
            m = {k: mask(to_crs(cfg[k], plants.lon[pid], plants.lat[pid], cfg["epsg"], d.crs), d.shape, d.transform)
                 for k in STYLE}
        wet = {k: round(float(((q[v] >> 7) & 1).mean()), 2) for k, v in m.items()}
        print(pid, plants.name[pid], "pixels", {k: int(v.sum()) for k, v in m.items()},
              f"water share {wet}" if plants.group[pid] == "cooling lake" else "", flush=True)


if __name__ == "__main__":
    main()
