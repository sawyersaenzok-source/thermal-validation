"""Exploratory checks on stage 2, written AFTER seeing its results, plus a chart.

Run: python -m thermal_validation.stage2_checks   (writes data/stage2_summary.png)
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from thermal_validation.pilot import auc, cv_predict, residual, season_design, spearman
from thermal_validation.stage2 import safe_auc


def onoff(d):
    s = d[d.state.isin(["on", "off"])].copy()
    return s.assign(on=(s.state == "on").astype(float))


def gap(s, col="dT"):
    """AUC of dT minus AUC of the season-only model."""
    return auc(s[col], s.on == 1) - auc(s.base, s.on == 1)


def summary_chart(res, title_, out):
    """AUC and MW correlation per plant, against the season-only model."""
    groups = ["cooling lake", "coal/steam, wet tower", "dry-cooled CC", "wet-cooled CC"]
    r = res[~((res.pid == 6095) & (res.pair == "power block"))].copy()
    r["g"] = r.group.map(groups.index)
    r = r.sort_values(["g", "auc"], ascending=[True, False], na_position="last").reset_index(drop=True)
    y = np.arange(len(r)) + r.g * 0.9
    fig, axes = plt.subplots(1, 2, figsize=(13, 8.5), sharey=True, layout="constrained")
    for ax, col, season, mark, chance, title in (
            (axes[0], "auc", "auc_season", 0.8, 0.5, "On/off detection (AUC)"),
            (axes[1], "rho", "rho_season", 0.4, 0.0, "MW while running (rank correlation)")):
        ax.axvline(chance, color="#999", lw=1)
        ax.axvline(mark, color="#52514e", lw=1, ls="--")
        ax.hlines(y, r[f"{col}_lo"], r[f"{col}_hi"], color="#2a78d6", lw=2)
        ax.scatter(r[col], y, color="#2a78d6", s=60, zorder=3, edgecolor="white", label="satellite dT (95% interval)")
        ax.scatter(r[season], y, color="#eb6834", marker="D", s=40, zorder=2, edgecolor="white", label="season and weather only")
        ax.set_title(title + f"; dashed = pass mark {mark}", loc="left", fontsize=11)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.grid(axis="x", color="#e5e5e5", lw=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", length=0)
    for yy, v in zip(y, r.auc):
        if np.isnan(v):
            axes[0].text(0.5, yy, "  too few off-passes", va="center", color="#52514e", fontsize=9)
    short = {55687: "Higgins", 55372: "New Harquahala", 55514: "Apex", 55129: "Desert Basin", 55463: "Redbud",
             3491: "Handley", 6194: "Tolk", 6177: "Coronado", 2956: "Seminole"}
    axes[0].set_yticks(y, [short.get(p, n) for p, n in zip(r.pid, r.name)])
    for i, g in enumerate(groups):
        axes[0].text(-0.02, y[r.g == i].min() - 0.8, g, transform=axes[0].get_yaxis_transform(), ha="right",
                     fontweight="bold", fontsize=10)
    axes[0].set_ylim(y.max() + 0.7, -1.3)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=2, frameon=False)
    fig.suptitle(title_, fontsize=13)
    fig.savefig(out, dpi=90)



def main() -> None:
    res = pd.read_csv("data/stage2_results.csv")
    obs = pd.read_csv("data/stage2_obs.csv", parse_dates=["when"])
    lake = obs[obs.pair == "lake discharge"]
    frames = {}
    print("Lake plants by year: AUC 2023, 2024 | rho 2023, 2024")
    for pid, d in lake.groupby("pid"):
        s = onoff(d)
        frames[pid] = s.assign(base=cv_predict(s.on, season_design(s), s.when.dt.month))
        yr = lambda x, y: x[x.when.dt.year == y]
        r = d[d.mw > 0]
        print(pid, [round(float(safe_auc(yr(s, y).dT, yr(s, y).on == 1)), 2) for y in (2023, 2024)],
              [round(float(spearman(yr(r, y).dT, yr(r, y).mw)), 2) for y in (2023, 2024)],
              "gap over season", round(gap(frames[pid]), 2))
    rng = np.random.default_rng(0)
    months = sorted(lake.ym.unique())
    by = {(p, m): g for p, f in frames.items() for m, g in f.groupby("ym")}
    for label, pids in (("7 lakes", list(frames)), ("without Sooner", [p for p in frames if p != 6095])):
        v = []
        for _ in range(1000):
            pick = rng.choice(months, len(months))
            v.append(np.nanmedian([gap(pd.concat([by[p, m] for m in pick if (p, m) in by])) for p in pids]))
        print(label, "median gap over season", round(np.median([gap(frames[p]) for p in pids]), 3),
              "95%", np.nanpercentile(v, [2.5, 97.5]).round(3))

    a = onoff(obs[obs.pid == 55514])
    a["adj"] = residual(a.dT, season_design(a))
    a["pl_adj"] = residual(a.placebo, season_design(a))
    print("Apex: adj AUC", round(auc(a.adj, a.on == 1), 2), "placebo adj AUC", round(auc(a.pl_adj, a.on == 1), 2),
          "median adj on/off", a.groupby("on").adj.median().round(2).to_dict())
    print(a[a.on == 0][["when", "dT", "adj", "bg_k"]].round(1).to_string(index=False))

    summary_chart(res, "Stage 2, 2023-2024 development data: only cooling-lake plants show a consistent signal",
                  "data/stage2_summary.png")


if __name__ == "__main__":
    main()
