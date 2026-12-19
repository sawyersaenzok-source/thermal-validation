"""EXPLORATORY: quarterly activity from lake-plant passes vs. EPA generation. Rules in PLAN.md 2.7.

Run: python -m thermal_validation.quarterly
"""
import numpy as np
import pandas as pd

from thermal_validation.monthly import YEARS, ci, passes, residual, within_r
from thermal_validation.pilot import load_series

MIN_Q, MIN_DRAW = 8, 8


def quarter(t) -> pd.Series:
    t = pd.DatetimeIndex(t)
    return t.year.astype(str) + "Q" + t.quarter.astype(str)


def year_ago(q: str) -> str:
    return f"{int(q[:4]) - 1}{q[4:]}"


def yoy(d: pd.DataFrame, cols) -> pd.DataFrame:
    """Change from the same quarter a year earlier, per plant; quarters without both are dropped."""
    k = d.set_index(["pid", "ym"])[cols]
    prev = k.reindex([(p, year_ago(q)) for p, q in k.index]).to_numpy()
    return (k - prev).dropna().reset_index()


def draw(p, gen, k, col, reps=200, seed=0):
    """Mean scores (level, year on year) when every plant-quarter keeps k random passes."""
    rng, lev, chg = np.random.default_rng(seed), [], []
    for _ in range(reps):
        q = p.assign(r=rng.random(len(p))).sort_values("r").groupby(["pid", "ym"]).head(k)
        m = q.groupby(["pid", "ym"])[col].mean().rename("x").reset_index().merge(gen, on=["pid", "ym"])
        lev.append(within_r(m, "x", min_months=5))
        chg.append(within_r(yoy(m, ["x", "gen"]), "x", min_months=3))
    return np.nanmean(lev), np.nanmean(chg)


def build():
    """Pass table and plant-quarter table. 'ym' holds the quarter so the monthly helpers apply."""
    p = passes()
    local = p.when.dt.tz_localize(None) - pd.Timedelta(hours=6)  # TX and OK standard time
    p["ym"] = quarter(local)
    g = []
    for pid in p.pid.unique():
        s = load_series(pid, YEARS)
        s = s[s.index < "2026-10-01"]
        g.append(s.groupby(quarter(s.index)).mean().rename("gen").rename_axis("ym").reset_index().assign(pid=pid))
    gen = pd.concat(g).sort_values(["pid", "ym"])
    gen["last"] = gen.groupby("pid").gen.shift()
    c = gen.groupby(["pid", gen.ym.str[4:]]).gen
    gen["clim"] = (c.transform("sum") - gen.gen) / (c.transform("size") - 1)
    m = p.groupby(["pid", "ym"]).agg(n=("dT", "size"), dT=("dT", "mean"), adj=("adj", "mean"),
                                     mw_pass=("mw", "mean"), placebo=("placebo", "mean")).reset_index()
    m = gen.merge(m, on=["pid", "ym"], how="left")
    return p, gen[["pid", "ym", "gen"]], m.assign(n=m.n.fillna(0).astype(int))


def main() -> None:
    p, gen, m = build()
    m.to_csv("data/quarterly.csv", index=False)
    has = m[m.n > 0]
    print("plant-quarters", len(m), "passes: median", m.n.median(), "quartiles", m.n.quantile([.25, .75]).tolist(), "none", (m.n == 0).sum())
    cols = ["dT", "adj", "placebo", "mw_pass", "clim", "last"]
    print("\nLevel, all quarters with a pass")
    for c in cols:
        print(f"  {c:8} {within_r(has, c):.2f} {ci(has, lambda x: within_r(x, c))}")
    y = yoy(has, ["gen", "dT", "adj", "placebo", "mw_pass"])
    print(f"\nYear-on-year change, {len(y)} plant-quarters")
    for c in ("dT", "adj", "placebo", "mw_pass"):
        print(f"  {c:8} {within_r(y, c, min_months=6):.2f} {ci(y, lambda x: within_r(x, c, min_months=6))}")
    print("\nBy actual passes in the quarter (dT, perfect sensor)")
    for lo, hi in ((1, 3), (4, 7), (8, 12), (13, 40)):
        d = has[has.n.between(lo, hi)]
        print(f"  {lo}-{hi}: {len(d)} quarters, dT {within_r(d, 'dT', min_months=5):.2f}, MW at pass {within_r(d, 'mw_pass', min_months=5):.2f}")
    pk = p.merge(m.loc[m.n >= MIN_DRAW, ["pid", "ym"]], on=["pid", "ym"])
    print(f"\nRandom draws, quarters with >= {MIN_DRAW} passes: {pk.groupby(['pid', 'ym']).ngroups} at {pk.pid.nunique()} plants (level, year on year)")
    for k in range(1, 9):
        print(f"  k={k}: " + "; ".join(f"{c} " + " ".join(f"{v:.2f}" for v in draw(pk, gen, k, c)) for c in ("dT", "adj", "mw", "placebo")))
    print("\nPer plant (dT level)", {int(i): round(within_r(d, "dT"), 2) for i, d in has.groupby("pid")})

    b = has.dropna(subset=["last", "clim", "dT"])
    z = b.groupby("pid")[["gen", "last", "clim", "dT"]].transform(lambda v: (v - v.mean()) / v.std()).assign(ym=b.ym)
    r2 = lambda d, c: 1 - (residual(d.gen, d[c].to_numpy(float)) ** 2).sum() / (d.gen**2).sum()
    gain = lambda d: r2(d, ["clim", "last", "dT"]) - r2(d, ["clim", "last"])
    print(f"\nAdded to same-quarter average + last quarter: R2 {r2(z, ['clim', 'last']):.2f} -> {r2(z, ['clim', 'last', 'dT']):.2f}, gain {ci(z, gain)}")

    cap = pd.read_csv("config/plants.csv").set_index("plant_id").p95_mw
    f = has.assign(w=has.pid.map(cap), **{c: has.groupby("pid")[c].transform(lambda v: (v - v.mean()) / v.std()) for c in ("dT", "placebo")})
    f = f.groupby("ym").filter(lambda g: len(g) == 7)
    fl = f.groupby("ym").apply(lambda g: pd.Series({"gen": g.gen.sum(), "dT": np.average(g.dT, weights=g.w),
                                                    "placebo": np.average(g.placebo, weights=g.w), "clim": g.clim.sum()}))
    fy = yoy(fl.reset_index().assign(pid=0), ["gen", "dT", "placebo"])
    print(f"\nFleet as a stand-in company: {len(fl)} quarters; level dT {fl.dT.corr(fl.gen):.2f}, placebo {fl.placebo.corr(fl.gen):.2f}, "
          f"same-quarter average {fl.clim.corr(fl.gen):.2f}")
    print(f"  year on year, {len(fy)} quarters: dT {fy.dT.corr(fy.gen):.2f}, placebo {fy.placebo.corr(fy.gen):.2f}; signs agree {(np.sign(fy.dT) == np.sign(fy.gen)).mean():.0%}")
    print(fy.round(2).to_string())


if __name__ == "__main__":
    main()
