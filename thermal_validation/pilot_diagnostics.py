"""Exploratory follow-ups, written AFTER seeing the pilot results.

Prints within-quarter AUC, dT change across on/off switches, and the dT-load
rank correlation at shifted times; saves data/pilot_timeline.png.
Run: python -m thermal_validation.pilot_diagnostics
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from thermal_validation.pilot import auc, load_series, spearman
from thermal_validation.timeutil import campd_hour


def within_auc(d, key, col="dT"):
    """AUC comparing on- and off-passes only within the same `key` group."""
    num = den = 0
    for _, g in d.groupby(key):
        n = int(g.on.sum() * (~g.on).sum())
        if n:
            num, den = num + auc(g[col], g.on) * n, den + n
    return num / den if den else np.nan


def switches(s, max_gap_days=24):
    """dT change between consecutive on/off passes where the state flipped."""
    s = s.sort_values("when")
    prev, change = s.on.shift(), s.dT.diff()
    close = s.when.diff().dt.days <= max_gap_days
    return change[close & s.on & (prev == False)], change[close & ~s.on & (prev == True)]  # noqa: E712


def main() -> None:
    plants = pd.read_csv("config/plants.csv").set_index("plant_id")
    obs = pd.read_csv("data/pilot_obs.csv", parse_dates=["when"])
    obs = obs[obs.pair != "power block"]
    fig, axes = plt.subplots(3, 1, figsize=(11, 10), sharex=True, layout="constrained")
    for ax, (pid, d) in zip(axes, obs.groupby("pid", sort=False)):
        s = d[d.state.isin(["on", "off"])].copy()
        s["on"], s["q"] = s.state == "on", s.when.dt.quarter
        up, down = switches(s)
        print(f"{plants.name[pid]}: within-quarter AUC {within_auc(s, 'q'):.2f}; "
              f"switch on: dT rose {(up > 0).sum()}/{len(up)} (median {up.median():+.1f}); "
              f"switch off: dT fell {(down < 0).sum()}/{len(down)} (median {down.median():+.1f})")
        load = load_series(pid)
        t = [pd.Timestamp(a) + pd.Timedelta(hours=h)
             for a, h in (campd_hour(w.to_pydatetime(), plants.state[pid]) for w in d.when)]
        print("  load offset (h) -> rho:", {
            h: round(float(spearman(d.dT, load.reindex([x + pd.Timedelta(hours=h) for x in t]))), 2)
            for h in (-168, -72, -24, -6, 0, 6, 24, 72, 168)})
        for on, color, marker, label in ((True, "#eb6834", "o", "running"), (False, "#2a78d6", "s", "off")):
            g = s[s.on == on]
            ax.scatter(g.when, g.dT, c=color, marker=marker, s=40, edgecolor="white", linewidth=1, label=label)
        ax.axhline(0, color="#999", lw=0.8)
        ax.set_title(f"{plants.name[pid]}: {d.pair.iloc[0]}", loc="left")
        ax.set_ylabel("plant minus background, °C")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#e5e5e5", lw=0.6)
        ax.set_axisbelow(True)
    axes[0].legend(frameon=False, ncols=2, loc="upper right", bbox_to_anchor=(1, 1.15))
    fig.savefig("data/pilot_timeline.png", dpi=90)


if __name__ == "__main__":
    main()
