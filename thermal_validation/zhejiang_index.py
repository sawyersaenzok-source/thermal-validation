"""Plan B, Zhejiang: passes -> site z-scores -> provincial index -> scores. Rules in PLAN.md 2.10.

Run: python -m thermal_validation.zhejiang_index passes     (both sensors, every downloaded scene)
     python -m thermal_validation.zhejiang_index night      (blind night check, 2019-2022)
     python -m thermal_validation.zhejiang_index coverage   (usable quarters, no generation data)
     python -m thermal_validation.zhejiang_index gate2      (opens Ember 2019-2022; needs approval)
     python -m thermal_validation.zhejiang_index gate3      (opens the locked period, once; needs approval)
"""
import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

from thermal_validation.china_blind import on_grid
from thermal_validation.china_gate_a import summer
from thermal_validation.imagery import st_kelvin
from thermal_validation.zhejiang import ROOT, SITES

OUTLINES = Path("config/zhejiang_outlines.npz")
NIGHT_SITES = Path("config/zhejiang_night_sites.txt")  # written by the night check, then committed
EMBER, EMBER_HASH = ROOT / "ember_provincial.csv", Path("config/ember_sha256.txt")
GATE2, GATE3 = ROOT / "gate2.txt", ROOT / "gate3.txt"
PASSES = ROOT / "passes.csv"
BASE = ("2019-01-01", "2023-01-01")
DEV = pd.period_range("2019Q1", "2022Q4", freq="Q")
LOCKED = pd.period_range("2023Q1", "2026Q3", freq="Q")
# GW online before 2019, then additions (PLAN.md 2.10, amendment 2)
GW = {"beilun": 5.10, "yueqing": 2.52, "yuhuan": 4.20, "ninghai": 4.40, "wushashan": 2.40, "liuheng": 2.00}
ADDED = {"beilun": [("2025-07-06", 1.0), ("2025-11-03", 1.0)], "yueqing": [("2023-04-27", 1.0), ("2023-06-13", 1.0)],
         "liuheng": [("2024-07-11", 1.0), ("2024-11-18", 1.0)]}
STEAM = {"yuhuan": "2020Q3", "wushashan": "2022Q3", "liuheng": "2023Q1"}


def capacity(site: str, q: pd.Period) -> float:
    """GW online, averaged over the quarter's days."""
    days = pd.date_range(q.start_time.normalize(), q.end_time.normalize())
    return GW[site] + sum(gw * (days >= pd.Timestamp(d)).mean() for d, gw in ADDED.get(site, []))


def measure(k, clear, m) -> dict:
    """dT and placebo dT by the 80% rule. NaN pixels count as not clear."""
    clear = clear & np.isfinite(k)
    share = {n: clear[v].mean() if v.any() else 0.0 for n, v in m.items()}
    row = {"clear": min(share["target"], share["background"])}
    if row["clear"] >= 0.8:
        b = np.median(k[m["background"] & clear])
        row["dT"] = np.percentile(k[m["target"] & clear], 90) - b
        if share["placebo"] >= 0.8:
            row["placebo"] = np.percentile(k[m["placebo"] & clear], 90) - b
    return row


def passes() -> None:
    z, rows, cache = np.load(OUTLINES), [], {}
    for sensor, name, col in (("landsat", "landsat.csv", "scene"), ("ecostress", "ecostress.csv", "granule")):
        idx = pd.read_csv(ROOT / name, dtype=str, keep_default_na=False)
        for s in idx[idx.error == ""].itertuples():
            with rasterio.open(ROOT / sensor / s.key / f"{getattr(s, col)}.tif") as d:
                a, shape, tr, crs = d.read(), d.shape, d.transform, d.crs
            at = (s.key, shape, tuple(tr), crs.to_epsg())
            if at not in cache:
                cache[at] = {n: on_grid(z[f"{s.key}_{n}"], z[f"{s.key}_grid"], shape, tr, crs) for n in ("target", "background", "placebo")}
            k, clear = (st_kelvin(a[0]), (a[1] & 0b11111) == 0) if sensor == "landsat" else (a[0], a[1] == 0)
            when = pd.to_datetime(s.t, utc=True)
            one = f"{s.path}_{when.date()}" if sensor == "landsat" else s.orbit
            rows.append({"site": s.key, "sensor": sensor, "pass": one, "when": when, **measure(k, clear, cache[at])})
    d = pd.DataFrame(rows).sort_values("clear").drop_duplicates(["site", "sensor", "pass"], keep="last")
    d.sort_values(["site", "when"]).to_csv(PASSES, index=False)
    print(d.assign(usable=d.dT.notna()).groupby(["site", "sensor"]).usable.agg(["size", "sum"]).to_string())


def load_passes() -> pd.DataFrame:
    d = pd.read_csv(PASSES)
    d["when"] = pd.to_datetime(d.when, utc=True, format="ISO8601").dt.tz_localize(None)
    return d.dropna(subset=["dT"])


def night_check(d: pd.DataFrame) -> dict:
    """Amendment 1's tidal rule, applied to nights: warm against the background and against the placebo."""
    d = d.dropna(subset=["placebo"])
    show = (d.dT >= 1) & (d.dT - d.placebo >= 1)
    s = d.when.dt.month.map(summer).astype(bool)
    return {"usable": len(d), "shown": int(show.sum()), "shown_summer": int((show & s).sum()), "shown_winter": int((show & ~s).sum()),
            "dT": d.dT.median(), "placebo": d.placebo.median(),
            "pass": bool(len(d) >= 6 and show.mean() >= 2 / 3 and (show & s).any() and (show & ~s).any() and d.dT.median() > d.placebo.median())}


def night() -> None:
    if NIGHT_SITES.exists():
        raise SystemExit("The night check is run once, and it has been.")
    d = load_passes()
    d = d[(d.sensor == "ecostress") & (d.when < BASE[1])]
    t = pd.DataFrame({k: night_check(d[d.site == k]) for k in SITES}).T
    print(t.to_string())
    NIGHT_SITES.write_text("\n".join(t.index[t["pass"].astype(bool)]) + "\n", encoding="utf-8")


def z_scores(d: pd.DataFrame, night_sites) -> pd.DataFrame:
    """Against each site and sensor's own 2019-2022 mean and spread; at least 8 baseline passes."""
    d, out = d[(d.sensor == "landsat") | d.site.isin(night_sites)], []
    for _, g in d.groupby(["site", "sensor"]):
        b = g[(g.when >= BASE[0]) & (g.when < BASE[1])]
        if len(b) < 8:
            continue
        g = g.assign(z=(g.dT - b.dT.mean()) / b.dT.std())
        pb = b.placebo.dropna()
        g["zp"] = (g.placebo - pb.mean()) / pb.std() if len(pb) >= 8 else np.nan
        out.append(g)
    return pd.concat(out)


def site_quarters(z: pd.DataFrame, col="z") -> pd.DataFrame:
    """Quarter x site mean z-score; at least 2 passes."""
    z = z.dropna(subset=[col])
    g = z.groupby([z.when.dt.to_period("Q"), "site"])[col]
    return g.mean().where(g.size() >= 2).unstack().reindex(columns=SITES)


def level(sq: pd.DataFrame, sites=SITES) -> pd.Series:
    out = {}
    for q, r in sq[list(sites)].iterrows():
        w = pd.Series({s: capacity(s, q) for s in sites})
        ok = r.notna()
        out[q] = (r[ok] * w[ok]).sum() / w[ok].sum() if ok.sum() >= 4 and w[ok].sum() >= w.sum() / 2 else np.nan
    return pd.Series(out, dtype=float)


def yoy(sq: pd.DataFrame, quarters, sites=SITES, drop_steam=False) -> pd.Series:
    """Each site against itself a year earlier, weighted by its mean capacity over the two quarters."""
    out = {}
    for q in quarters:
        num = den = total = n = 0.0
        for s in sites:
            w = (capacity(s, q) + capacity(s, q - 4)) / 2
            total += w
            start = pd.Period(STEAM[s], "Q") if s in STEAM else None
            if drop_steam and start is not None and start <= q <= start + 4:
                continue
            a, b = (sq[s].get(x, np.nan) for x in (q, q - 4))
            if np.isfinite(a) and np.isfinite(b):
                num, den, n = num + w * (a - b), den + w, n + 1
        out[q] = num / den if n >= 4 and den >= total / 2 else np.nan
    return pd.Series(out, dtype=float)


def index(quarters, night_sites=None) -> pd.DataFrame:
    """Every series the rules name. No generation data."""
    if night_sites is None:
        night_sites = NIGHT_SITES.read_text(encoding="utf-8").split()
    z = z_scores(load_passes(), night_sites)
    sq, sp = site_quarters(z), site_quarters(z, "zp")
    return pd.DataFrame({"main": yoy(sq, quarters), "placebo": yoy(sp, quarters),
                         "S1_no_beilun": yoy(sq, quarters, [s for s in SITES if s != "beilun"]),
                         "S2_steam_step": yoy(sq, quarters, drop_steam=True), "level": level(sq).reindex(quarters)})


def coverage() -> None:
    night_sites = NIGHT_SITES.read_text(encoding="utf-8").split()
    z = z_scores(load_passes(), night_sites)
    z = z[z.when < BASE[1]]
    print("passes a quarter:\n", z.groupby([z.when.dt.to_period("Q"), "site"]).size().unstack(fill_value=0).to_string())
    dev = index(DEV, night_sites)
    print("level quarters usable:", int(dev.level.notna().sum()), "of 16 | year-on-year usable, of 12:", dev.notna().sum().drop("level").to_dict())


# ---------- generation data: nothing below runs without the user's approval ----------

def ember(last: str) -> pd.DataFrame:
    """Quarterly growth of fossil and coal generation per hour. Refuses locked dates until Gate 2 has passed."""
    if pd.Period(last, "Q") > DEV[-1] and not (GATE2.exists() and "CONTINUE" in GATE2.read_text(encoding="utf-8")):
        raise PermissionError("2023 onward stays closed until Gate 2 has passed.")
    if hashlib.sha256(EMBER.read_bytes()).hexdigest() != EMBER_HASH.read_text(encoding="utf-8").strip():
        raise ValueError("The Ember file is not the saved copy.")
    d = pd.read_csv(EMBER)
    d["q"] = pd.PeriodIndex(pd.to_datetime(d.Date), freq="Q")
    return growth(d[d.q <= pd.Period(last, "Q")])


def growth(d: pd.DataFrame) -> pd.DataFrame:
    """Log change on a year earlier, generation per hour, for Zhejiang and the sum of all provinces."""
    out = {}
    names = d.Province.astype(str)
    whole = names.str.lower().isin(["china", "national", "total"])
    for fuel, tag in (("Fossil", "fossil"), ("Coal", "coal")):
        f = d[d["Electricity source"] == fuel]
        for lab, g in ((tag, f[names[f.index] == "Zhejiang"]), (f"{tag}_national", f[~whole[f.index]])):
            s = g.groupby("q")["Generation (TWh)"].sum()
            months = g.groupby("q").Date.nunique()
            s = s[months == 3] / [24 * ((q.end_time - q.start_time).days + 1) for q in s[months == 3].index]
            out[lab] = np.log(s) - np.log(s.shift(4))
    return pd.DataFrame(out)


def corr(a, b) -> float:
    ok = np.isfinite(a) & np.isfinite(b)
    return float(np.corrcoef(a[ok], b[ok])[0, 1]) if ok.sum() >= 4 else np.nan


def interval(a, b, n=2000, block=4):
    """95% interval from resampling runs of 4 quarters (wrapping round), seed 0."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    rng, size = np.random.default_rng(0), len(a)
    got = []
    for _ in range(n):
        start = rng.integers(0, size, int(np.ceil(size / block)))
        i = ((start[:, None] + np.arange(block)) % size).ravel()[:size]
        got.append(corr(a[i], b[i]))
    return tuple(np.nanpercentile(got, [2.5, 97.5]))


def errors(dev, locked):
    """Out-of-sample error of national growth alone, and with the index added. Weights from 2020-2022."""
    out = []
    use = locked.dropna(subset=["main", "fossil", "fossil_national"])
    fit = dev.dropna(subset=["main", "fossil", "fossil_national"])
    for cols in (["fossil_national"], ["fossil_national", "main"]):
        x, y = np.column_stack([np.ones(len(fit)), fit[cols]]), fit.fossil.to_numpy()
        w = np.linalg.lstsq(x, y, rcond=None)[0]
        out.append(float(np.sqrt(np.mean((np.column_stack([np.ones(len(use)), use[cols]]) @ w - use.fossil) ** 2))))
    return tuple(out)


def verdict(r, lo, placebo, err_national, err_both, usable) -> str:
    """Fail first, then pass, otherwise undecided (PLAN.md 2.10, amendment 2). A missing number can't pass."""
    if r < 0.20 or r <= placebo:
        return "FAIL"
    return "PASS" if r >= 0.50 and lo > 0 and r > placebo and err_both < err_national and usable >= 12 else "UNDECIDED"


def gate2() -> None:
    if GATE2.exists():
        raise SystemExit("Gate 2 is run once, and it has been.")
    q = DEV[4:]
    d = index(q).join(ember("2022Q4"))
    r, pl, use = corr(d.main, d.fossil), corr(d.placebo, d.fossil), int((d.main.notna() & d.fossil.notna()).sum())
    go = r >= 0.40 and r > pl and use >= 0.75 * len(q)
    GATE2.write_text(f"{'CONTINUE' if go else 'STOP'}: r {r:.2f}, placebo {pl:.2f}, usable {use} of {len(q)}\n", encoding="utf-8")
    print(GATE2.read_text(encoding="utf-8"))


def gate3() -> None:
    if GATE3.exists():
        raise SystemExit("The locked test is scored once, and it has been.")
    e = ember("2026Q3")
    dev, d = index(DEV[4:]).join(e), index(LOCKED).join(e)
    r, (lo, hi), pl = corr(d.main, d.fossil), interval(d.main, d.fossil), corr(d.placebo, d.fossil)
    err, use = errors(dev, d), int((d.main.notna() & d.fossil.notna()).sum())
    lines = [f"{verdict(r, lo, pl, *err, use)}: r {r:.2f} ({lo:.2f} to {hi:.2f}), placebo {pl:.2f}, error national {err[0]:.4f}, "
             f"with index {err[1]:.4f}, usable {use} of {len(LOCKED)}"]
    lines += [f"secondary {c}: r {corr(d[c], d.fossil):.2f}, usable {int(d[c].notna().sum())}" for c in ("S1_no_beilun", "S2_steam_step")]
    lines += [f"secondary coal: r {corr(d.main, d.coal):.2f}"]
    GATE3.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(GATE3.read_text(encoding="utf-8"))


if __name__ == "__main__":
    {"passes": passes, "night": night, "coverage": coverage, "gate2": gate2, "gate3": gate3}[sys.argv[1]]()
