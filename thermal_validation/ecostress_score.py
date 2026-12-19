"""EXPLORATORY: ECOSTRESS dT vs. load at the 7 lake plants, day and night. Rules in PLAN.md 2.6.

Run: python -m thermal_validation.ecostress_score
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
import rasterio

from thermal_validation.monthly import YEARS
from thermal_validation.outlines import mask, to_crs
from thermal_validation.pilot import auc, boot, cv_predict, drop_reason, load_series, outlines_for, spearman, state
from thermal_validation.stage2 import MIN_RUN, group_ci, m_auc, m_rho, safe_auc
from thermal_validation.timeutil import campd_hour


def sun_elevation(t: pd.Timestamp, lon: float, lat: float) -> float:
    """Solar elevation in degrees (simple formula, good to about 1 degree)."""
    h = t.hour + t.minute / 60 + t.second / 3600
    g = 2 * np.pi / 365 * (t.day_of_year - 1 + (h - 12) / 24)
    eot = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g) - 0.014615 * np.cos(2 * g) - 0.040849 * np.sin(2 * g))
    dec = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g) - 0.006758 * np.cos(2 * g) + 0.000907 * np.sin(2 * g)
           - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    ha = np.radians((h * 60 + eot + 4 * lon) / 4 - 180)
    p = np.radians(lat)
    return float(np.degrees(np.arcsin(np.sin(p) * np.sin(dec) + np.cos(p) * np.cos(dec) * np.cos(ha))))


def design(d: pd.DataFrame) -> np.ndarray:
    """Season, background temperature and hour of day: no plant information."""
    w, h = 2 * np.pi * d.when.dt.day_of_year / 365.25, 2 * np.pi * (d.when.dt.hour + d.when.dt.minute / 60) / 24
    return np.column_stack([np.ones(len(d)), np.sin(w), np.cos(w), np.sin(h), np.cos(h), (d.bg_k - d.bg_k.mean()) / d.bg_k.std()])


def why_dropped(bg_clear, target_clear, bg_valid, target_valid) -> str:
    """NASA blanks cloudy pixels, so check the cloud layer first; blank but not cloud means not imaged."""
    cloud = drop_reason(bg_clear, target_clear, 1.0)
    return cloud or ("not imaged" if min(bg_valid, target_valid) < 0.8 else "")


def measure(args) -> pd.DataFrame:
    pid, scenes, p = args
    cfg, load = outlines_for(pid), load_series(pid, YEARS)
    polys = cfg["pairs"]["lake discharge"]
    rows = []
    for r in scenes.itertuples():
        with rasterio.open(f"data/ecostress/{pid}/{r.granule}.tif") as d:
            k, cloud = d.read()
            m = {n: mask(to_crs(v, p.lon, p.lat, cfg["epsg"], d.crs), d.shape, d.transform) for n, v in polys.items()}
        clear = (cloud == 0)
        when = pd.Timestamp(r.t, tz="UTC")
        date, hour = campd_hour(when.to_pydatetime(), p.state)
        t = pd.Timestamp(date) + pd.Timedelta(hours=hour)
        have = {n: np.isfinite(k[v]).mean() for n, v in m.items()}
        bg = k[m["background"] & clear & np.isfinite(k)]
        row = {"pid": pid, "orbit": r.orbit, "scene": r.scene, "when": when, "location": r.location, "obstructed": r.obstructed,
               "night": sun_elevation(when, p.lon, p.lat) < 0, "covered": have["target"] + have["background"],
               "bg_clear": clear[m["background"]].mean(), "target_clear": clear[m["target"]].mean(),
               "px": int(m["target"].sum()), "mw": load.get(t, np.nan),
               "state": state(load.reindex(pd.date_range(t - pd.Timedelta(hours=3), t, freq="h")))}
        row["reason"] = why_dropped(row["bg_clear"], row["target_clear"], have["background"], have["target"])
        if not row["reason"]:
            b = np.median(bg)
            pl = k[m["placebo"]]
            row |= {"bg_k": b, "dT": np.nanpercentile(k[m["target"]], 90) - b,
                    "placebo": np.nanpercentile(pl, 90) - b if np.isfinite(pl).mean() >= 0.8 else np.nan}
        rows.append(row)
    d = pd.DataFrame(rows)
    d = d.sort_values("covered").drop_duplicates("orbit", keep="last").sort_values("when")
    return d.assign(ym=d.when.dt.strftime("%Y-%m"))


def score(d: pd.DataFrame) -> dict:
    s = d[d.state.isin(["on", "off"])].copy()
    on = s.state == "on"
    r, out = d[d.mw > 0], {"on": int(on.sum()), "off": int((~on).sum()), "auc": safe_auc(s.dT, on)}
    if not np.isnan(out["auc"]):
        out["lo"], out["hi"] = boot(s, lambda x: auc(x.dT, x.state == "on"), n=500)
        out["auc_season"] = auc(cv_predict(on, design(s), s.when.dt.month), on)
        pl = s.dropna(subset=["placebo"])
        out["auc_placebo"] = safe_auc(pl.placebo, pl.state == "on")
        out["dT_on"], out["dT_off"] = s.dT[on].median(), s.dT[~on].median()
    if len(r) >= MIN_RUN:
        rp = r.dropna(subset=["placebo"])
        out |= {"n_run": len(r), "rho": spearman(r.dT, r.mw), "rho_placebo": spearman(rp.placebo, rp.mw)}
    return out


def report(obs: pd.DataFrame, names: pd.Series, title: str) -> None:
    print(f"\n===== {title}")
    for label, d in (("NIGHT", obs[obs.night]), ("DAY", obs[~obs.night])):
        u = d[d.reason == ""]
        t = pd.DataFrame({names[p]: score(g) for p, g in u.groupby("pid")}).T
        print(f"\n{label}: {len(d)} orbits, {len(u)} usable ({len(u) / 45 / 7:.1f} a month per plant)")
        print(t.astype(float).round(2).to_string())
        med = t.astype(float).median()
        print("  median AUC {:.2f} {}, season {:.2f}, placebo {:.2f} | MW rho {:.2f} {}, placebo {:.2f}".format(
            med.auc, group_ci(u, m_auc, n=500), med.auc_season, med.auc_placebo, med.rho, group_ci(u, m_rho, n=500), med.rho_placebo))
        x = d[(d.reason != "") & (d.reason != "not imaged") & d.state.isin(["on", "off"])]
        print("  dropped for cloud:", x.state.value_counts().to_dict(), " not imaged:", int((d.reason == "not imaged").sum()))


def main() -> None:
    plants = pd.read_csv("config/plants.csv").set_index("plant_id")
    idx = pd.read_csv("data/ecostress/index.csv", dtype={"orbit": str, "scene": str, "error": str}, keep_default_na=False)
    idx = idx[idx.error == ""]
    good = idx[idx.location.isin(["Best", "Good"]) & (idx.obstructed.astype(str) == "False")]
    print("scenes", len(idx), "kept for main result", len(good), idx.location.value_counts().to_dict())
    with ProcessPoolExecutor(6) as ex:
        for title, sel, out in (("MAIN: location Best or Good", good, "ecostress_obs"), ("SECONDARY: every scene", idx, "ecostress_obs_all")):
            obs = pd.concat(ex.map(measure, [(p, g, plants.loc[p]) for p, g in sel.groupby("pid")]), ignore_index=True)
            obs.to_csv(f"data/{out}.csv", index=False)
            report(obs, plants.name if not callable(plants.name) else plants["name"], title)


if __name__ == "__main__":
    main()
