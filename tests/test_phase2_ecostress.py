import pandas as pd

from thermal_validation.ecostress import latest, location_flags, obstructed
from thermal_validation.ecostress_score import sun_elevation, why_dropped
from thermal_validation.quarterly import quarter, yoy


def test_latest_keeps_newest_build_per_scene():
    a = "ECOv002_L2T_LSTE_25470_010_14SPF_20230102T065924_0710_01"
    b = "ECOv002_L2T_LSTE_25470_010_14SPF_20230102T065924_0713_01"
    c = "ECOv002_L2T_LSTE_25470_011_14SPF_20230102T070016_0710_01"
    assert set(latest([b, a, c]).granule) == {b, c}


def test_location_flags_use_newest_build():
    lines = ['ECOv002_L1B_GEO_00048_001_20180709T204902_0713_01.h5 GeolocationAccuracyQA="Best"',
             'ECOv002_L1B_GEO_00048_001_20180709T204902_0712_04.h5 GeolocationAccuracyQA="Poor"']
    assert location_flags(lines) == {("00048", "001"): "Best"}


def test_obstructed():
    assert obstructed(['ORB=00486 SCN=001 t1=x FOV_OBST=YES GeolocationAccuracyQA="Best"']) == {("00486", "001")}


def test_sun_elevation():
    noon = pd.Timestamp("2024-06-21 18:30", tz="UTC")  # near local solar noon at 97 W
    assert abs(sun_elevation(noon, -97, 36) - 77.4) < 1
    assert sun_elevation(pd.Timestamp("2024-06-21 07:00", tz="UTC"), -97, 36) < -20


def test_quarter_and_yoy():
    assert list(quarter(pd.to_datetime(["2024-03-31", "2024-04-01"]))) == ["2024Q1", "2024Q2"]
    d = pd.DataFrame({"pid": 1, "ym": ["2023Q1", "2023Q2", "2024Q1"], "x": [1.0, 5.0, 4.0]})
    out = yoy(d, ["x"])
    assert out.ym.tolist() == ["2024Q1"] and out.x.tolist() == [3.0]


def test_cloud_is_not_reported_as_missing_image():
    assert why_dropped(0.5, 0.9, 0.5, 0.9) == "background cloud"
    assert why_dropped(1.0, 0.5, 1.0, 0.5) == "target cloud"
    assert why_dropped(1.0, 1.0, 1.0, 0.3) == "not imaged"
    assert why_dropped(1.0, 1.0, 1.0, 1.0) == ""
