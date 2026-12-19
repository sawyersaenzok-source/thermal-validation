"""EXPLORATORY: monthly activity from lake-plant passes vs. EPA monthly generation.

Rules are in PLAN.md 2.1. Run: python -m thermal_validation.monthly
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from thermal_validation.pilot import load_series, residual, season_design

YEARS = (2023, 2024, 2025, 2026)
MIN_MONTHS, USABLE = 8, 0.70


def passes() -> pd.DataFrame:
    d = pd.concat([pd.read_csv(f"data/{f}_obs.csv", parse_dates=["when"]) for f in ("stage2", "final")])
    d = d[d.pair == "lake discharge"].dropna(subset=["mw"]).copy()
    d["adj"] = np.nan
    for _, g in d.groupby("pid"):
        d.loc[d.pid == g.pid.iloc[0], "adj"] = residual(g.dT, season_design(g))
    return d


def truth(pid: int) -> pd.Series:
    s = load_series(pid, YEARS)
    return s.groupby(s.index.strftime("%Y-%m")).mean()


def within_r(d, x, y="gen", min_months=MIN_MONTHS) -> float:
    """Correlation pooled over plants after scaling each plant by its own mean and SD."""
    d = d.dropna(subset=[x, y])
    d = d[d.groupby("pid")[x].transform("size") >= min_months]
    if d.empty:
        return np.nan
    z = d.groupby("pid")[[x, y]].transform(lambda v: (v - v.mean()) / v.std())
    return float((z[x] * z[y]).sum() / np.sqrt((z[x] ** 2).sum() * (z[y] ** 2).sum()))


def ci(d, fn, n=1000, seed=0):
    rng, by = np.random.default_rng(seed), dict(list(d.groupby("ym")))
    keys = sorted(by)
    v = [fn(pd.concat([by[k] for k in rng.choice(keys, len(keys))])) for _ in range(n)]
    return np.nanpercentile(v, [2.5, 97.5]).round(2)


def subsample(p, gen, k, col, reps=200, seed=0):
    """Mean score when every month keeps only k randomly chosen passes."""
    rng, out = np.random.default_rng(seed), []
    for _ in range(reps):
        q = p.assign(r=rng.random(len(p))).sort_values("r").groupby(["pid", "ym"]).head(k)
        m = q.groupby(["pid", "ym"])[col].mean().rename("x").reset_index().merge(gen, on=["pid", "ym"])
        out.append(within_r(m, "x", min_months=5))
    return float(np.mean(out))


def needed(ks, rs, target=USABLE):
    """Fit r(k) = r_inf * sqrt(k / (k + c)) on a grid; passes needed to reach target."""
    best = min(((sum((r - a * np.sqrt(k / (k + c))) ** 2 for k, r in zip(ks, rs)), a, c)
                for a in np.linspace(0.2, 1, 161) for c in np.linspace(0, 12, 241)))
    _, a, c = best
    return a, c, (c * target**2 / (a**2 - target**2) if a > target else np.inf)


def main() -> None:
    p = passes()
    gen = pd.concat([truth(i).rename("gen").rename_axis("ym").reset_index().assign(pid=i) for i in p.pid.unique()])
    gen = gen.sort_values(["pid", "ym"])
    gen["last"] = gen.groupby("pid").gen.shift()
    gen["moy"] = gen.ym.str[5:]
    g = gen.groupby(["pid", "moy"]).gen
    gen["clim"] = (g.transform("sum") - gen.gen) / (g.transform("size") - 1)
    m = p.groupby(["pid", "ym"]).agg(n=("dT", "size"), dT=("dT", "mean"), adj=("adj", "mean"),
                                     mw_pass=("mw", "mean"), placebo=("placebo", "mean")).reset_index()
    m = gen.merge(m, on=["pid", "ym"], how="left")
    m["n"] = m.n.fillna(0).astype(int)
    m.to_csv("data/monthly.csv", index=False)
    print("plant-months", len(m), "by passes:", m.n.value_counts().sort_index().to_dict())
    has = m[m.n > 0]
    print("\nAll months with a pass: r within plant")
    for c in ("dT", "adj", "placebo", "mw_pass", "clim", "last"):
        print(f"  {c:8} {within_r(has, c):.2f} {ci(has, lambda x: within_r(x, c))}")
    print("\nBy actual passes in the month (dT, adj, perfect sensor)")
    for lo, hi in ((1, 1), (2, 2), (3, 3), (4, 9), (2, 9), (3, 9)):
        d = has[has.n.between(lo, hi)]
        print(f"  {lo}-{hi}: months {len(d)}", *[f"{c} {within_r(d, c, min_months=5):.2f}" for c in ("dT", "adj", "mw_pass")])
    p4 = p.merge(m.loc[m.n >= 4, ["pid", "ym"]], on=["pid", "ym"])
    print("\nSubsampled, months with >= 4 passes:", p4.groupby(["pid", "ym"]).ngroups, "months at", p4.pid.nunique(), "plants")
    for c in ("dT", "adj", "mw"):
        r = [subsample(p4, gen, k, c) for k in (1, 2, 3, 4)]
        a, b, k = needed((1, 2, 3, 4), r)
        print(f"  {c:4} k=1-4: {np.round(r, 2)}; fit ceiling {a:.2f}, passes for r=0.70: {k:.1f}")
    print("\nPer plant r (dT, adj), months")
    for i, d in has.groupby("pid"):
        print(f"  {i} {within_r(d, 'dT'):.2f} {within_r(d, 'adj'):.2f} n={len(d)}")

    b = has.dropna(subset=["last", "clim", "dT"]).copy()
    z = b.groupby("pid")[["gen", "last", "clim", "dT", "adj"]].transform(lambda v: (v - v.mean()) / v.std())
    z["ym"] = b.ym

    def r2(d, cols):
        return 1 - (residual(d.gen, d[cols].to_numpy(float)) ** 2).sum() / (d.gen**2).sum()

    print("\nDoes dT add to calendar + last month? R2", round(r2(z, ["clim", "last"]), 3), "->",
          round(r2(z, ["clim", "last", "dT"]), 3), "gain", ci(z, lambda x: r2(x, ["clim", "last", "dT"]) - r2(x, ["clim", "last"])))
    A = z[["clim", "last", "dT"]].to_numpy(float)
    print("  dT weight", np.linalg.lstsq(A, z.gen, rcond=None)[0].round(2)[-1])

    zz = m.assign(**{c: m.groupby("pid")[c].transform(lambda v: (v - v.mean()) / v.std())
                     for c in ("gen", "dT", "adj", "clim", "last", "placebo")})
    f = zz[zz.n > 0].groupby("ym")[["gen", "dT", "adj", "placebo", "clim", "last"]].mean()
    f["plants"], f["passes"] = zz[zz.n > 0].groupby("ym").size(), zz.groupby("ym").n.sum()
    f = f[f.plants >= 3]
    print(f"\nFleet index: {len(f)} months, median {f.passes.median():.0f} passes a month")
    for c in ("dT", "adj", "placebo", "clim", "last"):
        print(f"  {c:8} r {f[c].corr(f.gen):.2f}")
    yoy = lambda s: s - s.reindex([f"{int(i[:4]) - 1}{i[4:]}" for i in s.index]).to_numpy()
    y = pd.DataFrame({c: yoy(f[c]) for c in ("gen", "dT")}).dropna()
    print(f"  year-on-year change: r {y.dT.corr(y.gen):.2f} (n={len(y)})")

    fig, ax = plt.subplots(figsize=(11, 4.5), layout="constrained")
    x = pd.to_datetime(f.index)
    ax.plot(x, f.gen, color="#2a78d6", lw=2, label="EPA generation")
    ax.plot(x, f.dT, color="#eb6834", lw=2, ls="--", marker="o", ms=5, label="satellite dT")
    ax.axhline(0, color="#999", lw=0.8)
    ax.set_ylabel("average of plant z-scores")
    ax.set_title("Exploratory: 7 US lake plants combined, monthly", loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5", lw=0.6)
    ax.legend(frameon=False, ncols=2)
    fig.savefig("data/monthly_fleet.png", dpi=90)


if __name__ == "__main__":
    main()
