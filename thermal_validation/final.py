"""Locked test: 2025-01 to 2026-09, scored once. Rules are in PLAN.md.

The season model is fitted on 2023-2024 and applied unchanged to the test period.
Run: python -m thermal_validation.final             (refuses to run a second time)
     python -m thermal_validation.final --rehearse  (old data: fit 2023, score 2024)
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from thermal_validation.pilot import auc, boot, load_series, observations, shuffle_p, spearman
from thermal_validation.stage2 import MIN_RUN, NEIGHBOR, m_auc, m_rho, safe_auc, switch_changes, MIN_STATE, group_ci

DEV, TEST = (2023, 2024), (2025, 2026)
LAKE = "cooling lake"


def design(d, ref):
    """Season design scaled with the development sample `ref`, not with `d`."""
    w = 2 * np.pi * d.when.dt.day_of_year / 365.25
    cols = [np.ones(len(d)), np.sin(w), np.cos(w), (d.bg_k - ref.bg_k.mean()) / ref.bg_k.std()]
    cols += [(d.path == p).astype(float) for p in sorted(ref.path.unique())[1:]]
    return np.column_stack(cols).astype(float)


def fit_predict(y, ref, d, extra=None):
    """Least squares fitted on `ref` (development), predicted on `d` (test)."""
    A, B = design(ref, ref), design(d, ref)
    if extra:
        A, B = np.column_stack([A, ref[extra]]), np.column_stack([B, d[extra]])
    return B @ np.linalg.lstsq(A, np.asarray(y, float), rcond=None)[0]


def onoff(d):
    s = d[d.state.isin(["on", "off"])].copy()
    return s.assign(on=(s.state == "on").astype(float))


def add_scores(dev, test):
    """Season-only, season+dT and season-adjusted columns from development fits."""
    a, s = onoff(dev), onoff(test)
    if min((a.on == 1).sum(), (a.on == 0).sum()) >= MIN_STATE:
        s["base"], s["both"] = fit_predict(a.on, a, s), fit_predict(a.on, a, s, "dT")
    else:
        s["base"] = s["both"] = np.nan
    s["adj"] = s.dT - fit_predict(a.dT, a, s)
    ar, r = dev[dev.mw > 0], test[test.mw > 0].copy()
    r["adj"], r["base"] = r.dT - fit_predict(ar.dT, ar, r), fit_predict(ar.mw, ar, r)
    return s, r


def season_auc(s, col):
    return safe_auc(s[col], s.on == 1) if s[col].notna().all() else np.nan


def score(dev, test):
    s, r = add_scores(dev, test)
    ch, pc = switch_changes(s), switch_changes(s, "placebo")
    p, rp = s.dropna(subset=["placebo"]), r.dropna(subset=["placebo"])
    out = {"passes": len(test), "n_on": int(s.on.sum()), "n_off": int((s.on == 0).sum()), "n_run": len(r),
           "auc": safe_auc(s.dT, s.on == 1), "auc_season": season_auc(s, "base"), "auc_both": season_auc(s, "both"),
           "auc_placebo": safe_auc(p.placebo, p.on == 1), "auc_adj": safe_auc(s.adj, s.on == 1),
           "dT_on": s.dT[s.on == 1].median(), "dT_off": s.dT[s.on == 0].median(),
           "switches": len(ch), "right": int((ch > 0).sum()), "pl_switches": len(pc), "pl_right": int((pc > 0).sum())}
    if not np.isnan(out["auc"]):
        out["auc_lo"], out["auc_hi"] = boot(s, lambda x: auc(x.dT, x.on == 1), n=1000)
        out["auc_p"] = shuffle_p(s, lambda x: auc(x.dT, x.on == 1), "on", n=1000)
    if len(r) >= MIN_RUN:
        out |= {"rho": spearman(r.dT, r.mw), "rho_adj": spearman(r.adj, r.mw), "rho_season": spearman(r.base, r.mw),
                "rho_placebo": spearman(rp.placebo, rp.mw)}
        out["rho_lo"], out["rho_hi"] = boot(r, lambda x: spearman(x.dT, x.mw), n=1000)
    return out, s


def neighbor(dev, test, pid, dev_years, test_years):
    """Adjusted scores before and after also removing the neighbor's MW (development fit)."""
    nb = lambda d, y: d.assign(nb=load_series(NEIGHBOR[pid], y).reindex(d.hour).to_numpy() / 100).dropna(subset=["nb"])
    a, b = nb(dev, dev_years), nb(test, test_years)
    s, r, out = onoff(b), b[b.mw > 0], {"pid": pid}
    for name, extra in (("season", None), ("season+neighbor", "nb")):
        out[f"auc adj {name}"] = safe_auc(s.dT - fit_predict(onoff(a).dT, onoff(a), s, extra), s.on == 1)
        ar = a[a.mw > 0]
        out[f"rho adj {name}"] = spearman(r.dT - fit_predict(ar.dT, ar, r, extra), r.mw)
    return out


def verdicts(auc_, season, placebo, rho, rho_lo, right, n, pl_right, pl_n):
    return {"on/off": bool(auc_ >= 0.80 and auc_ > season and auc_ > placebo),
            "MW": bool(rho >= 0.40 and rho_lo > 0),
            "switches": bool(n and right / n >= 0.75 and pl_n and pl_right / pl_n < right / n)}


def job(args):
    pid, plants, dev_years, test_years, suffix = args
    dev, test = observations(pid, plants, dev_years), observations(pid, plants, test_years, suffix)
    rows, frames = [], []
    for pair, t in test.groupby("pair", sort=False):
        out, s = score(dev[dev.pair == pair], t)
        rows.append({"pid": pid, "name": plants.name[pid], "pair": pair, "group": plants.group[pid], **out})
        frames.append(s)
    nb = neighbor(dev, test, pid, dev_years, test_years) if pid in NEIGHBOR else None
    return test, rows, pd.concat(frames), nb


def gap(s):
    return safe_auc(s.dT, s.on == 1) - season_auc(s, "base")


def main() -> None:
    rehearse = "--rehearse" in sys.argv
    name = "rehearsal" if rehearse else "final"
    done = Path(f"data/{name}_results.csv")
    if done.exists() and not rehearse:
        raise SystemExit("The locked test has already been scored. It is scored once.")
    dev_years, test_years, suffix = ((2023,), (2024,), "") if rehearse else (DEV, TEST, "_test")
    plants = pd.read_csv("config/plants.csv").set_index("plant_id")
    with ProcessPoolExecutor(6) as ex:
        parts = list(ex.map(job, [(p, plants, dev_years, test_years, suffix) for p in plants.index]))
    obs = pd.concat([p[0] for p in parts], ignore_index=True)
    res = pd.DataFrame([r for p in parts for r in p[1]])
    scored = pd.concat([p[2] for p in parts], ignore_index=True)
    obs.to_csv(f"data/{name}_obs.csv", index=False)
    res.to_csv(done, index=False)
    pd.set_option("display.width", 250, "display.max_columns", 60)
    print(res[["name", "pair", "passes", "n_on", "n_off", "auc", "auc_lo", "auc_hi", "auc_p", "auc_season", "auc_both",
               "auc_placebo", "auc_adj", "dT_on", "dT_off"]].round(2).to_string())
    print(res[["name", "pair", "n_run", "rho", "rho_lo", "rho_hi", "rho_adj", "rho_season", "rho_placebo",
               "switches", "right", "pl_switches", "pl_right"]].round(2).to_string())
    print(pd.DataFrame([p[3] for p in parts if p[3]]).round(2).T.to_string())
    keep = lambda d: d[~((d.pid == 6095) & (d.pair == "power block"))]
    res, obs, scored = keep(res), keep(obs), keep(scored)
    sets = [(g, plants.index[plants.group == g]) for g in plants.group.unique()]
    sets.insert(1, ("cooling lake without Sooner", [p for p in sets[0][1] if p != 6095]))
    for label, ids in sets:
        g, o, s = (d[d.pid.isin(ids)] for d in (res, obs, scored))
        med = {c: g[c].median() for c in ("auc", "auc_season", "auc_both", "auc_placebo", "auc_adj", "rho", "rho_adj",
                                          "rho_season", "rho_placebo")}
        rho_ci = group_ci(o, m_rho)
        sw = [int(g[c].sum()) for c in ("right", "switches", "pl_right", "pl_switches")]
        print(f"\n{label} ({len(g)} plants, {g.auc.notna().sum()} with on/off, {g.rho.notna().sum()} with MW)")
        print("  " + ", ".join(f"{k} {v:.2f}" for k, v in med.items()))
        print(f"  AUC interval {group_ci(o, m_auc)}, gap over season {np.nanmedian([gap(x) for _, x in s.groupby('pid')]):.2f}"
              f" {group_ci(s, gap)}, rho interval {rho_ci}, switches {sw[0]}/{sw[1]}, placebo {sw[2]}/{sw[3]}")
        v = verdicts(med["auc"], med["auc_season"], med["auc_placebo"], med["rho"], rho_ci[0], *sw)
        print(f"  {'VERDICT' if label == LAKE else 'secondary, same marks'}: " +
              ", ".join(f"{k} {'PASS' if x else 'FAIL'}" for k, x in v.items()))


if __name__ == "__main__":
    main()
