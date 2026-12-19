import numpy as np
import pandas as pd

from thermal_validation.final import design, fit_predict, verdicts


def frame(n, seed, shift=0.0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({"when": pd.date_range("2023-01-01", periods=n, freq="9D"), "path": 27,
                         "bg_k": 300 + shift + rng.normal(0, 5, n)})


def test_season_model_uses_development_scaling_only():
    dev, test = frame(60, 0), frame(40, 1, shift=20)
    y = 2 + 0.3 * dev.bg_k
    assert np.allclose(fit_predict(y, dev, test), 2 + 0.3 * test.bg_k)
    assert design(test, dev)[:, 3].mean() > 2  # not re-centered on the test period


def test_verdict_rules():
    ok = dict(season=0.7, placebo=0.6, rho=0.5, rho_lo=0.1, right=8, n=10, pl_right=5, pl_n=10)
    assert verdicts(0.8, **ok) == {"on/off": True, "MW": True, "switches": True}
    assert not verdicts(0.79, **ok)["on/off"]
    assert not verdicts(0.8, **{**ok, "season": 0.85})["on/off"]
    assert not verdicts(0.8, **{**ok, "rho_lo": -0.01})["MW"]
    assert not verdicts(0.8, **{**ok, "right": 7})["switches"]
