import numpy as np
import pandas as pd

from thermal_validation.pilot import auc, drop_reason, residual, shuffle_p, spearman, state


def test_auc():
    assert auc([1, 2, 3, 4], [0, 0, 1, 1]) == 1
    assert auc([1, 1], [0, 1]) == 0.5
    assert np.isnan(auc([1, 2], [1, 1]))


def test_state_needs_four_consistent_hours():
    assert state([1, 2, 3, 4]) == "on"
    assert state([0, 0, 0, 0]) == "off"
    assert state([0, 0, 1, 1]) == "mixed"
    assert state([0, 0, 0, np.nan]) == "missing"


def test_spearman_is_rank_based():
    assert round(spearman([1, 2, 3], [1, 10, 1000]), 6) == 1


def test_residual_removes_design():
    X = np.column_stack([np.ones(5), np.arange(5)])
    assert np.allclose(residual(3 + 2 * np.arange(5), X), 0)


def test_shuffle_p_detects_signal_within_quarter():
    when = pd.Series(pd.date_range("2023-01-01", periods=80, freq="9D"))
    on = np.arange(80) % 2
    d = pd.DataFrame({"when": when, "on": on, "x": on * 1.0})
    assert shuffle_p(d, lambda z: auc(z.x, z.on == 1), "on", n=200) < 0.01


def test_cloudy_target_is_dropped():
    assert drop_reason(1.0, 0.5, 1.0) == "target cloud"
    assert drop_reason(0.5, 1.0, 1.0) == "background cloud"
    assert drop_reason(0.9, 0.9, 1.0) == ""
