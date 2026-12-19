"""Rank plants by how much they cycle, from CAMPD bulk *daily* files.

Needs data/raw/campd/emissions-daily-2025-<st>.csv and facility-2025.csv,
downloaded (no key) from https://api.epa.gov/easey/bulk-files/.
Run: python -m thermal_validation.select_plants
"""
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path("data/raw/campd")


def plant_stats(daily: pd.DataFrame) -> pd.DataFrame:
    """Plant-level cycling stats from unit-level daily rows.

    Blank gross load counts as zero: CAMPD leaves it blank when a unit is off.
    """
    d = daily.assign(mwh=daily["Gross Load (MWh)"].fillna(0))
    p = d.groupby(["State", "Facility ID", "Facility Name", "Date"])["mwh"].sum().reset_index()
    p = p.sort_values("Date")
    g = p.groupby(["State", "Facility ID", "Facility Name"])["mwh"]
    out = g.agg(
        days="size",
        mean_mw=lambda x: x.mean() / 24,
        p95_mw=lambda x: x.quantile(0.95) / 24,
        off_share=lambda x: (x == 0).mean(),
        cv=lambda x: x.std() / x.mean() if x.mean() else np.nan,
        switches=lambda x: int((x > 0).astype(int).diff().abs().sum()),
    )
    return out.reset_index()


def neighbors(fac: pd.DataFrame, plant_id: int, km: float = 5) -> list[tuple[int, str, float]]:
    """Other CAMPD plants within `km` of a plant: possible thermal confounders."""
    f = fac.drop_duplicates("Facility ID").set_index("Facility ID")
    me = f.loc[plant_id]
    dy = (f.Latitude - me.Latitude) * 111.2
    dx = (f.Longitude - me.Longitude) * 111.2 * np.cos(np.radians(me.Latitude))
    dist = np.hypot(dx, dy).drop(plant_id)
    near = dist[dist <= km].sort_values()
    return [(int(i), f.loc[i, "Facility Name"], round(float(k), 1)) for i, k in near.items()]


def main() -> None:
    daily = pd.concat(
        [pd.read_csv(f, low_memory=False) for f in sorted(RAW.glob("emissions-daily-2025-*.csv"))]
    )
    s = plant_stats(daily)
    s = s[(s.p95_mw >= 250) & s.off_share.between(0.1, 0.9)].sort_values("p95_mw", ascending=False)
    print(s.round(2).to_string(index=False))
    fac = pd.read_csv(RAW / "facility-2025.csv")
    print("\nNeighbors within 5 km of the proposed plants:")
    for pid in pd.read_csv("config/plants.csv").plant_id:
        print(pid, neighbors(fac, pid))


if __name__ == "__main__":
    main()
