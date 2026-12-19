"""Download CAMPD hourly unit-level gross load for chosen plants.

Run: python -m thermal_validation.campd 2023 2024 -- 6095 55687 55372
"""
import calendar
import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

URL = "https://api.epa.gov/easey/streaming-services/emissions/apportioned/hourly"
OUT = Path("data/load")
LAST_MONTH = {2026: 9}  # EPA has published 2026 through September
KEEP = ["facilityId", "facilityName", "stateCode", "unitId", "date", "hour", "opTime", "grossLoad"]


def fetch_month(plant_id: int, year: int, month: int, key: str) -> pd.DataFrame:
    last = calendar.monthrange(year, month)[1]
    params = {"beginDate": f"{year}-{month:02d}-01", "endDate": f"{year}-{month:02d}-{last}",
              "facilityId": plant_id}
    for attempt in range(4):
        # Key goes in a header so it can't appear in a URL in an error message.
        r = requests.get(URL, params=params, headers={"x-api-key": key}, timeout=300)
        if r.ok:
            return pd.DataFrame(r.json()).reindex(columns=KEEP)
        if r.status_code in (401, 403):
            raise SystemExit(f"EPA rejected the API key (HTTP {r.status_code})")
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"CAMPD HTTP {r.status_code} for plant {plant_id} {year}-{month:02d}")


def main() -> None:
    load_dotenv()
    key = os.environ.get("EPA_API_KEY", "").strip()
    if not key:
        raise SystemExit("EPA_API_KEY is empty in .env")
    split = sys.argv.index("--")
    years, plants = [int(a) for a in sys.argv[1:split]], [int(a) for a in sys.argv[split + 1:]]
    OUT.mkdir(parents=True, exist_ok=True)
    for p in plants:
        for y in years:
            path = OUT / f"{p}_{y}.csv"
            if path.exists():
                continue
            last = LAST_MONTH.get(y, 12)
            d = pd.concat([fetch_month(p, y, m, key) for m in range(1, last + 1)], ignore_index=True)
            d.to_csv(path, index=False)
            units = d.unitId.nunique()
            hours = 24 * sum(calendar.monthrange(y, m)[1] for m in range(1, last + 1))
            print(p, y, "units", units, "rows", len(d), "of expected", units * hours,
                  "duplicates", int(d.duplicated(["unitId", "date", "hour"]).sum()))


if __name__ == "__main__":
    main()
