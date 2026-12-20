import numpy as np
import pandas as pd
import pytest

from thermal_validation import zhejiang_index as zi

Q = lambda s: pd.Period(s, "Q")


def test_capacity_is_day_weighted():
    assert zi.capacity("yuhuan", Q("2024Q1")) == 4.2
    assert zi.capacity("liuheng", Q("2024Q2")) == 2.0
    assert 2.8 < zi.capacity("liuheng", Q("2024Q3")) < 2.95
    assert zi.capacity("liuheng", Q("2025Q1")) == 4.0
    assert zi.capacity("beilun", Q("2026Q1")) == pytest.approx(7.1)


def quarters(values):
    return pd.DataFrame(values, index=pd.period_range("2022Q1", "2024Q4", freq="Q"), columns=zi.SITES, dtype=float)


def test_yoy_ignores_changing_weights_and_missing_sites():
    sq = quarters(np.tile([3.0, -2, 1, 0, 5, -4], (12, 1)))
    q = pd.period_range("2023Q1", "2024Q4", freq="Q")
    assert np.allclose(zi.yoy(sq, q), 0)  # constant sites: no change, though capacity grows
    sq.loc[Q("2023Q1"), ["beilun", "ninghai", "yuhuan"]] = np.nan
    assert np.isnan(zi.yoy(sq, q)[Q("2023Q1")])  # only 3 sites left


def test_steam_version_drops_only_spanning_changes():
    sq = quarters(np.zeros((12, 6)))
    sq.loc[Q("2023Q1"):, "liuheng"] = 1.0
    q = pd.period_range("2023Q1", "2024Q4", freq="Q")
    main, s2 = zi.yoy(sq, q), zi.yoy(sq, q, drop_steam=True)
    assert main[Q("2023Q1")] > 0 and s2[Q("2023Q1")] == 0 and s2[Q("2024Q2")] == main[Q("2024Q2")]


@pytest.mark.parametrize("args,want", [
    ((0.6, 0.1, 0.1, 2.0, 1.0, 14), "PASS"), ((0.6, 0.1, 0.1, 1.0, 2.0, 14), "UNDECIDED"), ((0.6, -0.1, 0.1, 2.0, 1.0, 14), "UNDECIDED"),
    ((0.6, 0.1, 0.1, 2.0, 1.0, 11), "UNDECIDED"), ((0.4, 0.1, 0.1, 2.0, 1.0, 14), "UNDECIDED"), ((0.1, 0.0, 0.0, 2.0, 1.0, 14), "FAIL"),
    ((0.6, 0.1, 0.7, 2.0, 1.0, 14), "FAIL"), ((0.6, 0.1, np.nan, 2.0, 1.0, 14), "UNDECIDED")])
def test_verdict(args, want):
    assert zi.verdict(*args) == want


def test_locked_dates_stay_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(zi, "GATE2", tmp_path / "gate2.txt")
    with pytest.raises(PermissionError):
        zi.ember("2023Q1")
    (tmp_path / "gate2.txt").write_text("STOP: r 0.1")
    with pytest.raises(PermissionError):
        zi.ember("2023Q1")


def test_growth_is_per_hour_and_needs_three_months():
    dates = pd.date_range("2019-01-01", "2020-11-01", freq="MS")
    d = pd.DataFrame([{"Province": p, "Electricity source": f, "Date": str(t.date()), "q": t.to_period("Q"),
                       "Generation (TWh)": t.days_in_month * (1.1 if t.year == 2020 else 1.0)}
                      for t in dates for p in ("Zhejiang", "Other") for f in ("Fossil", "Coal")])
    g = zi.growth(d)
    assert np.allclose(g.fossil[Q("2020Q1")], np.log(1.1))  # leap day does not matter
    assert Q("2020Q4") not in g.index


def test_z_scores_use_only_the_baseline():
    when = pd.date_range("2019-01-15", "2024-12-15", freq="MS")
    d = pd.DataFrame({"site": "yuhuan", "sensor": "landsat", "when": when, "dT": np.where(when < "2023", np.arange(len(when)) % 2, 9.0), "placebo": 0.5})
    z = zi.z_scores(d, [])
    base = z[z.when < "2023"].z
    assert abs(base.mean()) < 1e-9 and base.std() == pytest.approx(1) and z[z.when >= "2023"].z.min() > 10


def test_errors_reward_a_useful_index():
    rng = np.random.default_rng(1)
    n, m = rng.normal(size=27), rng.normal(size=27)
    d = pd.DataFrame({"fossil_national": n, "main": m, "fossil": n + m})
    a, b = zi.errors(d[:12], d[12:])
    assert b < a
