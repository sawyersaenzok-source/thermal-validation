import numpy as np
import pandas as pd

from thermal_validation import dc_gate1 as g


def _sites():
    rows = [("DC03", "operational", "2023-01-01", "none found", 900), ("DC52", "construction", "2027-01-01", "none found", 100)]
    rows += [(f"S{i}", "operational", "2024-01-01", "none found", 100 + i) for i in range(6)]
    rows += [("G1", "operational", "2025-01-01", "on-site", 50), ("LATE", "operational", "2026-08-01", "none found", 5000)]
    return pd.DataFrame(rows, columns=["site_id", "status", "first_power", "gas", "planned_mw"])


def test_select_half_gas_first_skips_sanity_and_late():
    s = g.select(_sites())
    assert len(s) == 4                     # 8 running after sanity sites out -> 4
    assert s.site_id.iloc[0] == "G1"       # gas first despite low MW
    assert list(s.site_id[1:]) == ["S5", "S4", "S3"]
    assert "LATE" not in set(s.site_id) and "DC03" not in set(s.site_id)


def _el(i, lon, lat, size_deg, tags):
    ring = [(lon, lat), (lon + size_deg, lat), (lon + size_deg, lat + size_deg), (lon, lat + size_deg), (lon, lat)]
    return {"id": i, "tags": tags, "geometry": [{"lon": a, "lat": b} for a, b in ring]}


def test_pick_placebo_rules():
    avoid = np.array([[0.0, 0.0]])
    els = [_el(1, 0.01, 0.0, 0.003, {"building": "warehouse"}),            # 1.1 km: too close
           _el(2, 0.05, 0.0, 0.002, {"building": "warehouse"}),            # 5.6 km, ~5 ha
           _el(3, 0.06, 0.0, 0.004, {"building": "industrial", "telecom": "data_center"}),
           _el(4, 0.20, 0.0, 0.005, {"building": "warehouse"}),            # 22 km: too far
           _el(5, 0.08, 0.0, 0.0025, {"building": "retail", "name": "Big Data Hall"})]
    f = g.pick_placebo(els, 0.0, 0.0, avoid)
    assert f["properties"]["osm_way"] == 2


def test_score_one_detects_step_and_guards():
    rng = np.random.default_rng(1)
    t = pd.date_range("2019-01-01", "2026-11-01", freq="10D")
    fp = "2023-01-01"
    d = pd.DataFrame({"when": t, "bg_k": 290 + 10 * np.sin(2 * np.pi * t.day_of_year / 365.25),
                      "solar_hour": 22.0})
    d["dT"] = rng.normal(0, 0.3, len(t)) + np.where(t >= pd.Timestamp(fp), 1.0, 0.0)
    out = g.score_one(d, fp, np.random.default_rng(0))
    assert out["auc"] > 0.95 and out["p"] < 0.01 and out["shift_k"] > 0.7
    flat = d.assign(dT=rng.normal(0, 0.3, len(t)))
    assert 0.35 < g.score_one(flat, fp, np.random.default_rng(0))["auc"] < 0.65
    few = d[d.when < "2023-06-01"]
    assert np.isnan(g.score_one(few, fp, np.random.default_rng(0))["auc"])


def test_auc():
    assert g.auc([2, 3], [0, 1]) == 1.0 and g.auc([1], [1]) == 0.5 and np.isnan(g.auc([], [1]))
