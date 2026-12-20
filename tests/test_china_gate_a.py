import numpy as np
import pandas as pd
import rasterio

from thermal_validation.china_gate_a import fixed_water, pick, verdict


def test_pick_keeps_both_half_years():
    s = pd.DataFrame({"cloud": range(20), "summer": [False] * 14 + [True] * 6, "date": [f"2020-{i:02d}" for i in range(20)]})
    got = pick(s)
    assert len(got) == 12 and got.summer.sum() == 4 and got[got.summer].cloud.max() == 17


def test_verdict_needs_share_and_both_seasons():
    half = [True] * 4 + [False] * 4
    assert verdict(0.5, np.array([2.0] * 6 + [0.0, np.nan]), half)["pass"]
    assert not verdict(0.05, np.array([2.0] * 8), half)["pass"]
    assert not verdict(0.5, np.array([2.0] * 4 + [0.0] * 4), half)["pass"]
    assert not verdict(0.5, np.array([2.0] * 5 + [np.nan] * 3), half)["pass"]


def test_fixed_water_ignores_the_per_date_flag(tmp_path):
    files = []
    for i in range(4):
        a = np.zeros((8, 20, 20), "int32")
        a[5], a[7] = 100, 200  # land: near-infrared above green
        a[7, :, :12] = 50  # muddy water on every date, never flagged as water
        a[7, :, 12:] = 50 if i < 2 else 200  # a flat that is wet on half the dates
        files.append(str(tmp_path / f"{i}.tif"))
        with rasterio.open(files[-1], "w", driver="GTiff", width=20, height=20, count=8, dtype="int32") as d:
            d.write(a)
    w = fixed_water(files)
    assert w[10, 5] and not w[:, 9:].any()
