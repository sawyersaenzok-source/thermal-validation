"""Exploratory, metadata only: which of the 140 big-water candidates belong to which listed company.

Owner shares come from the GEM tracker mirror. Writes data/china/owners.csv.
Run: python scripts/china_owners.py
"""
import re

import pandas as pd

LISTED = {"Huaneng Power International": "Huaneng Power Intl (600011, 0902.HK)",
          "Datang International": "Datang Intl (601991, 0991.HK)",
          "Huadian Power International": "Huadian Power Intl (600027, 1071.HK)",
          "Shanghai Electric Power Co": "Shanghai Electric Power (600021)",
          "Gd Power Development": "GD Power (600795)",
          "Guangdong Electric Power Development": "Guangdong Electric Power (000539)",
          "China Resources Power": "China Resources Power (0836.HK)",
          "Zhejiang Zheneng Electric": "Zheneng Electric (600023)",
          "China Shenhua": "China Shenhua (601088, 1088.HK)"}


def shares(parent: str) -> dict[str, float]:
    """'A [60.0%]; B [40.0%]' -> {'A': 60, 'B': 40}; a lone name means 100%."""
    out = {}
    for part in str(parent).split(";"):
        m = re.match(r"\s*(.*?)\s*(?:\[([\d.]+)%\])?\s*$", part)
        out[m[1]] = float(m[2]) if m[2] else 100.0
    return out


def main() -> None:
    g = pd.read_csv("data/china/plants_1gw.csv")
    cand = set(g[g.w2 >= 0.5].url)
    d = pd.read_csv("data/raw/gem/gcpt_china_kapsarc.csv")
    d = d[d.status == "Operating"]
    rows = [(r.plant, r.url, r.subnational_unit, r.capacity_mw, LISTED[k], s, s == max(sh.values()))
            for r in d.itertuples() for sh in [shares(r.parent)] for name, s in sh.items() for k in LISTED if name.startswith(k)]
    o = pd.DataFrame(rows, columns=["plant", "url", "prov", "mw", "company", "share", "largest"])
    o["cand"] = o.url.isin(cand)
    # 'controlled' here = largest listed-parent share in the tracker, an approximation of consolidation
    c = o[o.largest]
    t = pd.DataFrame({"coal_GW": c.groupby("company").mw.sum() / 1000, "cand_plants": c[c.cand].groupby("company").url.nunique(),
                      "cand_GW": c[c.cand].groupby("company").mw.sum() / 1000,
                      "any_stake_plants": o[o.cand].groupby("company").url.nunique()})
    t["cand_share"] = t.cand_GW / t.coal_GW
    print(t.sort_values("cand_GW", ascending=False).round(2).to_string())
    k = o[o.cand].groupby(["company", "plant", "prov"]).agg(mw=("mw", "sum"), share=("share", "max"), largest=("largest", "max")).reset_index()
    k = k.merge(g[["plant", "clear20"]], on="plant")
    k.to_csv("data/china/owners.csv", index=False)
    for n, x in k[k.largest].groupby("company"):
        print(n, "median clear Landsat/mo", round(x.clear20.median(), 1), "|", ", ".join(x.plant.str.replace(" Power Station", "") + " " + x.mw.astype(int).astype(str)))


if __name__ == "__main__":
    main()
