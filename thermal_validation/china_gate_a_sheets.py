"""Gate A review images, one sheet per candidate, for checking plumes by eye. No generation data.

Run after china_gate_a score: python -m thermal_validation.china_gate_a_sheets   (writes data/china/gate_a/*.png)
Add 'amended' for the fixed-water rule (data/china/gate_a_amended/).
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D

from thermal_validation.china_gate_a import INDEX, MIN_C, PLANTS, average, geometry, load, plume

INK, LAND, PATCH = "#0b0b0b", "#e9dcc3", "#0b0b0b"
DIVERGING = LinearSegmentedColormap.from_list("temp", ["#184f95", "#6da7ec", "#f0efec", "#ec835a", "#b3261e"])
HALO = [pe.Stroke(linewidth=4, foreground="white"), pe.Normal()]


def neighbours(p, name):
    """Every operating coal plant in the tracker inside the window, as metres from the candidate."""
    d = pd.read_csv("data/raw/gem/gcpt_china_kapsarc.csv")
    d = d[(d.status == "Operating") & (d.plant != f"{name} Power Station")].groupby(["plant", "geopoint"]).capacity_mw.sum().reset_index()
    ll = d.geopoint.str.split(",", expand=True).astype(float)
    d["x"], d["y"] = (ll[1] - p.lon) * 111320 * np.cos(np.radians(p.lat)), (ll[0] - p.lat) * 110950
    return d[(d.x.abs() < 5900) & (d.y.abs() < 5900) & (np.hypot(d.x, d.y) > 60)]


def water(ax, anom, ext):
    ax.set_facecolor(LAND)
    return ax.imshow(anom, extent=ext, cmap=DIVERGING, vmin=-4, vmax=4, interpolation="nearest")


def sheet(key, name, p, row, scenes_idx, out, fixed):
    scenes, b, crs = load(scenes_idx.file, fixed)
    mean = average(scenes)
    ext, km = geometry(b, crs, mean.shape, p.lon, p.lat)
    hot, per = plume(mean, scenes, km)
    fig = plt.figure(figsize=(20, 19), layout="constrained")
    top, low = fig.subfigures(2, 1, height_ratios=[1.25, 1])
    ax = top.subplots(1, 2)
    best = int(np.argmin(scenes_idx.cloud.to_numpy()))
    ax[0].imshow(scenes[best]["rgb"], extent=ext)
    ax[0].set_title(f"True color, {scenes_idx.date.iloc[best]}", fontsize=15)
    im = water(ax[1], mean, ext)
    ax[1].set_title(f"Average of {len(scenes)} dates: water warmer or cooler than its median", fontsize=15)
    near = neighbours(p, name)
    xs, ys = ext[0] + (np.arange(mean.shape[1]) + 0.5) * 30, ext[3] - (np.arange(mean.shape[0]) + 0.5) * 30
    for a in ax:
        if hot.any():
            a.contour(xs, ys, hot, levels=[0.5], colors=PATCH, linewidths=1.8)
        a.add_patch(plt.Circle((0, 0), 4000, fill=False, ls=":", lw=1.5, color=INK))
        a.plot(0, 0, "^", ms=15, color="#e34948", mec="white", mew=2)
        for n in near.itertuples():
            a.plot(n.x, n.y, "s", ms=11, color="#4a3aa7", mec="white", mew=2)
            a.annotate(f"{n.plant.replace(' Power Station', '').replace(' power station', '')} {n.capacity_mw:.0f} MW", (n.x, n.y), xytext=(9, 7),
                       textcoords="offset points", fontsize=11, color=INK, path_effects=[pe.withStroke(linewidth=3, foreground="white")])
        a.set(xlim=ext[:2], ylim=ext[2:], xlabel="meters east of plant", ylabel="meters north")
    top.colorbar(im, ax=ax, shrink=0.7, label="°C from water median")
    for a, s, v, r in zip(low.subplots(2, 6).ravel(), scenes, per, scenes_idx.itertuples()):
        water(a, s["anom"], ext)
        a.set(xlim=ext[:2], ylim=ext[2:], xticks=[], yticks=[])
        if hot.any():
            a.contour(xs, ys, hot, levels=[0.5], colors=PATCH, linewidths=1)
        a.plot(0, 0, "^", ms=8, color="#e34948", mec="white")
        a.set_title(f"{r.date}\n" + ("patch not clear" if np.isnan(v) else f"patch {v:+.1f} °C, {'warm' if v >= MIN_C else 'NOT warm'}"), fontsize=13)
    rule = "PASSES" if row["pass"] else "FAILS"
    fig.suptitle(f"{name} ({p.mw} MW): {rule} the numeric rule. Patch {row.area_km2} km², {row.mean_C} °C warm, "
                 f"shown on {row.shown} of {row.countable} countable dates", fontsize=19)
    fig.legend(handles=[Line2D([], [], marker="^", ls="", ms=13, color="#e34948", label="candidate plant"),
                        Line2D([], [], marker="s", ls="", ms=11, color="#4a3aa7", label="other coal plant"),
                        Line2D([], [], color=PATCH, lw=2, label="warm patch found by the rule"),
                        Line2D([], [], color=INK, ls=":", label="4 km from plant"),
                        Line2D([], [], marker="s", ls="", ms=13, color=LAND, mec="#999", label="land, shore or cloud")],
               loc="outside lower center", ncols=5, fontsize=13)
    fig.savefig(out, dpi=75)
    plt.close(fig)


def main() -> None:
    fixed = "amended" in sys.argv
    tag = "gate_a_amended" if fixed else "gate_a"
    g = pd.read_csv("data/china/plants_1gw.csv").set_index("plant")
    idx, res = pd.read_csv(INDEX), pd.read_csv(f"data/china/{tag}.csv").set_index("key")
    Path(f"data/china/{tag}").mkdir(parents=True, exist_ok=True)
    for i, (key, name) in enumerate(PLANTS.items(), 1):
        out = f"data/china/{tag}/{i:02d}_{key}.png"
        sheet(key, name, g.loc[name + " Power Station"], res.loc[key], idx[(idx.key == key) & idx.ok], out, fixed)
        print(out, flush=True)


if __name__ == "__main__":
    main()
