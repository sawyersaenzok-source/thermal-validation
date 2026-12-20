"""Plan B Gate 1 review sheets, one per candidate. No generation data.

Run after plan_b score: python -m thermal_validation.plan_b_sheets   (writes data/china/plan_b/*.png)
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from thermal_validation import plan_b as B
from thermal_validation.china_gate_a_sheets import INK, LAND, neighbours, water

STYLE = {"patch": ("#0b0b0b", ":"), "target": ("#0b0b0b", "-"), "background": ("#2a78d6", "--"), "placebo": ("#4a3aa7", "-")}
LABEL = {"patch": "whole warm patch or strip", "target": "target", "background": "background", "placebo": "placebo"}


def sheet(key, p, s, row, out):
    res, ex, ok, _, m = B.analyse(p, s)
    ext, mean = m["ext"], m["mean"]
    xs, ys = ext[0] + (np.arange(mean.shape[1]) + 0.5) * 30, ext[3] - (np.arange(mean.shape[0]) + 0.5) * 30

    def lines(ax, names, lw):
        for n in names:
            if n in res and res[n].any():
                ax.contour(xs, ys, res[n].astype(float), levels=[0.5], colors=STYLE[n][0], linestyles=STYLE[n][1], linewidths=lw)
        ax.plot(0, 0, "^", ms=13, color="#e34948", mec="white", mew=2)

    fig = plt.figure(figsize=(24, 20), layout="constrained")
    top, low = fig.subfigures(2, 1, height_ratios=[1.15, 1])
    ax = top.subplots(1, 3)
    best = int(np.argmin(s.cloud.to_numpy()))
    ax[0].imshow(m["rgb"][best], extent=ext)
    ax[0].set_title(f"True color, {s.date.iloc[best]}", fontsize=16)
    im = water(ax[1], mean, ext)
    ax[1].set_title(f"Average of {len(s)} dates", fontsize=16)
    water(ax[2], mean, ext)
    ax[2].set_title("Close-up of the average", fontsize=16)
    near = neighbours(p, p["name"])
    for a in ax:
        lines(a, STYLE, 1.8)
        for n in near.itertuples():
            a.plot(n.x, n.y, "s", ms=11, color="#4a3aa7", mec="white", mew=2)
            a.annotate(f"{n.plant.replace(' Power Station', '')} {n.capacity_mw:.0f} MW", (n.x, n.y), xytext=(8, 6), clip_on=True,
                       textcoords="offset points", fontsize=11, color=INK, bbox={"fc": "white", "ec": "none", "alpha": 0.8, "pad": 1.5})
        a.set(xlim=ext[:2], ylim=ext[2:])
    cx, cy = (xs[np.nonzero(res["patch"])[1]].mean(), ys[np.nonzero(res["patch"])[0]].mean()) if res["patch"].any() else (0, 0)
    ax[2].set(xlim=(cx - 2000, cx + 2000), ylim=(cy - 2000, cy + 2000))
    top.colorbar(im, ax=ax, shrink=0.7, label="°C from the median of the same water")
    for a, q, e, good, r in zip(low.subplots(2, 6).ravel(), m["anom"], ex, ok, s.itertuples()):
        water(a, q, ext)
        lines(a, ["target"], 1.2)
        a.set(xlim=ext[:2], ylim=ext[2:], xticks=[], yticks=[])
        a.set_title(f"{r.date}\n" + ("not clear" if np.isnan(e) else f"target {e:+.1f} °C, {'plume' if good else 'NO plume'}"), fontsize=14)
    size = f"strip {row['size']:.0f} m" if row.type != "open" else f"patch {row['size']:.2f} km²"
    kind = {"open": "open water", "river": "river", "tidal": "tidal river"}[row.type]
    fig.suptitle(f"{p['name']} ({p.prov}, {p.mw} MW, {kind}): {'PASSES' if row['pass'] else 'FAILS'} the numeric rule. "
                 f"{size}, plume on {row.shown} of {row.countable} countable dates", fontsize=20)
    fig.legend(handles=[Line2D([], [], color=c, ls=ls, lw=2.5, label=LABEL[n]) for n, (c, ls) in STYLE.items()]
               + [Line2D([], [], marker="^", ls="", ms=13, color="#e34948", label="candidate"),
                  Line2D([], [], marker="s", ls="", ms=11, color="#4a3aa7", label="other coal plant"),
                  Line2D([], [], marker="s", ls="", ms=13, color=LAND, mec="#999", label="land, shore or cloud")],
               loc="outside lower center", ncols=7, fontsize=14)
    fig.savefig(out, dpi=60)
    plt.close(fig)


def main() -> None:
    idx, res = pd.read_csv(B.INDEX), pd.read_csv(B.OUT).set_index("key")
    Path("data/china/plan_b").mkdir(exist_ok=True)
    only = sys.argv[1:]
    for i, (key, p) in enumerate(B.candidates().iterrows(), 1):
        if only and key not in only:
            continue
        row = res.loc[key]
        out = f"data/china/plan_b/{'pass' if row['pass'] else 'fail'}_{i:02d}_{key}.png"
        sheet(key, p, idx[(idx.key == key) & idx.ok], row, out)
        print(out, flush=True)


if __name__ == "__main__":
    main()
