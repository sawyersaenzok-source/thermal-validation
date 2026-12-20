import numpy as np

from thermal_validation import plan_b, river


def test_river_strip_runs_downstream_only_and_needs_length():
    p = np.zeros(120)
    p[60:70] = 2.0
    hit = river.find_strip(p, 58, tidal=False)
    assert (hit["lo"], hit["hi"], hit["length_m"]) == (60, 69, 1000)
    assert river.find_strip(p, 20, tidal=False) is None  # too far from the plant
    p[:] = 0
    p[60:63] = 2.0
    assert river.find_strip(p, 60, tidal=False)["length_m"] < river.MIN_LENGTH


def test_tidal_strip_runs_both_ways():
    p = np.zeros(160)
    p[70:90] = 2.0
    hit = river.find_strip(p, 80, tidal=True)
    assert (hit["lo"], hit["hi"]) == (70, 89)
    assert all(i < 70 or i > 89 for i in hit["ref_bins"])


def test_centerline_joins_ways_downstream():
    a, b = np.array([[0, 0], [1000, 0]], float), np.array([[1000, 0], [2000, 0]], float)
    line = river.centerline([("R", b), ("R", a), ("other", a)], ("R",))
    assert line[0, 0] == 0 and line[-1, 0] == 2000


def test_bodies_split_at_a_narrow_channel():
    w = np.zeros((100, 200), bool)
    w[10:90, 10:80] = w[10:90, 120:190] = True
    w[48:53, 80:120] = True  # 150 m channel
    b = plan_b.bodies(w)
    assert b[50, 20] != b[50, 180]
    w[30:70, 80:120] = True  # 1.2 km channel
    b = plan_b.bodies(w)
    assert b[50, 20] == b[50, 180]


def test_tidal_scene_counts_whichever_side_is_warm():
    t, bg, pl = (np.zeros((20, 60), bool) for _ in range(3))
    t[:, :20], bg[:, 20:40], pl[:, 40:] = True, True, True
    s = np.zeros((3, 20, 60))
    s[0, :, :8] = 3.0  # one side
    s[1, :, 12:20] = 3.0  # the other
    s[2] = 0.2
    _, ok = plan_b.shows(s, t, bg, pl, tidal=True)
    assert ok.tolist() == [True, True, False]


def test_every_river_plant_is_a_candidate_name():
    assert len(plan_b.TYPES) == 23 and all(v[0] in ("river", "tidal") for v in plan_b.TYPES.values())


def test_river_body_leaves_out_a_reservoir_by_the_bank():
    water = np.zeros((60, 60), bool)
    water[5:25] = True  # river
    water[35:50, 10:30] = True  # reservoir
    body = np.where(water, 1, 0)
    body[35:50] *= 2
    line = np.array([[x * 30.0, -15 * 30.0] for x in range(60)])
    kept = plan_b.river_body(water, body, line, 0, 0)
    assert kept[15].all() and not kept[35:].any()
