import numpy as np
import pandas as pd

from thermal_validation import china_blind as cb


def test_target_is_the_core_or_whole_patch_when_small():
    m = np.full((60, 60), 0.0)
    m[10:40, 10:40] = 1.2
    m[10:25, 10:25] = 4.0
    hot = m >= 1
    assert cb.target_of(m, hot).sum() == 225  # 0.2 km2 core
    m[10:25, 10:25] = 1.2
    m[10:14, 10:40] = 4.0  # 0.1 km2 core is still enough
    assert cb.target_of(m, hot).sum() == 120
    m[10:14, 10:40] = 1.2
    m[10:16, 10:18] = 4.0  # 0.043 km2 core is too small
    assert cb.target_of(m, m >= 1).sum() == 900


def test_background_and_placebo_stay_away_from_target():
    m = np.zeros((300, 300))
    t = np.zeros_like(m, bool)
    t[140:150, 5:15] = True
    bg = cb.background_of(m, t)
    assert not bg[145, 20] and bg[145, 150]
    water = np.ones_like(t)
    water[:, :3] = False
    pl = cb.placebo_of(bg, water, t)
    assert pl.sum() == t.sum() and bg[pl].all()


def obs(excess, months, placebo=0.1):
    return pd.DataFrame({"reason": "", "excess": excess, "placebo": placebo,
                         "when": pd.to_datetime([f"2020-{m:02d}-01" for m in months], utc=True)})


def test_night_verdict():
    assert cb.night_verdict(obs([2, 2, 2, 2, 0, 0], [1, 2, 6, 7, 8, 9]))["pass"]
    assert not cb.night_verdict(obs([2, 2, 2, 0, 0, 0], [1, 2, 6, 7, 8, 9]))["pass"]  # half only
    assert not cb.night_verdict(obs([2] * 5, [1, 2, 6, 7, 8]))["pass"]  # too few nights
    assert not cb.night_verdict(obs([2] * 6, [1, 2, 3, 10, 11, 12]))["pass"]  # winter only
    assert not cb.night_verdict(obs([2] * 6, [1, 2, 6, 7, 8, 9], placebo=3))["pass"]
