"""Data center Gate 0, step 1: US campus list with outlines and milestones, from Epoch AI (CC BY 4.0).

Source files (saved once, hashes in data/datacenters/epoch_sha256.txt):
  data/datacenters/epoch/explorer.html       https://epoch.ai/data/data-centers/satellite-explorer/
  data/datacenters/epoch/data_center_timelines.csv
Writes data/datacenters/sites.csv (one row per campus) and data/datacenters/outlines.geojson.
Rule fixed before any scene was counted: US, Epoch planned facility power >= 100 MW summed over the campus,
with an outline. Epoch entries whose outlines come within 1.5 km of each other are one campus.
Run: python -m thermal_validation.dc_sites
"""
import html
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

D = Path("data/datacenters")
MERGE_M = 1500
MIN_MW = 100
TODAY = "2026-12-21"
ESTIMATED = re.compile(r"estimat|assum|based on|default|rule of thumb|expect|we believe|likely|presumably|best guess", re.I)
SEEN = re.compile(r"drone|vapou?r|plume|spinning|fans? (are )?(on|turning)", re.I)
LINK = re.compile(r"\]\((https?://[^)\s]+)\)")
PRIOR = re.compile(r"retrofit|warehouse|former |existing|repurpos|bitcoin|mining|crypto|electrolux|older", re.I)
TOWER = re.compile(r"cooling towers?|water vapou?r", re.I)
DRY = re.compile(r"chillers?|air-cooled|dry cooler|adiabatic|direct air", re.I)
GAS = re.compile(r"turbine|gas power|gas-fired|gas plant|power generation facility|reciprocating", re.I)


# Gas generation at or next to the campus, checked by hand (Epoch notes and outlines, then news). Grid-supplied
# gas plants far away don't count. Key: one Epoch entry of the campus. Value: (class, note, source).
GAS_MANUAL = {
    "Colossus 1": ("on-site", "mobile turbines from mid-2024, about half removed mid-2025",
                   "https://www.theregister.com/2025/05/08/xai_turbines_colossus/"),
    "Colossus 2": ("nearby", "turbines at the Stanton Rd plant, Southaven MS, separate parcel; Epoch outlines it",
                   "https://datacenterdynamics.com/en/news/xai-deploys-19-natural-gas-turbines-at-colossus-2-data-center-in-southaven-mississippi-report/"),
    "OpenAI Stargate Abilene": ("on-site", "gas turbines beside Building 2 from 2025; ~360 MW plant",
                                "https://epoch.ai/data/ai-data-centers/directory/openai-stargate-abilene"),
    "Meta Prometheus": ("on-site", "Socrates South in service late July 2026, North partly by Dec 2026; EdgeConneX gas plant",
                        "https://www.datacenterdynamics.com/en/news/ohio-regulators-approve-construction-of-200mw-gas-power-plant-to-serve-meta-data-center-in-new-albany-ohio/"),
    "Meta Bowling Green": ("on-site, planned", "Apollo 350 MW behind-the-meter plant, part online mid-2027",
                           "https://bgindependentmedia.org/power-plant-for-meta-data-center-in-wood-county-fast-tracked-approved-with-no-public-hearings/"),
    "Goodnight": ("on-site, planned", "foundations of a gas generation facility seen Sept 2026",
                  "https://epoch.ai/data/ai-data-centers/directory/goodnight"),
    "OpenAI Stargate Shackelford": ("on-site, planned", "VoltaGrid 2.58 GW gas engines, permitted",
                                    "https://baxtel.com/news/texas-approves-2-58gw-gas-plant-to-power-vantage-s-frontier-ai-campus"),
    "OpenAI Stargate New Mexico": ("on-site, planned", "gas microgrid; turbines replaced by Bloom fuel cells in 2026; permit pending",
                                   "https://sourcenm.com/2025/12/02/project-jupiters-plan-relies-on-natural-gas-its-impact-on-air-quality-remains-unclear/"),
    "Meta Hyperion": ("adjacent, planned", "Entergy gas plants next to campus, 2028-2029",
                      "https://epoch.ai/data/ai-data-centers/directory/meta-hyperion"),
    "Meta Eagle Mountain": ("adjacent, planned", "Williams gas plant under construction next to campus (Epoch source list)",
                            "https://epoch.ai/data/ai-data-centers/directory/meta-eagle-mountain"),
    "Anthropic Abernathy": ("adjacent, existing", "next to NRG Elk Station gas plant: an old heat source",
                            "https://epoch.ai/data/ai-data-centers/directory/anthropic-abernathy"),
}


def _dev(v):
    """Undo Astro's [tag, value] prop encoding: tag 1 is an array, tag 0 a plain value or object."""
    if not (isinstance(v, list) and len(v) >= 2 and isinstance(v[0], int)):
        return v
    t, x = v[0], v[1]
    if t == 1:
        return [_dev(i) for i in x]
    if t == 0 and isinstance(x, dict):
        return {k: _dev(w) for k, w in x.items()}
    return x


def _records(o):
    if isinstance(o, dict):
        if "shapes" in o:
            yield o
            return
        for v in o.values():
            yield from _records(v)
    elif isinstance(o, list):
        for v in o:
            yield from _records(v)


def load_explorer(path=D / "epoch/explorer.html") -> list[dict]:
    raw = path.read_text(encoding="utf8")
    props = max((html.unescape(m) for m in re.findall(r'props="([^"]*)"', raw)), key=len)
    return list(_records({k: _dev(v) for k, v in json.loads(props).items()}))


def text(x) -> str:
    return " ".join(map(str, x)) if isinstance(x, list) else str(x or "")


def ring_xy(features, lat0: float) -> np.ndarray:
    """All outline vertices in metres (local equirectangular), for distances between campuses."""
    def flat(c):
        return [c] if isinstance(c[0], (int, float)) else [p for x in c for p in flat(x)]
    a = np.array([p[:2] for f in features for p in flat(f["geometry"]["coordinates"])], float)
    return np.c_[a[:, 0] * 111320 * np.cos(np.radians(lat0)), a[:, 1] * 110540]


def milestones(tl: list[dict]) -> dict:
    tl = sorted(tl, key=lambda r: r["date"])
    op = [r for r in tl if (r.get("power") or 0) > 0]
    out = {"construction_start": tl[0]["date"] if tl else None, "start_note": text(tl[0]["notes"])[:120] if tl else ""}
    if op:
        r = op[0]
        note = text(r["notes"])
        out.update(first_power=r["date"], first_mw=r["power"],
                   date_kind="seen" if SEEN.search(note) else "estimated" if ESTIMATED.search(note) or not LINK.search(note)
                   else "reported",
                   first_power_note=note[:200], first_power_link=(LINK.search(note) or [None, ""])[1])
    out["status_" + TODAY] = "operational" if op and op[0]["date"] <= TODAY else "construction"
    out["events"] = ";".join(f"{a['date']}:{a['power']:.0f}" for a, b in zip(op, [None] + op) if b is None or a["power"] != b["power"])
    return out


def _unique(s) -> str:
    return "/".join(dict.fromkeys(map(str, s)))


def _join_nonempty(s) -> str:
    return ", ".join(x for x in s if x)


def build() -> tuple[pd.DataFrame, dict]:
    tlcsv = pd.read_csv(D / "epoch/data_center_timelines.csv")
    us = [o for o in load_explorer() if o["facts"]["country"] == "United States"]
    rows = []
    for o in us:
        f, tl = o["facts"], o["timeline"]
        notes = " ".join(text(r["notes"]) for r in tl) + " " + text(f.get("additionalInformation"))
        types = [x["properties"].get("type", "") for x in o["shapes"]["features"]]
        rows.append(dict(
            epoch_name=o["id"], state=f["state"], lon=o["lngLat"][0], lat=o["lngLat"][1],
            owner=(f.get("owner") or {}).get("value"), planned_mw=tlcsv.loc[tlcsv["Data center"] == o["id"], "Power (MW)"].max(),
            n_buildings=types.count("Building"), n_cooling=types.count("Cooling"),
            onsite_generator_outline=types.count("Power generator"), gas_in_notes=bool(GAS.search(notes)),
            cooling_in_notes="+".join(k for k, rx in (("tower", TOWER), ("dry/chiller", DRY)) if rx.search(notes)) or "not stated",
            prior_use_in_notes=", ".join(sorted({m.lower() for m in PRIOR.findall(notes)})),
            source="https://epoch.ai/data/ai-data-centers/directory/" + re.sub(r"[^a-z0-9]+", "-", o["id"].lower()).strip("-"),
            **milestones(tl)))
    d = pd.DataFrame(rows)
    # single-linkage merge of entries whose outlines come within MERGE_M
    xy = {o["id"]: ring_xy(o["shapes"]["features"], 38.0) for o in us}
    names = list(d.epoch_name)
    parent = {n: n for n in names}

    def root(n):
        while parent[n] != n:
            n = parent[n]
        return n
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if np.abs(xy[a].mean(0) - xy[b].mean(0)).max() > 30000:
                continue
            dist = np.sqrt(((xy[a][:, None, :] - xy[b][None, :, :]) ** 2).sum(-1)).min()
            if dist < MERGE_M:
                parent[root(b)] = root(a)
    d["campus"] = [root(n) for n in names]
    g = d.sort_values("first_power", na_position="last").groupby("campus", sort=False)
    c = g.agg(entries=("epoch_name", " + ".join), state=("state", "first"), lon=("lon", "mean"), lat=("lat", "mean"),
              owner=("owner", _unique), planned_mw=("planned_mw", "sum"),
              construction_start=("construction_start", "min"), first_power=("first_power", "min"),
              first_mw=("first_mw", "first"), date_kind=("date_kind", "first"), first_power_link=("first_power_link", "first"),
              first_power_note=("first_power_note", "first"), events=("events", " | ".join),
              n_buildings=("n_buildings", "sum"), n_cooling=("n_cooling", "sum"),
              onsite_generator_outline=("onsite_generator_outline", "sum"), gas_in_notes=("gas_in_notes", "any"),
              cooling_in_notes=("cooling_in_notes", _unique),
              prior_use_in_notes=("prior_use_in_notes", _join_nonempty),
              source=("source", " ".join)).reset_index()
    for col, i in (("gas", 0), ("gas_note", 1), ("gas_source", 2)):
        c[col] = [next((GAS_MANUAL[e][i] for e in s.split(" + ") if e in GAS_MANUAL), "none found" if i == 0 else "")
                  for s in c.entries]
    c["status"] = np.where(c.first_power.fillna("9999") <= TODAY, "operational", "construction")
    c = c[c.planned_mw >= MIN_MW].sort_values("first_power", na_position="last").reset_index(drop=True)
    c.insert(0, "site_id", [f"DC{i + 1:02d}" for i in range(len(c))])
    keep = dict(zip(c.campus, c.site_id))
    feats = [dict(type="Feature", geometry=x["geometry"],
                  properties=dict(site_id=keep[root(o["id"])], epoch_name=o["id"], **x["properties"]))
             for o in us if root(o["id"]) in keep for x in o["shapes"]["features"]]
    return c, dict(type="FeatureCollection", features=feats)


def main() -> None:
    c, gj = build()
    c.to_csv(D / "sites.csv", index=False)
    (D / "outlines.geojson").write_text(json.dumps(gj))
    pd.set_option("display.width", 250)
    print(c[["site_id", "entries", "state", "planned_mw", "construction_start", "first_power", "date_kind", "status",
             "gas", "prior_use_in_notes"]].to_string(index=False))
    print(len(c), "campuses,", len(gj["features"]), "outline features")


if __name__ == "__main__":
    main()
