import pandas as pd

from thermal_validation.select_plants import neighbors, plant_stats


def test_plant_stats_sums_units_and_treats_blank_as_off():
    rows = []
    for date, a, b in [("2025-01-01", 2400, 2400), ("2025-01-02", None, None), ("2025-01-03", 2400, None)]:
        for unit, mwh in (("1", a), ("2", b)):
            rows.append({"State": "TX", "Facility ID": 1, "Facility Name": "X", "Unit ID": unit,
                         "Date": date, "Gross Load (MWh)": mwh})
    s = plant_stats(pd.DataFrame(rows)).iloc[0]
    assert s.days == 3
    assert s.mean_mw == 100  # (200 + 0 + 100) / 3
    assert s.switches == 2
    assert round(s.off_share, 3) == 0.333


def test_neighbors_distance():
    fac = pd.DataFrame({"Facility ID": [1, 2, 3], "Facility Name": ["a", "b", "c"],
                        "Latitude": [32.0, 32.01, 33.0], "Longitude": [-97.0, -97.0, -97.0]})
    assert neighbors(fac, 1) == [(2, "b", 1.1)]
