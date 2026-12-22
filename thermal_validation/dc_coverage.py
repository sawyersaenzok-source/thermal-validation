"""Data center Gate 0, step 2: clear Landsat and ECOSTRESS passes per campus. Catalogs only, no images.

Landsat 8/9 C2 L2 Tier 1 (Planetary Computer): one pass per path and day (adjacent rows image a site twice);
clear = scene cloud under 20%. That is a scene-wide figure, so it is only a rough guide to the site itself.
ECOSTRESS L2T LSTE v002 (NASA CMR): one pass per orbit, newest build; night = sun below the horizon.
No cloud figure exists in the catalog, so these are imaged passes, before cloud. Location flag from NASA's QA file.
Writes data/datacenters/passes_landsat.csv, passes_ecostress.csv, coverage.csv.
Run: python -m thermal_validation.dc_coverage
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import pystac_client
import requests

from thermal_validation import ecostress as eco
from thermal_validation.ecostress_score import sun_elevation
from thermal_validation.imagery import STAC

D = Path("data/datacenters")
END = "2026-12-21"
CLEAR = 20
WINDOW = pd.Timedelta(days=365)


def landsat(site) -> pd.DataFrame:
    cl = pystac_client.Client.open(STAC)
    it = cl.search(collections=["landsat-c2-l2"], intersects={"type": "Point", "coordinates": [site.lon, site.lat]},
                   datetime=f"2013-01-01/{END}", query={"platform": {"in": ["landsat-8", "landsat-9"]}}).items()
    s = pd.DataFrame([dict(site_id=site.site_id, scene=i.id, t=pd.Timestamp(i.datetime).tz_convert(None),
                           cloud=i.properties["eo:cloud_cover"], path=i.properties["landsat:wrs_path"],
                           tier=i.properties["landsat:collection_category"]) for i in it])
    s = s[s.tier == "T1"].assign(day=lambda x: x.t.dt.date).sort_values("cloud")
    return s.drop_duplicates(["path", "day"]).sort_values("t").drop(columns="day")


def ecostress(site, flags: dict) -> pd.DataFrame:
    eco.PERIOD = f"2018-07-01T00:00:00Z,{END}T23:59:59Z"
    d = eco.latest(eco.granules(site.lon, site.lat))  # newest build per orbit, scene and tile
    d = d.drop_duplicates("orbit").copy()             # one pass per orbit
    d["t"] = pd.to_datetime(d.t, format="%Y%m%dT%H%M%S")
    d["night"] = [sun_elevation(x, site.lon, site.lat) < 0 for x in d.t]
    d["location"] = [flags.get((o, s), "none") for o, s in zip(d.orbit, d.scene)]
    return d.assign(site_id=site.site_id)[["site_id", "granule", "orbit", "tile", "t", "night", "location"]]


def window_counts(t: pd.Series, when, prefix: str) -> dict:
    if pd.isna(when):
        return {}
    w = pd.Timestamp(when)
    return {f"{prefix}_before": int(((t >= w - WINDOW) & (t < w)).sum()),
            f"{prefix}_after": int(((t >= w) & (t < w + WINDOW)).sum())}


def main() -> None:
    sites = pd.read_csv(D / "sites.csv")
    eco.DROP_TILES = set()  # the Seminole tile rule is for the power plant study only
    qa = D / "eco_location_qa.txt"
    if not qa.exists():
        qa.write_text(requests.get(f"{eco.DOCS}/qa_20250423-present.txt", timeout=600).text, encoding="utf8")
    flags = eco.location_flags(qa.read_text(encoding="utf8").splitlines())
    cache = D / "catalog"
    cache.mkdir(exist_ok=True)

    def one(site):
        out = []
        for kind, fn in (("landsat", landsat), ("eco", lambda x: ecostress(x, flags))):
            f = cache / f"{site.site_id}_{kind}.csv"
            if not f.exists():
                fn(site).to_csv(f, index=False)
            out.append(pd.read_csv(f, parse_dates=["t"]))
        print(site.site_id, "landsat", len(out[0]), "ecostress", len(out[1]), flush=True)
        return out

    with ThreadPoolExecutor(8) as ex:
        got = list(ex.map(one, sites.itertuples()))
    L, E = pd.concat(g[0] for g in got), pd.concat(g[1] for g in got)
    L.to_csv(D / "passes_landsat.csv", index=False)
    E.to_csv(D / "passes_ecostress.csv", index=False)
    L["clear"] = L.cloud < CLEAR
    E["good"] = E.location.isin(["Best", "Good"])
    rows = []
    for s in sites.itertuples():
        lc = L[(L.site_id == s.site_id) & L.clear].t
        en = E[(E.site_id == s.site_id) & E.night]
        r = dict(site_id=s.site_id, name=s.entries, first_power=s.first_power, construction_start=s.construction_start,
                 landsat_clear_per_year=round(len(lc[lc.dt.year.between(2014, 2025)]) / 12, 1),
                 eco_nights_per_year=round(len(en[en.t.dt.year.between(2019, 2025)]) / 7, 1),
                 eco_good_share=round(E[E.site_id == s.site_id].good.mean(), 2))
        r |= window_counts(lc, s.first_power, "ls_golive")
        r |= window_counts(en.t, s.first_power, "econ_golive")
        r |= window_counts(en[en.good].t, s.first_power, "econgood_golive")
        r |= window_counts(lc, s.construction_start, "ls_build")
        for y in range(2013, 2027):
            r[f"ls{y}"] = int((lc.dt.year == y).sum())
        for y in range(2018, 2027):
            r[f"en{y}"] = int((en.t.dt.year == y).sum())
            r[f"ed{y}"] = int((E[(E.site_id == s.site_id) & ~E.night].t.dt.year == y).sum())
        rows.append(r)
    c = pd.DataFrame(rows)
    c.to_csv(D / "coverage.csv", index=False)
    pd.set_option("display.width", 250)
    print(c[["site_id", "name", "first_power", "landsat_clear_per_year", "eco_nights_per_year", "eco_good_share",
             "ls_golive_before", "ls_golive_after", "econ_golive_before", "econ_golive_after"]].to_string(index=False))
    print("Landsat passes", len(L), "clear", int(L.clear.sum()), "| ECOSTRESS passes", len(E), "night", int(E.night.sum()))


if __name__ == "__main__":
    main()
