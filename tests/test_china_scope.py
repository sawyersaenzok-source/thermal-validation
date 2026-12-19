import numpy as np

from thermal_validation.china_scope import erode, largest_patch


def test_erode_removes_shoreline():
    m = np.ones((9, 9), bool)
    assert erode(m, 3).sum() == 9


def test_largest_patch():
    m = np.zeros((6, 6), bool)
    m[0, 0] = True
    m[3:5, 3:6] = True
    assert largest_patch(m).sum() == 6
