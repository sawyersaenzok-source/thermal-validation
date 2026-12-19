import numpy as np
import pandas as pd

from thermal_validation.shutdowns import T0, auc, label


def test_label_blocks():
    s = pd.Series(np.r_[np.zeros(720), np.ones(720), np.ones(360), np.zeros(360), np.zeros(10)],
                  pd.date_range(T0, periods=2170, freq="h"))
    assert label(s).tolist() == ["shut", "running", "", ""]


def test_auc_colder_when_shut():
    d = pd.DataFrame({"pid": 1, "label": ["shut", "running", "running"], "z": [-2.0, 0.0, 1.0]})
    assert auc(d) == 1
