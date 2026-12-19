"""Stage 2: all 18 plants, 2023-2024. Rules are in PLAN.md, fixed before running.

Run: python -m thermal_validation.stage2   (writes data/stage2_*.csv)
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from thermal_validation.pilot import (
    auc, boot, cv_predict, load_series, observations, residual, season_design, shuffle_p, spearman,
)

NEIGHBOR = {59812: 55139, 55514: 55841}
MIN_STATE, MIN_RUN, MAX_GAP_DAYS = 5, 10, 24


def safe_auc(score, on):
    on = np.asarray(on, bool)
    return auc(score, on) if min(on.sum(), (~on).sum()) >= MIN_STATE else np.nan


def switch_changes(s, col="dT"):
    """Signed change across each on/off switch: positive = expected direction."""
    s = s.dropna(subset=[col]).sort_values("when")
    flip = s.on.diff()
    ok = (flip != 0) & flip.notna() & (s.when.diff().dt.days <= MAX_GAP_DAYS)
    return (s[col].diff() * flip)[ok].to_numpy()


def score(d):
    s = d[d.state.isin(["on", "off"])].copy()
    s["on"] = (s.state == "on").astype(float)
    r = d[d.mw > 0].copy()
    out = {"passes": len(d), "n_on": int(s.on.sum()), "n_off": int((s.on == 0).sum()),
           "spells": int((s.sort_values("when").on.diff() != 0).sum())}
    if min(out["n_on"], out["n_off"]) >= MIN_STATE:
        X, m = season_design(s), s.when.dt.month
        s["adj"] = residual(s.dT, X)
        base = cv_predict(s.on, X, m)
        both = cv_predict(s.on, np.column_stack([X, s.dT - s.dT.mean()]), m)
        s["base"], s["both"] = base, both
        p = s.dropna(subset=["placebo"])
        ci = boot(s, lambda x: auc(x.dT, x.on == 1))
        gain = boot(s, lambda x: auc(x.both, x.on == 1) - auc(x.base, x.on == 1))
        out |= {"auc": auc(s.dT, s.on == 1), "auc_lo": ci[0], "auc_hi": ci[1],
                "auc_p": shuffle_p(s, lambda x: auc(x.dT, x.on == 1), "on", n=1000),
                "auc_adj": auc(s.adj, s.on == 1), "auc_season": auc(base, s.on == 1),
                "auc_both": auc(both, s.on == 1), "gain_lo": gain[0], "gain_hi": gain[1],
                "auc_placebo": safe_auc(p.placebo, p.on == 1),
                "dT_on": s.dT[s.on == 1].median(), "dT_off": s.dT[s.on == 0].median()}
    ch, pc = switch_changes(s), switch_changes(s, "placebo")
    out |= {"switches": len(ch), "right": int((ch > 0).sum()), "pl_switches": len(pc), "pl_right": int((pc > 0).sum())}
    out["n_run"] = len(r)
    if len(r) >= MIN_RUN:
        r["adj"] = residual(r.dT, season_design(r))
        rp = r.dropna(subset=["placebo"])
        ci = boot(r, lambda x: spearman(x.dT, x.mw))
        out |= {"rho": spearman(r.dT, r.mw), "rho_lo": ci[0], "rho_hi": ci[1], "rho_adj": spearman(r.adj, r.mw),
                "rho_season": spearman(cv_predict(r.mw, season_design(r), r.when.dt.month), r.mw),
                "rho_placebo": spearman(rp.placebo, rp.mw), "rho_24h": spearman(r.dT, r.mw24)}
    return out


def neighbor_check(d, pid):
    """Rescore after removing season and the neighbor's MW from dT."""
    nb = load_series(NEIGHBOR[pid])
    d = d.assign(nb=nb.reindex(d.hour).to_numpy())
    s = d[d.state.isin(["on", "off"])].dropna(subset=["nb"])
    r = d[d.mw > 0].dropna(subset=["nb"])
    adj = lambda x: residual(x.dT, np.column_stack([season_design(x), x.nb / 100]))
    return {"pid": pid, "rho dT~neighbor": spearman(d.dT, d.nb), "rho own~neighbor load": spearman(d.mw, d.nb),
            "AUC season-adj": safe_auc(residual(s.dT, season_design(s)), s.state == "on"),
            "AUC season+neighbor-adj": safe_auc(adj(s), s.state == "on"),
            "rho season-adj": spearman(residual(r.dT, season_design(r)), r.mw), "rho season+neighbor-adj": spearman(adj(r), r.mw)}


def group_ci(obs, metric, n=1000, seed=0):
    """95% interval for a group's median, resampling shared calendar months."""
    rng, months = np.random.default_rng(seed), sorted(obs.ym.unique())
    by = {(p, m): g for (p, m), g in obs.groupby(["pid", "ym"])}
    pids, v = obs.pid.unique(), []
    for _ in range(n):
        pick = rng.choice(months, len(months))
        vals = []
        for p in pids:
            g = [by[p, m] for m in pick if (p, m) in by]
            vals.append(metric(pd.concat(g)) if g else np.nan)
        v.append(np.nanmedian(vals))
    return np.nanpercentile(v, [2.5, 97.5]).round(2)


def m_auc(d):
    s = d[d.state.isin(["on", "off"])]
    return safe_auc(s.dT, s.state == "on")


def m_rho(d):
    r = d[d.mw > 0]
    return spearman(r.dT, r.mw) if len(r) >= MIN_RUN else np.nan


def run_plant(args):
    pid, plants = args
    obs = observations(pid, plants)
    res = [{"pid": pid, "name": plants.name[pid], "pair": k, "group": plants.group[pid], **score(g)}
           for k, g in obs.groupby("pair", sort=False)]
    return obs, res, neighbor_check(obs, pid) if pid in NEIGHBOR else None


def main() -> None:
    plants = pd.read_csv("config/plants.csv").set_index("plant_id")
    with ProcessPoolExecutor(6) as ex:
        parts = list(ex.map(run_plant, [(p, plants) for p in plants.index]))
    obs = pd.concat([p[0] for p in parts], ignore_index=True)
    res = pd.DataFrame([r for p in parts for r in p[1]])
    obs.to_csv("data/stage2_obs.csv", index=False)
    res.to_csv("data/stage2_results.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 60, "display.max_rows", 100)
    cols = ["name", "pair", "passes", "n_on", "n_off", "spells"]
    print(res[cols + ["auc", "auc_lo", "auc_hi", "auc_p", "auc_adj", "auc_season", "auc_both", "gain_lo", "gain_hi",
                      "auc_placebo", "dT_on", "dT_off"]].round(2).to_string())
    print(res[["name", "pair", "switches", "right", "pl_switches", "pl_right", "n_run", "rho", "rho_lo", "rho_hi",
               "rho_adj", "rho_season", "rho_placebo", "rho_24h"]].round(2).to_string())
    print(pd.DataFrame([p[2] for p in parts if p[2]]).round(2).T.to_string())
    main_res = res[res.pair != "power block"].copy()
    main_res = pd.concat([main_res, res[(res.pair == "power block") & (res.pid != 6095)]])
    main_obs = obs[~((obs.pid == 6095) & (obs.pair == "power block"))].merge(
        plants["group"].rename("group"), left_on="pid", right_index=True)
    sets = [(g, main_res.group == g, main_obs.group == g) for g in plants.group.unique()]
    lake = "cooling lake"
    sets.append((lake + " without Sooner", (main_res.group == lake) & (main_res.pid != 6095),
                 (main_obs.group == lake) & (main_obs.pid != 6095)))
    for name, a, b in sets:
        g, o = main_res[a], main_obs[b]
        print(f"\n{name} ({len(g)} plants): " + ", ".join(
            f"{c} {g[c].median():.2f}" for c in ("auc", "auc_season", "auc_both", "auc_placebo", "auc_adj", "rho", "rho_adj",
                                                "rho_season", "rho_placebo")))
        print(f"  AUC median interval {group_ci(o, m_auc)}, rho median interval {group_ci(o, m_rho)}; switches right "
              f"{g.right.sum()}/{g.switches.sum()}, placebo {g.pl_right.sum()}/{g.pl_switches.sum()}")


if __name__ == "__main__":
    main()
