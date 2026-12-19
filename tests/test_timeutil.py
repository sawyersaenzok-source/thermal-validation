from datetime import datetime, timezone

import pytest

from thermal_validation.timeutil import campd_hour


def test_summer_uses_standard_time_not_daylight_time():
    # 17:05 UTC in July is 12:05 CDT, but CAMPD calls it hour 11 (CST).
    t = datetime(2025, 7, 15, 17, 5, tzinfo=timezone.utc)
    assert campd_hour(t, "TX") == ("2025-07-15", 11)


def test_arizona_and_nevada():
    t = datetime(2025, 1, 15, 18, 15, tzinfo=timezone.utc)
    assert campd_hour(t, "AZ") == ("2025-01-15", 11)
    assert campd_hour(t, "NV") == ("2025-01-15", 10)


def test_date_rolls_back():
    t = datetime(2025, 1, 15, 3, 0, tzinfo=timezone.utc)
    assert campd_hour(t, "TX") == ("2025-01-14", 21)


def test_naive_time_rejected():
    with pytest.raises(ValueError):
        campd_hour(datetime(2025, 1, 1), "TX")
