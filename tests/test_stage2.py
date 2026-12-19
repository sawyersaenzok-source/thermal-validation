import numpy as np
import pandas as pd

from thermal_validation.stage2 import safe_auc, switch_changes


def test_switch_changes_signs_and_gap():
    s = pd.DataFrame({"when": pd.to_datetime(["2023-01-01", "2023-01-09", "2023-01-17", "2023-06-01"]),
                      "on": [0.0, 1.0, 0.0, 1.0], "dT": [1.0, 4.0, 5.0, 9.0]})
    # start-up +3 is right, shutdown +1 is wrong, June is too long a gap
    assert switch_changes(s).tolist() == [3.0, -1.0]


def test_safe_auc_needs_five_of_each():
    assert np.isnan(safe_auc(range(9), [1] * 4 + [0] * 5))
    assert safe_auc(range(10), [0] * 5 + [1] * 5) == 1
