"""Plan B Gate 1: plumes at the Jiangsu and Zhejiang candidates. Rules in PLAN.md 2.10, amendment 1.

No generation data is read anywhere in this file.
Run: python -m thermal_validation.plan_b download
     python -m thermal_validation.plan_b score      (once; refuses to overwrite)
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import pystac_client
import rasterio
from rasterio.warp import transform as warp_xy
from scipy import ndimage

from thermal_validation import river
from thermal_validation.china_blind import placebo_of
from thermal_validation.china_gate_a import MAX_KM, MIN_AREA, geometry, search, verdict
from thermal_validation.china_scope import PX_KM2, erode, largest_patch
from thermal_validation.imagery import STAC, fetch_scene, st_kelvin

YANGTZE = ("长江", "长江南支")
# tracker name (without " Power Station") -> type and, for rivers, the centerline's names
TYPES = {
    "Jiangsu Nanre Thermal": ("river", YANGTZE), "Jinling": ("river", YANGTZE), "Datang Nanjing Xiaguan-3": ("river", YANGTZE),
    "Jurong": ("river", YANGTZE), "Jiangsu Zhenjiang": ("river", YANGTZE), "Guoxin Yangzhou": ("river", YANGTZE),
    "Jianbi": ("river", YANGTZE), "Taizhou": ("river", YANGTZE), "Lanxi": ("river", ("衢江", "兰江")),
    "Ligang": ("tidal", YANGTZE), "Jiangyin Sulong": ("tidal", YANGTZE), "Yancheng Binhai Port": ("tidal", YANGTZE),
    "Zhangjiagang Shazhou": ("tidal", YANGTZE), "Jiangsu Nantong": ("tidal", YANGTZE), "Changshu-1": ("tidal", YANGTZE),
    "Changshu-2": ("tidal", YANGTZE), "Huaneng Taicang": ("tidal", YANGTZE), "Taicanggang": ("tidal", YANGTZE),
    "Guohua Taicang": ("tidal", YANGTZE), "Jiangsu Chenjiagang": ("tidal", ("灌河",)), "Jiangsu Sheyanggang": ("tidal", ("射阳河",)),
    "Zheneng Wenzhou": ("tidal", ("瓯江",)), "Zhejiang Taizhou-1": ("tidal", ("椒江",))}
COAL_GW = {"Jiangsu": 75.6, "Zhejiang": 45.3}
INDEX, OUT, MASKS = Path("data/china/plan_b_scenes.csv"), Path("data/china/plan_b.csv"), Path("data/china/plan_b_masks.npz")
AROUND = 400


def candidates() -> pd.DataFrame:
    g = pd.read_csv("data/china/plants_1gw.csv")
    g = g[g.prov.isin(["Jiangsu", "Zhejiang"]) & (g.w2 >= 0.5)].copy()
    g["name"] = g.plant.str.replace(" Power Station", "")
    g["key"] = g["name"].str.lower().str.replace(r"[^a-z0-9]+", "_", regex=True)
    g["type"] = [TYPES.get(n, ("open", ()))[0] for n in g["name"]]
    return g.sort_values(["prov", "lon"]).set_index("key")


def download() -> None:
    client, rows = pystac_client.Client.open(STAC), []
    for key, p in candidates().iterrows():
        s = search(client, p.lon, p.lat)
        with ThreadPoolExecutor(8) as ex:
            got = list(ex.map(lambda i: fetch_scene(i, f"china/plan_b/{key}", p.lon, p.lat), s["item"]))
        s = s.drop(columns="item").assign(key=key, file=[r["file"] for r in got], ok=[Path(r["file"]).exists() for r in got])
        rows.append(s)
        pd.concat(rows).to_csv(INDEX, index=False)
        print(key, len(s), "failed", int((~s.ok).sum()), "path/row", s.pr.iloc[0], "cloud max", s.cloud.max(), flush=True)


def bodies(water):
    """Label water bodies, splitting them where the open channel is under about 360 m."""
    core, n = ndimage.label(erode(water, 3))
    if n == 0:
        return np.where(water, 1, 0)
    near = ndimage.distance_transform_edt(core == 0, return_distances=False, return_indices=True)
    return np.where(water, core[tuple(near)], 0)


def read(files):
    """Stack of temperatures (NaN if cloudy), the always-wet area, colour images, and the grid."""
    k, rgb, wet, looks = [], [], 0, 0
    for f in files:
        with rasterio.open(f) as d:
            a, b, crs = d.read()[:, :400, :400], d.bounds, d.crs
        clear = (a[2] & 0b11111) == 0
        wet, looks = wet + (clear & (a[5] > a[7])), looks + clear
        k.append(np.where(clear, st_kelvin(a[0]), np.nan))
        rgb.append(np.clip((np.moveaxis(a[4:7], 0, 2) * 2.75e-5 - 0.2) / 0.3, 0, 1) ** 0.7)
    wet = (looks >= len(files) / 2) & (wet >= 0.75 * np.maximum(looks, 1))
    return np.stack(k), wet, rgb, b, crs


def mean_map(a):
    n = np.isfinite(a).sum(0)
    return np.where(n >= len(a) / 2, np.nansum(a, 0) / np.maximum(n, 1), np.nan)


def minus_body_median(k, body):
    """Temperature minus the same scene's median over the same water body."""
    out = np.full_like(k, np.nan)
    for i in np.unique(body[body > 0]):
        m = body == i
        if m.sum() * PX_KM2 >= 0.5:
            with np.errstate(all="ignore"):
                med = np.array([np.median(v) if (v := s[m & np.isfinite(s)]).size else np.nan for s in k])
            out[:, m] = k[:, m] - med[:, None]
    return out


def shows(a, target, background, placebo, tidal):
    """Excess warmth per scene, NaN if under 80% clear, and whether each scene shows the plume."""
    ex, ok = np.full(len(a), np.nan), np.zeros(len(a), bool)
    for i, s in enumerate(a):
        if min(np.isfinite(s[m]).mean() for m in ((target, background, placebo) if tidal else (target, background))) < 0.8:
            continue
        b = np.nanmedian(s[background])
        ex[i] = (np.nanpercentile(s[target], 90) if tidal else np.nanmean(s[target])) - b
        ok[i] = ex[i] >= 1 and (not tidal or np.nanpercentile(s[target], 90) - np.nanpercentile(s[placebo], 90) >= 1)
    return ex, ok


def open_water(a, mean, water, body, km):
    """0.1 km2 patch in the average, then a target around its hottest point."""
    hot = largest_patch((np.nan_to_num(mean, nan=-9) >= 1) & (km <= MAX_KM))
    out = {"size": round(hot.sum() * PX_KM2, 2), "enough": hot.sum() * PX_KM2 >= MIN_AREA, "patch": hot}
    if not hot.any():
        return out
    smooth = ndimage.uniform_filter(np.where(hot, mean, 0.0), 3)
    r, c = np.unravel_index(np.argmax(np.where(hot, smooth, -9)), hot.shape)
    y, x = np.indices(hot.shape)
    same = water & (body == body[r, c])
    t = same & (np.hypot(y - r, x - c) * 30 <= AROUND)
    d = ndimage.distance_transform_edt(~t) * 0.03
    bg = same & (np.abs(np.nan_to_num(mean, nan=9)) <= 0.5) & (d >= 2) & (d <= 6)
    if bg.sum() < 3 * t.sum():
        return out
    pl = placebo_of(bg, water, t)
    return out | {"target": t, "background": bg & ~pl, "placebo": pl}


def river_body(water, body, line, left, top):
    """Only the water body the river's centerline runs through: no ponds or reservoirs beside the bank."""
    r, c = ((top - line[:, 1]) / 30).astype(int), ((line[:, 0] - left) / 30).astype(int)
    inside = (r >= 0) & (c >= 0) & (r < water.shape[0]) & (c < water.shape[1])
    on = np.zeros(water.shape, bool)
    on[r[inside], c[inside]] = True
    near = body[ndimage.binary_dilation(on, iterations=10) & (body > 0)]
    return water & (body == np.bincount(near).argmax()) if near.size else np.zeros_like(water)


def bank(a, mean, wet, water, body, p, b, crs, kind, names):
    """Bank strip of at least 600 m, then a target along it."""
    ways, rivers = river.lines(p.plant, crs)
    tr = rasterio.transform.from_origin(b.left, b.top, 30, 30)
    (x,), (y,) = warp_xy("EPSG:4326", crs, [p.lon], [p.lat])
    r, c = (b.top - y) / 30, (x - b.left) / 30
    yy, xx = np.indices(wet.shape)
    line = river.centerline(rivers, names)
    water = river_body(water, body, line, b.left, b.top)
    pos = river.along(line, b.left + (xx + 0.5) * 30, b.top - (yy + 0.5) * 30)
    strip, bins = river.bank_strip(wet, water, river.draw_bridges(ways, wet.shape, tr), pos, (r, c))
    prof = river.profile(mean, strip, bins)
    hit = river.find_strip(prof, int(bins[int(r), int(c)]), kind == "tidal")
    if hit is None:
        return {"size": 0, "enough": False, "patch": np.zeros_like(wet)}
    run = strip & (bins >= hit["lo"]) & (bins <= hit["hi"])
    out = {"size": hit["length_m"], "enough": hit["length_m"] >= river.MIN_LENGTH, "patch": run}
    if kind == "tidal":
        peak = hit["lo"] + int(np.nanargmax(prof[hit["lo"]:hit["hi"] + 1]))
        t = strip & (np.abs(bins - peak) <= AROUND // river.BIN)
    else:
        t = run & (bins < hit["lo"] + 15)
    far = sorted(hit["ref_bins"], key=lambda i: -abs(i - hit["start"]))
    pl, ref = far[: len(far) // 3], far[len(far) // 3:]
    return out | {"target": t, "background": strip & np.isin(bins, ref) & ~t, "placebo": strip & np.isin(bins, pl) & ~t}


def analyse(p, s):
    k, wet, rgb, b, crs = read(s.file)
    water = erode(wet)
    body = bodies(water)
    a = minus_body_median(k, body)
    mean = mean_map(a)
    ext, km = geometry(b, crs, wet.shape, p.lon, p.lat)
    kind, names = TYPES.get(p["name"], ("open", ()))
    res = open_water(a, mean, water, body, km) if kind == "open" else bank(a, mean, wet, water, body, p, b, crs, kind, names)
    ex, ok = shows(a, res["target"], res["background"], res["placebo"], kind != "river") if "target" in res else (np.full(len(a), np.nan), np.zeros(len(a), bool))
    v = verdict(MIN_AREA if res["enough"] else 0, np.where(ok, 9.0, np.where(np.isfinite(ex), 0.0, np.nan)), s.summer)
    old = largest_patch((np.nan_to_num(mean, nan=-9) >= 1) & (km <= MAX_KM)).sum() * PX_KM2
    return res, ex, ok, v, {"mean": mean, "anom": a, "rgb": rgb, "ext": ext, "b": b, "crs": crs, "old_km2": round(old, 2)}


def score() -> None:
    if OUT.exists():
        raise SystemExit("Gate 1 is scored once, and it has been.")
    idx, rows, masks = pd.read_csv(INDEX), [], {}
    for key, p in candidates().iterrows():
        s = idx[(idx.key == key) & idx.ok]
        res, ex, ok, v, m = analyse(p, s)
        rows.append({"key": key, "prov": p.prov, "mw": p.mw, "type": p.type, "size": res["size"], "old_area_km2": m["old_km2"],
                     "excess_C": round(float(np.nanmedian(ex)), 1) if np.isfinite(ex).any() else np.nan, **v})
        for n in ("patch", "target", "background", "placebo"):
            if n in res:
                masks[f"{key}_{n}"] = res[n]
        masks[f"{key}_grid"] = np.array([m["b"].left, m["b"].top, m["crs"].to_epsg()], float)
        print(rows[-1], flush=True)
    d = pd.DataFrame(rows)
    d.to_csv(OUT, index=False)
    np.savez_compressed(MASKS, **masks)
    for pr, g in d.groupby("prov"):
        for lab, ok in (("amended rule", g["pass"]), ("area alone, for comparison", g.old_area_km2 >= MIN_AREA)):
            print(f"{pr}, {lab}: {int(ok.sum())} of {len(g)} plants, {g.mw[ok].sum() / 1000:.1f} GW, {g.mw[ok].sum() / 10 / COAL_GW[pr]:.0f}% of coal")


if __name__ == "__main__":
    {"download": download, "score": score}[sys.argv[1]]()
