import pandas as pd

from thermal_validation.gate0 import estimates, standardise


def test_standardise_uses_reference_years_per_sensor():
    p = pd.DataFrame({"pid": 1, "sensor": ["a", "a", "a", "b", "b"], "dT": [1.0, 3.0, 99.0, 10.0, 12.0], "placebo": 0.0,
                      "when": pd.to_datetime(["2023-01-01", "2024-01-01", "2025-01-01", "2023-01-01", "2024-01-01"], utc=True)})
    z = standardise(p, ("dT",)).dT
    assert abs(z[0] + z[1]) < 1e-9 and abs(z[3] - z[0]) < 1e-9 and z[2] > 50


def test_estimates_enforce_minimum_passes():
    p = pd.DataFrame({"pid": 1, "ym": ["2023Q1"] * 3 + ["2023Q2"], "dT": 1.0, "placebo": 0.0})
    g = pd.DataFrame({"pid": 1, "ym": ["2023Q1", "2023Q2"], "gen": [5.0, 6.0]})
    assert estimates(p, g, 3).ym.tolist() == ["2023Q1"]
