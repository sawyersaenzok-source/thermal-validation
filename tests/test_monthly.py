import numpy as np
import pandas as pd

from thermal_validation.monthly import needed, within_r


def test_within_r_ignores_plant_levels():
    d = pd.DataFrame({"pid": [1] * 10 + [2] * 10, "x": list(range(10)) * 2,
                      "gen": [1000 + v for v in range(10)] + [5 * v for v in range(10)]})
    assert round(within_r(d, "x"), 6) == 1


def test_needed_recovers_curve():
    ks = (1, 2, 3, 4)
    a, c, k = needed(ks, [0.9 * np.sqrt(k / (k + 2)) for k in ks])
    assert abs(a - 0.9) < 0.02 and abs(c - 2) < 0.2 and abs(k - 3.06) < 0.3
    assert needed(ks, [0.3] * 4)[2] == np.inf
