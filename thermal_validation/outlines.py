"""Target and background outlines, and review images of them.

Outlines are metres east/north of the plant coordinates in config/plants.csv,
in the UTM zone given. They were drawn from NAIP aerial photos and a thermal
mean over clear passes, WITHOUT looking at load. Keep it that way.
Run: python -m thermal_validation.outlines   (writes data/review/*.png)
"""
import glob
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.lines import Line2D
from rasterio.features import geometry_mask
from rasterio.warp import transform as warp_xy

from thermal_validation.imagery import st_kelvin


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# plant_id -> UTM zone, half-width (m) of the close-up, and target/background pairs
OUTLINES = {
    6095: {"epsg": 32614, "zoom": 1000, "pairs": {
        "lake discharge": {
            "target": [(200, -560), (330, -330), (470, -100), (560, -200), (700, -330), (700, -750), (250, -750)],
            "background": box(2200, -900, 4300, -200)},
        "power block": {
            "target": [(-130, -60), (-50, 210), (160, 150), (150, -10), (160, -120), (100, -160)],
            "background": box(-600, 1450, 650, 2600)}}},
    55687: {"epsg": 32611, "zoom": 500, "pairs": {
        "condenser + turbines": {
            "target": box(-210, -130, -15, 55),
            "background": box(-500, -4300, 2500, -2500)}}},
    55372: {"epsg": 32612, "zoom": 500, "pairs": {
        "power block + towers": {
            "target": box(-215, -75, 165, 130),
            "background": box(2000, -3900, 3500, -2000)}}},
}


def to_crs(poly, lon, lat, epsg, dst_crs):
    """Outline offsets (m) -> coordinates in dst_crs."""
    (x0,), (y0,) = warp_xy("EPSG:4326", f"EPSG:{epsg}", [lon], [lat])
    xs, ys = warp_xy(f"EPSG:{epsg}", dst_crs, [x0 + x for x, _ in poly], [y0 + y for _, y in poly])
    return list(zip(xs, ys))


def mask(poly_xy, shape, transform):
    """True for pixels whose center is inside the outline."""
    ring = poly_xy + poly_xy[:1]
    return geometry_mask([{"type": "Polygon", "coordinates": [ring]}], shape, transform, invert=True)


def is_clear(qa_pixel):
    """Clear = none of fill, dilated cloud, cirrus, cloud, cloud shadow (bits 0-4)."""
    return (qa_pixel & 0b11111) == 0


TARGET, BACKGROUND = "#eb6834", "#2a78d6"


def draw(ax, pairs, lon, lat, epsg, crs, x0, y0):
    halo = [pe.Stroke(linewidth=4, foreground="white"), pe.Normal()]
    for pair in pairs.values():
        for kind, color, style in (("target", TARGET, "-"), ("background", BACKGROUND, "--")):
            p = to_crs(pair[kind], lon, lat, epsg, crs)
            p = [(x - x0, y - y0) for x, y in p + p[:1]]
            ax.plot(*zip(*p), color=color, ls=style, lw=2, path_effects=halo)


def review_image(plant_id, name, scene, lon, lat, out):
    cfg = OUTLINES[plant_id]
    with rasterio.open(scene) as d:
        a, crs, tr, b = d.read(), d.crs, d.transform, d.bounds
    (x0,), (y0,) = warp_xy("EPSG:4326", crs, [lon], [lat])
    ext = (b.left - x0, b.right - x0, b.bottom - y0, b.top - y0)
    rgb = np.clip((np.moveaxis(a[4:7], 0, 2) * 2.75e-5 - 0.2) / 0.35, 0, 1) ** 0.7
    c = st_kelvin(a[0]) - 273.15
    z = cfg["zoom"]
    fig, ax = plt.subplots(2, 2, figsize=(14, 13.5), layout="constrained")
    ax[0, 0].imshow(rgb, extent=ext)
    ax[0, 0].set_title("Landsat optical, 12 km")
    with rasterio.open(glob.glob(f"data/naip/{plant_id}_*.tif")[0]) as d:
        n, nb, ncrs = np.moveaxis(d.read(), 0, 2), d.bounds, d.crs
    (nx,), (ny,) = warp_xy("EPSG:4326", ncrs, [lon], [lat])
    ax[1, 0].imshow(n, extent=(nb.left - nx, nb.right - nx, nb.bottom - ny, nb.top - ny))
    ax[1, 0].set_title("Aerial photo close-up (NAIP, different date)")
    rows, cols = np.indices(c.shape)
    near = (abs(ext[0] + (cols + 0.5) * 30) < z) & (abs(ext[3] - (rows + 0.5) * 30) < z)
    for r, (vals, title) in enumerate(((c, "Landsat surface temperature, 12 km"), (c[near], "Surface temperature close-up"))):
        lo, hi = np.nanpercentile(vals, [1, 99.5])
        im = ax[r, 1].imshow(c, extent=ext, cmap="gray", vmin=lo, vmax=hi, interpolation="nearest")
        ax[r, 1].set_title(title)
        fig.colorbar(im, ax=ax[r, 1], shrink=0.8, label="°C")
    for i in range(2):
        for j in range(2):
            epsg_crs = ncrs if (i, j) == (1, 0) else crs
            ox, oy = (nx, ny) if (i, j) == (1, 0) else (x0, y0)
            draw(ax[i, j], cfg["pairs"], lon, lat, cfg["epsg"], epsg_crs, ox, oy)
            if i == 1:
                ax[i, j].set_xlim(-z, z)
                ax[i, j].set_ylim(-z, z)
            else:
                ax[i, j].set_xlim(ext[0], ext[1])
                ax[i, j].set_ylim(ext[2], ext[3])
            ax[i, j].set_xlabel("meters east of plant point")
            ax[i, j].set_ylabel("meters north")
    date = pd.to_datetime(Path(scene).stem.split("_")[3]).date()
    fig.suptitle(f"{name} ({plant_id}), {date}", fontsize=16)
    fig.legend(handles=[Line2D([], [], color=TARGET, lw=2, label="Target: " + " / ".join(cfg["pairs"])),
                        Line2D([], [], color=BACKGROUND, lw=2, ls="--", label="Background")],
               loc="outside lower center", ncols=2, fontsize=12)
    fig.savefig(out, dpi=80)
    plt.close(fig)


def water_image(plant_id, name, scenes, lon, lat, out):
    """Water pixels only, so lake temperature differences are visible."""
    cfg = OUTLINES[plant_id]
    fig, axes = plt.subplots(1, len(scenes), figsize=(7 * len(scenes), 7), layout="constrained")
    for ax, scene in zip(axes, scenes):
        with rasterio.open(scene) as d:
            dn, q, crs, b = d.read(1), d.read(3), d.crs, d.bounds
        (x0,), (y0,) = warp_xy("EPSG:4326", crs, [lon], [lat])
        c = np.where((q >> 7) & 1, st_kelvin(dn) - 273.15, np.nan)  # bit 7 = water
        lo, hi = np.nanpercentile(c, [1, 97])
        im = ax.imshow(c, extent=(b.left - x0, b.right - x0, b.bottom - y0, b.top - y0),
                       cmap="Greys_r", vmin=lo, vmax=hi, interpolation="nearest")
        ax.set_facecolor("#f3e9d8")
        draw(ax, {"lake": cfg["pairs"]["lake discharge"]}, lon, lat, cfg["epsg"], crs, x0, y0)
        ax.set(xlim=(-1500, 5800), ylim=(-5800, 1500), xlabel="meters east of plant point", ylabel="meters north",
               title=str(pd.to_datetime(Path(scene).stem.split("_")[3]).date()))
        fig.colorbar(im, ax=ax, shrink=0.7, label="°C")
    fig.suptitle(f"{name}: lake surface temperature (land in tan). Orange = target, dashed blue = background", fontsize=14)
    fig.savefig(out, dpi=80)
    plt.close(fig)


def main() -> None:
    plants = pd.read_csv("config/plants.csv").set_index("plant_id")
    Path("data/review").mkdir(parents=True, exist_ok=True)
    for pid in OUTLINES:
        idx = pd.read_csv(f"data/imagery/{pid}_index.csv")
        used = []
        # One winter, spring and summer date each: first pass that is >= 99% clear. Load is not consulted.
        for season, months in (("winter", (12, 1, 2)), ("spring", (3, 4, 5)), ("summer", (6, 7, 8))):
            for r in idx[pd.to_datetime(idx.datetime).dt.month.isin(months)].itertuples():
                with rasterio.open(r.file) as d:
                    q, dn = d.read(3), d.read(1)
                if is_clear(q).mean() >= 0.99 and (dn == 0).mean() < 0.01:
                    out = f"data/review/{pid}_{season}.png"
                    review_image(pid, plants.name[pid], r.file, plants.lon[pid], plants.lat[pid], out)
                    print(out, r.scene)
                    used.append(r.file)
                    break
        if "lake discharge" in OUTLINES[pid]["pairs"]:
            water_image(pid, plants.name[pid], used, plants.lon[pid], plants.lat[pid], f"data/review/{pid}_lake.png")


if __name__ == "__main__":
    main()
