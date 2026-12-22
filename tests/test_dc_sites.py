import html
import json

import numpy as np

from thermal_validation import dc_sites as ds


def test_dev_undoes_astro_encoding():
    enc = [0, {"a": [0, 1], "b": [1, [[0, "x"], [0, {"c": [0, 2.5]}]]]}]
    assert ds._dev(enc) == {"a": 1, "b": ["x", {"c": 2.5}]}


def test_load_explorer_finds_records(tmp_path):
    rec = {"id": [0, "Site A"], "shapes": [0, {"type": [0, "FeatureCollection"], "features": [1, []]}],
           "facts": [0, {"country": [0, "United States"]}]}
    props = json.dumps({"dataCenters": [1, [[0, rec]]]})
    p = tmp_path / "e.html"
    p.write_text(f'<astro-island props="x"></astro-island><astro-island props="{html.escape(props)}"></astro-island>',
                 encoding="utf8")
    out = ds.load_explorer(p)
    assert len(out) == 1 and out[0]["id"] == "Site A"


def test_milestones_date_kinds():
    tl = [{"date": "2024-01-01", "power": 0, "notes": "Land clearing begins."},
          {"date": "2025-03-01", "power": 50, "notes": "Building 1 is operational, based on default roof-to-operational time."},
          {"date": "2025-09-01", "power": 120, "notes": "Building 2 live."}]
    m = ds.milestones(tl)
    assert m["construction_start"] == "2024-01-01" and m["first_power"] == "2025-03-01"
    assert m["date_kind"] == "estimated"
    assert m["events"] == "2025-03-01:50;2025-09-01:120"
    rep = ds.milestones([{"date": "2025-01-01", "power": 10, "notes": "[Announced](https://example.com/a) live."}])
    assert rep["date_kind"] == "reported" and rep["first_power_link"] == "https://example.com/a"
    seen = ds.milestones([{"date": "2025-01-01", "power": 10, "notes": "Confirmed via drone imagery of fans."}])
    assert seen["date_kind"] == "seen"


def test_ring_xy_handles_multipolygons():
    f = [{"geometry": {"type": "MultiPolygon", "coordinates": [[[[0, 0], [0.01, 0], [0.01, 0.01], [0, 0]]]]}},
         {"geometry": {"type": "Polygon", "coordinates": [[[1, 1], [1.01, 1], [1, 1.01], [1, 1]]]}}]
    xy = ds.ring_xy(f, 0.0)
    assert xy.shape == (8, 2) and np.isclose(xy[1, 0], 1113.2)
