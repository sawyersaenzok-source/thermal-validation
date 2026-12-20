"""EXPLORATORY Gate 0: Landsat day + ECOSTRESS night, quarterly, US lake plants. Rules in PLAN.md 2.8.

Run: python -m thermal_validation.gate0   (uses data already on disk)
"""
import numpy as np
import pandas as pd

from thermal_validation.monthly import ci, within_r
from thermal_validation.quarterly import build, quarter, yoy

REF_YEARS, MIN_PASSES = (2023, 2024), 3
MARK_LEVEL, MARK_YOY = 0.64, 0.51


def standardise(p: pd.DataFrame, cols=("dT", "placebo")) -> pd.DataFrame:
    """z-score each plant and sensor against its own reference-year passes."""
    out = p.copy()
    for _, g in p.groupby(["pid", "sensor"]):
        ref = g[g.when.dt.year.isin(REF_YEARS)]
        for c in cols:
            out.loc[g.index, c] = (g[c] - ref[c].mean()) / ref[c].std()
    return out


def estimates(p: pd.DataFrame, gen: pd.DataFrame, min_passes: int) -> pd.DataFrame:
    m = p.groupby(["pid", "ym"]).agg(n=("dT", "size"), dT=("dT", "mean"), placebo=("placebo", "mean")).reset_index()
    return gen.merge(m[m.n >= min_passes], on=["pid", "ym"])


def main() -> None:
    land, gen, _ = build()
    eco = pd.read_csv("data/ecostress_obs.csv", parse_dates=["when"])
    eco = eco[eco.night & eco.reason.isna() & eco.mw.notna()]
    eco = eco.assign(ym=quarter(eco.when.dt.tz_localize(None) - pd.Timedelta(hours=6)))
    cols = ["pid", "ym", "when", "dT", "placebo"]
    p = pd.concat([land[cols].assign(sensor="landsat"), eco[cols].assign(sensor="eco_night")], ignore_index=True)
    p["when"] = pd.to_datetime(p.when, utc=True)
    p = standardise(p)
    both = estimates(p, gen, MIN_PASSES)
    single = {s: estimates(g, gen, 1) for s, g in p.groupby("sensor")}
    print(f"combined: {len(both)} of {len(gen)} plant-quarters, median {both.n.median():.0f} passes (Landsat alone {single['landsat'].n.median():.0f})")

    lev = lambda d, c="dT": within_r(d, c)
    chg = lambda d, c="dT": within_r(d, c, min_months=6)
    y = yoy(both, ["gen", "dT", "placebo"])
    a, b = lev(both), chg(y)
    print(f"\nCOMBINED level {a:.3f} {ci(both, lev)}, year on year {b:.3f} {ci(y, chg)} ({len(y)} pairs)")
    print(f"  placebo level {lev(both, 'placebo'):.2f}, year on year {chg(y, 'placebo'):.2f}")
    print(f"  GATE 0: level >= {MARK_LEVEL} {a >= MARK_LEVEL}, year on year >= {MARK_YOY} {b >= MARK_YOY} -> {'PASS' if a >= MARK_LEVEL and b >= MARK_YOY else 'FAIL'}")

    print("\nLike for like, on the same plant-quarters")
    for s, d in single.items():
        j = both.merge(d[["pid", "ym", "dT"]].rename(columns={"dT": "one"}), on=["pid", "ym"])
        k = yoy(j, ["gen", "dT", "one"])
        print(f"  {s}: {len(j)} quarters, level {lev(j, 'one'):.2f} vs combined {lev(j):.2f}, gain {ci(j, lambda x: lev(x) - lev(x, 'one'))}; "
              f"{len(k)} pairs, year on year {chg(k, 'one'):.2f} vs {chg(k):.2f}, gain {ci(k, lambda x: chg(x) - chg(x, 'one'))}")
    print("\nPer plant level", {int(i): round(lev(d), 2) for i, d in both.groupby("pid")})
    both.to_csv("data/gate0.csv", index=False)


if __name__ == "__main__":
    main()
