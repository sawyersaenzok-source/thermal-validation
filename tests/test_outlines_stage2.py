import numpy as np
import pandas as pd
from rasterio.transform import from_origin

from thermal_validation.outlines import OUTLINES, mask
from thermal_validation.outlines_stage2 import STAGE2


def test_every_plant_has_one_outline_set():
    assert sorted([*OUTLINES, *STAGE2]) == sorted(pd.read_csv("config/plants.csv").plant_id)


def test_outlines_are_inside_window_and_do_not_overlap():
    for pid, cfg in STAGE2.items():
        m = [mask(list(cfg[k]), (400, 400), from_origin(-6000, 6000, 30, 30))
             for k in ("target", "background", "placebo")]
        assert all(x.sum() >= 12 for x in m), pid
        assert np.sum(m, axis=0).max() == 1, pid
        assert max(abs(v) for k in ("target", "background", "placebo") for pt in cfg[k] for v in pt) < 5800
