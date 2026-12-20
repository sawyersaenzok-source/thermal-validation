import numpy as np
import pandas as pd

from thermal_validation.china_gate_a import pick, verdict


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
