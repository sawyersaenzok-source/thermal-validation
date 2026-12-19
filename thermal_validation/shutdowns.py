"""EXPLORATORY: can lake-plant passes spot 30-day shutdowns? Rules in PLAN.md 2.4.

Run: python -m thermal_validation.shutdowns
"""
import numpy as np
import pandas as pd

from thermal_validation.monthly import YEARS, passes
from thermal_validation.pilot import load_series

T0 = pd.Timestamp("2023-01-01")


def label(load: pd.Series) -> pd.Series:
    """Per 30-day block: 'shut', 'running' or None."""
    b = (load.index - T0).days // 30
    on, full = (load > 0).groupby(b).mean(), load.groupby(b).size() == 720
    return pd.Series(np.select([full & (on == 0), full & (on >= 0.8)], ["shut", "running"], ""), on.index)


def scores(p: pd.DataFrame, col: str) -> pd.DataFrame:
    """Window score per plant-block, standardised on running passes from other blocks."""
    out = []
    for pid, g in p.groupby("pid"):
        run = g[g.label == "running"]
        for (b, lab), w in g[g.label != ""].groupby(["block", "label"]):
            ref = run.loc[run.block != b, col]
            out.append((pid, b, lab, len(w), (w[col].mean() - ref.median()) / ref.std()))
    return pd.DataFrame(out, columns=["pid", "block", "label", "n", "z"]).dropna()


def auc(s: pd.DataFrame) -> float:
    """P(shut window is colder than a running window of the same plant)."""
    win = tot = 0
    for _, g in s.groupby("pid"):
        a, b = g.z[g.label == "shut"].to_numpy(), g.z[g.label == "running"].to_numpy()
        win += (a[:, None] < b).sum() + 0.5 * (a[:, None] == b).sum()
        tot += len(a) * len(b)
    return win / tot if tot else np.nan


def main() -> None:
    p = passes()
    p["block"] = (p.when.dt.tz_localize(None) - T0).dt.days // 30
    lab = {i: label(load_series(i, YEARS)) for i in p.pid.unique()}
    p["label"] = [lab[i].get(b, "") for i, b in zip(p.pid, p.block)]
    print("windows:", {i: v.value_counts().to_dict() for i, v in lab.items()})
    for col in ("dT", "adj", "placebo"):
        s = scores(p.dropna(subset=[col]), col)
        print(f"\n{col}")
        for lo, hi in ((1, 1), (2, 2), (3, 9), (1, 9)):
            d = s[s.n.between(lo, hi)]
            r, o = d.z[d.label == "running"], d.z[d.label == "shut"]
            t = r.quantile(0.05)
            print(f"  passes {lo}-{hi}: shut {len(o)} running {len(r)} AUC {auc(d):.2f} caught at 5% false alarms {(o < t).mean():.0%}")


if __name__ == "__main__":
    main()
