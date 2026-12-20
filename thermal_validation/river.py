"""Bank-strip plumes on rivers. Rule in PLAN.md 2.10, amendment 1. No generation data.

A plume that hugs the bank is compared with the same bank, not with mid-river. Position along
the river comes from the OpenStreetMap centerline, whose direction is downstream.
"""
import json

import numpy as np
from rasterio.features import rasterize
from rasterio.warp import transform as warp_xy
from scipy import ndimage

from thermal_validation.osm_lines import OUT

BIN, BAND, WIDE = 100, 400, 5  # bin length (m); how far offshore to look (m); pixels kept per cross-section row
MIN_C, MIN_LENGTH, REACH = 1.0, 600, 2000  # warmth, minimum strip length (m), outfall within this of the plant (m)


def lines(plant, crs):
    """(bridges, river ways) in the grid's metres."""
    out = ([], [])
    for e in json.loads(OUT.read_text(encoding="utf-8"))[plant]:
        xs, ys = warp_xy("EPSG:4326", crs, *zip(*e["xy"]))
        out[e["river"]].append((e["name"], np.column_stack([xs, ys])))
    return out


def centerline(ways, name):
    """Chain the named ways head to tail into the longest downstream line."""
    w = [xy for n, xy in ways if n in name]
    chains = []
    while w:
        c = w.pop(0)
        grew = True
        while grew:
            grew = False
            for i, x in enumerate(w):
                if np.hypot(*(x[0] - c[-1])) < 50:
                    c, grew = np.vstack([c, x[1:]]), True
                elif np.hypot(*(x[-1] - c[0])) < 50:
                    c, grew = np.vstack([x, c[1:]]), True
                if grew:
                    w.pop(i)
                    break
        chains.append(c)
    return max(chains, key=lambda c: np.hypot(*np.diff(c, axis=0).T).sum())


def along(line, x, y):
    """Distance downstream (m) of the nearest point on the line, smoothed over 500 m to tame bends."""
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
    t = np.arange(0, s[-1], 50)
    px, py = (np.convolve(np.pad(np.interp(t, s, line[:, i]), 5, mode="edge"), np.ones(11) / 11, "valid") for i in (0, 1))
    best, where = np.full(x.shape, np.inf), np.zeros(x.shape)
    for a, b, u in zip(px, py, t):
        d = np.hypot(x - a, y - b)
        near = d < best
        best[near], where[near] = d[near], u
    return where


def bank_strip(wet, usable, bridges, pos, plant_rc):
    """Pixels hugging the plant's own bank, and their 100 m bin. Bridges are opened for finding banks, then masked."""
    open_water = wet | ndimage.binary_dilation(bridges, iterations=2)
    land, n = ndimage.label(~open_water)
    size = ndimage.sum(~open_water, land, range(n + 1))
    d = np.hypot(*(np.indices(wet.shape) - np.array(plant_rc)[:, None, None]))
    d[(land == 0) | (size[land] < 500)] = np.inf  # ignore wharves and small islands (under 0.45 km2)
    bank = land == land[np.unravel_index(np.argmin(d), d.shape)]
    off = ndimage.distance_transform_edt(~bank) * 30
    ok = usable & ~ndimage.binary_dilation(bridges, iterations=5) & (off <= BAND)
    b = (pos // BIN).astype(int)
    # in each bin keep only the innermost 150 m of usable water
    inner = np.full(b.max() + 1, np.inf)
    np.minimum.at(inner, b[ok], off[ok])
    strip = ok & (off < inner[b] + WIDE * 30)
    return strip, b


def profile(values, strip, b):
    """Mean of each bin, NaN where fewer than 3 pixels have data."""
    ok = strip & np.isfinite(values)
    n = np.bincount(b[ok], minlength=b.max() + 1)
    return np.where(n >= 3, np.bincount(b[ok], values[ok], minlength=b.max() + 1) / np.maximum(n, 1), np.nan)


def run_from(p, start, ref, step):
    """Last warm bin going one way from start; gaps of up to 2 cool or missing bins are allowed."""
    end, i, gap = start, start, 0
    while 0 <= i + step < len(p) and gap <= 2:
        i += step
        if np.isfinite(p[i]) and p[i] - ref >= MIN_C:
            end, gap = i, 0
        else:
            gap += 1
    return end


def find_strip(p, home, tidal):
    """Longest warm run whose outfall end is within REACH of the plant.

    River: runs downstream, judged against the bank 1 to 4 km upstream of its start.
    Tidal river: runs both ways, judged against the bank 2 to 5 km away on both sides.
    """
    best = None
    for s in range(max(0, home - REACH // BIN), min(len(p), home + REACH // BIN + 1)):
        if not np.isfinite(p[s]):
            continue
        ref_bins = [i for i in (list(range(s - 40, s - 9)) if not tidal else list(range(s - 50, s - 19)) + list(range(s + 20, s + 51)))
                    if 0 <= i < len(p) and np.isfinite(p[i])]
        if len(ref_bins) < 10:
            continue
        ref = float(np.median(p[ref_bins]))
        if p[s] - ref < MIN_C:
            continue
        hi = run_from(p, s, ref, 1)
        lo = run_from(p, s, ref, -1) if tidal else s
        if tidal:
            ref_bins = [i for i in ref_bins if i < lo - 5 or i > hi + 5]
            if len(ref_bins) < 10:
                continue
        if best is None or hi - lo > best["hi"] - best["lo"]:
            best = {"lo": lo, "hi": hi, "start": s, "ref": ref, "ref_bins": ref_bins, "length_m": (hi - lo + 1) * BIN}
    return best


def draw_bridges(ways, shape, transform):
    if not ways:
        return np.zeros(shape, bool)
    return rasterize([{"type": "LineString", "coordinates": xy.tolist()} for _, xy in ways], shape, transform=transform, all_touched=True).astype(bool)
