"""Bridges and river centerlines near each candidate, from OpenStreetMap. River ways are drawn downstream.

Run: python -m thermal_validation.osm_lines   (writes data/china/osm_lines.json; resumes if interrupted)
"""
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

OUT = Path("data/china/osm_lines.json")
URL = "https://overpass-api.de/api/interpreter"
EXTRA = ["Wuhu", "Changde", "Changsha", "Wujing Cogen", "Waigaoqiao"]  # Gate A river windows, for checking the river rule


def main() -> None:
    g = pd.read_csv("data/china/plants_1gw.csv")
    g = g[(g.prov.isin(["Jiangsu", "Zhejiang"]) & (g.w2 >= 0.5)) | g.plant.isin([x + " Power Station" for x in EXTRA])]
    got = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    for r in g.itertuples():
        if r.plant in got:
            continue
        a, o = 7 / 111, 7 / (111 * np.cos(np.radians(r.lat)))
        bb = f"({r.lat - a:.4f},{r.lon - o:.4f},{r.lat + a:.4f},{r.lon + o:.4f})"
        q = f'[out:json][timeout:90];(way["bridge"]["highway"]{bb};way["bridge"]["railway"]{bb};way["man_made"="bridge"]{bb};way["waterway"="river"]{bb};);out tags geom;'
        for wait in (0, 10, 30, 60, 90):
            time.sleep(wait)
            try:
                z = requests.post(URL, data={"data": q}, timeout=150, headers={"User-Agent": "thermal-research-script"})
                els = z.json()["elements"]
                break
            except (requests.RequestException, ValueError):
                els = None
        if els is None:
            print("FAILED", r.plant, flush=True)
            continue
        got[r.plant] = [{"river": e["tags"].get("waterway") == "river", "name": e["tags"].get("name", ""),
                         "xy": [(p["lon"], p["lat"]) for p in e["geometry"]]} for e in els if e.get("geometry")]
        OUT.write_text(json.dumps(got, ensure_ascii=False), encoding="utf-8")
        print(r.plant, "bridges", sum(not e["river"] for e in got[r.plant]), "rivers", sorted({e["name"] for e in got[r.plant] if e["river"]}), flush=True)
        time.sleep(2)


if __name__ == "__main__":
    main()
