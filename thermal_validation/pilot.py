"""Plant dT vs. gross load, development years 2023-2024 only.

Rules (PLAN.md), fixed before the first run:
- Tier 1 scenes, one per plant per day; background and target each >= 80% clear,
  target >= 80% valid data. (The pilot in FINDINGS.md kept cloudy targets.)
- dT = 90th percentile of target ST minus median of clear background ST.
- on = load > 0 in the overpass hour and the 3 before; off = 0 in all four;
  anything mixed is dropped from the on/off test.
Run: python -m thermal_validation.pilot
"""
import numpy as np
import pandas as pd
import rasterio

from thermal_validation.imagery import st_kelvin
from thermal_validation.outlines import OUTLINES, box, is_clear, mask, to_crs
from thermal_validation.outlines_stage2 import STAGE2
from thermal_validation.timeutil import campd_hour

YEARS = (2023, 2024)
# Non-plant sites chosen from aerial photos before any result was computed.
PLACEBO = {
    (6095, "lake discharge"): box(-600, -4400, -100, -3900),  # separate southwest basin
    (6095, "power block"): [(-540, -750), (-280, -870), (-130, -540), (-300, -490)],  # switchyard
    (55687, "condenser + turbines"): box(450, -130, 645, 55),  # cleared pad
    (55372, "power block + towers"): box(110, 385, 290, 555),  # bare yard with sheds
}


MIN_CLEAR = 0.8


def drop_reason(bg_clear, target_clear, target_valid) -> str:
    """Why a pass is unusable, or '' to keep it."""
    if bg_clear < MIN_CLEAR:
        return "background cloud"
    if target_valid < MIN_CLEAR:
        return "target no data"
    if target_clear < MIN_CLEAR:
        return "target cloud"
    return ""


def auc(score, on) -> float:
    """P(random on-pass scores above random off-pass); ties count half."""
    score, on = np.asarray(score, float), np.asarray(on, bool)
    n1, n0 = on.sum(), (~on).sum()
    if not n1 or not n0:
        return np.nan
    return (pd.Series(score).rank().to_numpy()[on].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def spearman(a, b) -> float:
    a, b = pd.Series(np.asarray(a, float)).rank(), pd.Series(np.asarray(b, float)).rank()
    return a.corr(b) if len(a) > 2 else np.nan


def state(load4) -> str:
    """'on', 'off' or 'mixed' from the overpass hour and the 3 hours before."""
    v = np.asarray(load4, float)
    if np.isnan(v).any() or len(v) != 4:
        return "missing"
    return "on" if (v > 0).all() else "off" if (v == 0).all() else "mixed"


def season_design(d: pd.DataFrame) -> np.ndarray:
    """Intercept, annual cycle, background temperature, orbit path: no plant information."""
    w = 2 * np.pi * d.when.dt.day_of_year / 365.25
    cols = [np.ones(len(d)), np.sin(w), np.cos(w), (d.bg_k - d.bg_k.mean()) / d.bg_k.std()]
    cols += [(d.path == p).astype(float) for p in sorted(d.path.unique())[1:]]
    return np.column_stack(cols).astype(float)


def residual(y, X) -> np.ndarray:
    y = np.asarray(y, float)
    return y - X @ np.linalg.lstsq(X, y, rcond=None)[0]


def cv_predict(y, X, groups) -> np.ndarray:
    """Least-squares prediction, leaving out one calendar month at a time."""
    y, groups, out = np.asarray(y, float), np.asarray(groups), np.full(len(y), np.nan)
    for g in np.unique(groups):
        t = groups == g
        out[t] = X[t] @ np.linalg.lstsq(X[~t], y[~t], rcond=None)[0]
    return out


def boot(d, fn, n=2000, seed=0):
    """95% interval resampling whole calendar months, since nearby passes are alike."""
    rng = np.random.default_rng(seed)
    parts = [g for _, g in d.groupby("ym")]
    v = [fn(pd.concat([parts[i] for i in rng.integers(len(parts), size=len(parts))])) for _ in range(n)]
    return np.nanpercentile(v, [2.5, 97.5])


def shuffle_p(d, fn, col, n=2000, seed=0):
    """One-sided p: share of within-quarter shuffles of `col` scoring at least as high."""
    rng, obs, hits = np.random.default_rng(seed), fn(d), 0
    q = d.when.dt.quarter.to_numpy()
    for _ in range(n):
        v = d[col].to_numpy().copy()
        for k in np.unique(q):
            v[q == k] = rng.permutation(v[q == k])
        hits += fn(d.assign(**{col: v})) >= obs
    return (hits + 1) / (n + 1)


def load_series(pid: int, years=YEARS) -> pd.Series:
    d = pd.concat(pd.read_csv(f"data/load/{pid}_{y}.csv") for y in years)
    t = pd.to_datetime(d.date) + pd.to_timedelta(d.hour, unit="h")
    return d.grossLoad.fillna(0).groupby(t).sum().sort_index()


def outlines_for(pid: int) -> dict:
    """epsg plus {pair name: {target, background, placebo}} for any plant."""
    if pid in OUTLINES:
        c = OUTLINES[pid]
        return {"epsg": c["epsg"], "pairs": {k: {**v, "placebo": PLACEBO[pid, k]} for k, v in c["pairs"].items()}}
    c = STAGE2[pid]
    return {"epsg": c["epsg"], "pairs": {c["pair"]: {k: c[k] for k in ("target", "background", "placebo")}}}


def observations(pid: int, plants: pd.DataFrame, years=YEARS, suffix="") -> pd.DataFrame:
    cfg, load = outlines_for(pid), load_series(pid, years)
    lon, lat, st = plants.lon[pid], plants.lat[pid], plants.state[pid]
    idx = pd.read_csv(f"data/imagery/{pid}_index{suffix}.csv")
    idx["when"] = pd.to_datetime(idx.datetime, utc=True)
    idx = idx[(idx.tier == "T1") & idx.when.dt.year.isin(years)]
    idx = idx.assign(day=idx.when.dt.date).drop_duplicates("day")
    rows, dropped = [], []
    for r in idx.itertuples():
        with rasterio.open(r.file) as d:
            k, clear, crs, tr = st_kelvin(d.read(1)), is_clear(d.read(3)), d.crs, d.transform
        date, hour = campd_hour(r.when.to_pydatetime(), st)
        t = pd.Timestamp(date) + pd.Timedelta(hours=hour)
        back = lambda n: load.reindex(pd.date_range(t - pd.Timedelta(hours=n - 1), t, freq="h"))
        for pair, polys in cfg["pairs"].items():
            m = {n: mask(to_crs(p, lon, lat, cfg["epsg"], crs), k.shape, tr)
                 for n, p in polys.items()}
            bg = k[m["background"] & clear]
            valid = np.isfinite(k[m["target"]]).mean()
            reason = drop_reason(clear[m["background"]].mean(), clear[m["target"]].mean(), valid)
            if reason or not np.isfinite(bg).any():
                dropped.append({"pid": pid, "pair": pair, "reason": reason or "background no data",
                                "state": state(back(4))})
                continue
            b = np.nanmedian(bg)
            pl = k[m["placebo"]]
            rows.append({
                "pid": pid, "pair": pair, "scene": r.scene, "when": r.when, "path": r.path, "bg_k": b,
                "dT": np.nanpercentile(k[m["target"]], 90) - b,
                "dT_mean": np.nanmean(k[m["target"]]) - b,
                "placebo": np.nanpercentile(pl, 90) - b if np.isfinite(pl).mean() >= 0.8 else np.nan,
                "target_clear": clear[m["target"]].mean(), "state": state(back(4)),
                "hour": t, "mw": load.get(t, np.nan), **{f"mw{n}": back(n).mean() for n in (3, 6, 24)},
            })
    if dropped:
        print("dropped passes:\n", pd.DataFrame(dropped).value_counts(["pid", "pair", "reason", "state"], sort=False).to_string())
    out = pd.DataFrame(rows)
    out["ym"] = out.when.dt.strftime("%Y-%m")
    return out


def summarize(d: pd.DataFrame) -> dict:
    s = d[d.state.isin(["on", "off"])].copy()
    s["on"] = (s.state == "on").astype(float)
    X = season_design(s)
    s["adj"] = residual(s.dT, X)
    f = lambda x: auc(x.dT, x.on == 1)
    g = lambda x: auc(x.adj, x.on == 1)
    groups = s.when.dt.month
    base = cv_predict(s.on, X, groups)
    both = cv_predict(s.on, np.column_stack([X, s.dT - s.dT.mean()]), groups)
    p = s.dropna(subset=["placebo"])
    tc = s[s.target_clear >= 0.8]
    spells = (s.sort_values("when").on.diff().fillna(1) != 0).sum()
    out = {"passes": len(d), "on": int(s.on.sum()), "off": int((s.on == 0).sum()), "mixed": int((d.state == "mixed").sum()),
           "spells": int(spells), "AUC": f(s), "AUC_ci": boot(s, f).round(2), "AUC_p": shuffle_p(s, f, "on"),
           "AUC_adj": g(s), "AUC_adj_ci": boot(s, g).round(2), "AUC_season": auc(base, s.on == 1),
           "AUC_season+dT": auc(both, s.on == 1), "AUC_placebo": auc(p.placebo, p.on == 1),
           "AUC_mean": auc(s.dT_mean, s.on == 1), "AUC_targetclear": f"{f(tc):.3f} (n={len(tc)})",
           "dT_on": s.dT[s.on == 1].median(), "dT_off": s.dT[s.on == 0].median()}
    r = d[d.mw > 0].copy()
    r["adj"] = residual(r.dT, season_design(r))
    h = lambda x: spearman(x.dT, x.mw)
    a = lambda x: spearman(x.adj, x.mw)
    rp = r.dropna(subset=["placebo"])
    out |= {"n_run": len(r), "mw_iqr": np.percentile(r.mw, [25, 75]).round(), "rho": h(r), "rho_ci": boot(r, h).round(2),
            "rho_p": shuffle_p(r, h, "mw"), "rho_adj": a(r), "rho_adj_ci": boot(r, a).round(2),
            "rho_placebo": spearman(rp.placebo, rp.mw), **{f"rho_{n}h": spearman(r.dT, r[f"mw{n}"]) for n in (3, 6, 24)}}
    return out


def main() -> None:
    plants = pd.read_csv("config/plants.csv").set_index("plant_id")
    obs = pd.concat([observations(p, plants) for p in OUTLINES], ignore_index=True)
    obs.to_csv("data/pilot_obs.csv", index=False)
    res = {f"{plants.name[p]} | {pair}": summarize(g) for (p, pair), g in obs.groupby(["pid", "pair"], sort=False)}
    out = pd.DataFrame(res)
    out.to_csv("data/pilot_results.csv")
    for k, v in res.items():
        print("\n" + k)
        for n, x in v.items():
            print(f"  {n:16} {x:.3f}" if isinstance(x, float) else f"  {n:16} {x}")


if __name__ == "__main__":
    main()
