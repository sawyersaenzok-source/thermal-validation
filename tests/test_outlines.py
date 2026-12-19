import numpy as np
from rasterio.transform import from_origin

from thermal_validation.imagery import st_kelvin
from thermal_validation.outlines import OUTLINES, box, is_clear, mask, to_crs


def test_st_scaling_and_nodata():
    k = st_kelvin(np.array([0, 44000]))
    assert np.isnan(k[0])
    assert abs(k[1] - 299.393) < 0.001


def test_qa_bits():
    # 21824 = clear land, 22280 = high-confidence cloud, 1 = fill
    assert is_clear(np.array([21824, 22280, 1])).tolist() == [True, False, False]


def test_mask_counts_pixel_centers():
    m = mask(box(0, 0, 60, 90), (10, 10), from_origin(-30, 150, 30, 30))
    assert m.sum() == 6


def test_to_crs_keeps_size_across_utm_zones():
    p = to_crs(box(0, 0, 1000, 1000), -113.1133, 33.4759, 32612, "EPSG:32611")
    side = np.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1])
    assert abs(side - 1000) < 3


def test_outlines_fit_inside_image_window():
    for cfg in OUTLINES.values():
        for pair in cfg["pairs"].values():
            for poly in pair.values():
                assert max(abs(v) for pt in poly for v in pt) < 5500
