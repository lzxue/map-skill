#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""series_analyze.py — 按路网密度自动评估系列城市的取景半径与横竖版。

思路：
1. 以城市中心取 52 km 方形范围，z13 拉路网（只解析 roads 层，不碰建筑）。
2. 按 500 m 网格累计「加权路长」，得到密度图；3×3 平滑。
3. 取高密度区做闭运算（跨江、跨河不断开），再取最大连通块。
4. 用密度加权的 3%–97% 分位裁剪细长尾巴，得到建成区外接框。
5. 外接框长轴决定横竖版，按画幅可视比例反推半径，留 8% 边距并限幅。

输出 analysis.json 与每城 debug 图（密度 + 掩膜 + 取景框）。
输入按清单 coord 转成 WGS-84 再分析；输出的 focus_lng/lat 会转回清单坐标系，
offset_e_km / offset_n_km 为 WGS-84 下的近似偏移。
"""

import json
import math
import os
import sys
from collections import deque

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import geo
import mvt
import source
import tiles

# ------------------------------------------------------------------ 参数
ANALYSIS_HALF = 26000        # 分析范围半宽（3857 米），即 52 km 方形
ZOOM = 13
GRID = 104                   # 104 × 104，单格 500 m
SMOOTH = 1                   # 密度平滑次数
MASK_PCT = 0.50              # 掩膜阈值 = 该分位密度 * 0.50（= 城市典型密度的一半）
CLOSE_ITERS = 2              # 闭运算次数（1 次 ≈ 跨 1 km 空隙）
TRIM = 0.03                  # 两侧各裁 3% 的稀疏尾巴
FILL = 0.86                  # 建成区占可视范围的比例（留 14% 余量）
R_MIN, R_MAX = 18000, 32000  # 半径上下限（3857 米）
LANDSCAPE_AT = 1.15          # 建成区宽高比 ≥ 1.15 用横版，否则竖版
CORE_R = 15000               # 方向参考的核心半径（仅记录）
TRIM_CORE = 0.03             # 核心区裁剪
CENTER_BLEND = 0.7           # 取景中心向路网质心移动的比例

WEIGHT = {
    "motorway": 2.5, "trunk": 2.5, "primary": 2.0, "secondary": 1.4,
    "tertiary": 1.1, "residential": 0.8, "service": 0.3, "path": 0.15,
    "rail": 0.4,
}

def load_cities(path, default_coord="wgs84"):
    """从清单读取城市：支持数组或 {cities:[...]}，字段见 references/series-production.md。"""
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        rows = data.get("cities") or data.get("rows") or data.get("items")
        if rows is None:
            raise SystemExit("清单里没有 cities / rows 数组：%s" % path)
        series_coord = data.get("coord") or default_coord
    else:
        rows = data
        series_coord = default_coord
    out = []
    for i, r in enumerate(rows):
        key = str(r.get("key") or r.get("slug") or "city%02d" % (i + 1))
        lng = r.get("lng")
        if lng is None:
            lng = r.get("center_lng", r.get("focus_lng"))
        lat = r.get("lat")
        if lat is None:
            lat = r.get("center_lat", r.get("focus_lat"))
        if lng is None or lat is None:
            raise SystemExit("第 %d 条缺少 lng/lat：%s" % (i + 1, key))
        out.append({
            "key": key,
            "cn": r.get("cn") or r.get("name") or key,
            "en": r.get("en") or r.get("title") or key,
            "country": r.get("country") or r.get("subtitle") or "",
            "lng": float(lng),
            "lat": float(lat),
            "coord": r.get("coord") or series_coord,
            "old_radius_km": r.get("old_radius_km", 0) or 0,
        })
    return out

# 竖版 50×70 + text-ratio 0.18：可视宽 2r，高 2.296r
# 横版 70×50 + text-ratio 0.18：可视宽 2r，高 1.172r
H_FACTOR = {"portrait": 2.296, "landscape": 1.172}


# ------------------------------------------------------------------ 取路网
def fetch_roads(lng, lat):
    bbox = geo.bbox_merc(lng, lat, ANALYSIS_HALF)
    tile_list = geo.tiles_covering(bbox, ZOOM)
    blobs = tiles.fetch_many("pmtiles", tile_list, workers=12,
                             progress=lambda i, n: None)
    if not blobs:
        raise SystemExit("瓦片为空：%.4f,%.4f" % (lng, lat))
    roads = []
    for (z, tx, ty), data in blobs.items():
        try:
            layers = mvt.parse(data)
        except Exception:
            continue
        layer = layers.get("roads")
        if not layer:
            continue
        rect = source._tile_rect(z, tx, ty, layer.extent)
        for feat in layer:
            if feat.geom_type != "line":
                continue
            kind = source._norm_road(
                source._pmap_get(feat, "pmap:kind_detail", "pmap:kind"))
            if not kind:
                continue
            for ring in feat.rings:
                pts = source._to_merc(z, tx, ty, layer.extent, ring)
                for piece in source._clip_line(pts, rect):
                    roads.append((kind, piece))
    return bbox, roads, len(blobs)


# ------------------------------------------------------------------ 密度
def density(bbox, roads):
    """按 500m 网格统计「街区级道路条数」——比路长更能区分城区与乡野。

    排除高速/快速路（它们穿乡野）、铁路、步道，只保留城市街道结构。
    """
    w, s, e, n = bbox
    cell = (e - w) / GRID
    dens = np.zeros((GRID, GRID), dtype=np.float32)
    skip = {"path", "rail", "motorway", "trunk"}
    for kind, pts in roads:
        if kind in skip:
            continue
        cells = set()
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            i = int((n - (y0 + y1) / 2) / cell)
            j = int(((x0 + x1) / 2 - w) / cell)
            if 0 <= i < GRID and 0 <= j < GRID:
                cells.add((i, j))
        for i, j in cells:
            dens[i, j] += 1.0
    return dens, cell


def _max3(m):
    p = np.pad(m, 1, mode="constant")
    out = m.copy()
    for di in (0, 1, 2):
        for dj in (0, 1, 2):
            out = np.maximum(out, p[di:di + GRID, dj:dj + GRID])
    return out


def _min3(m):
    return ~_max3(~m)


def smooth(m, times=1):
    for _ in range(times):
        p = np.pad(m, 1, mode="edge")
        acc = np.zeros_like(m)
        for di in (0, 1, 2):
            for dj in (0, 1, 2):
                acc += p[di:di + GRID, dj:dj + GRID]
        m = acc / 9.0
    return m


def largest_component(mask):
    seen = np.zeros_like(mask, dtype=bool)
    best = []
    for i in range(GRID):
        for j in range(GRID):
            if not mask[i, j] or seen[i, j]:
                continue
            q = deque([(i, j)])
            seen[i, j] = True
            comp = []
            while q:
                a, b = q.popleft()
                comp.append((a, b))
                for da in (-1, 0, 1):
                    for db in (-1, 0, 1):
                        na, nb = a + da, b + db
                        if 0 <= na < GRID and 0 <= nb < GRID \
                                and mask[na, nb] and not seen[na, nb]:
                            seen[na, nb] = True
                            q.append((na, nb))
            if len(comp) > len(best):
                best = comp
    out = np.zeros_like(mask, dtype=bool)
    for a, b in best:
        out[a, b] = True
    return out


def weighted_span(profile, trim=TRIM):
    total = float(profile.sum())
    if total <= 0:
        return 0, len(profile) - 1
    c = np.cumsum(profile) / total
    lo = int(np.searchsorted(c, trim))
    hi = int(np.searchsorted(c, 1.0 - trim))
    return max(0, lo), min(len(profile) - 1, hi)


def coord_from_wgs84(lng, lat, coord):
    """把 WGS-84 取景中心转回清单坐标系，便于直接写回 manifest。"""
    c = (coord or "wgs84").lower()
    if c in ("wgs84", "wgs", "epsg4326"):
        return lng, lat
    if c in ("gcj02", "gcj", "amap", "gaode", "tencent"):
        return geo.wgs84_to_gcj02(lng, lat)
    if c in ("bd09", "bd09ll", "baidu"):
        glng, glat = geo.wgs84_to_gcj02(lng, lat)
        x_pi = math.pi * 3000.0 / 180.0
        z = math.sqrt(glng * glng + glat * glat) \
            + 0.00002 * math.sin(glat * x_pi)
        theta = math.atan2(glat, glng) \
            + 0.000003 * math.cos(glng * x_pi)
        return z * math.cos(theta) + 0.0065, z * math.sin(theta) + 0.006
    raise ValueError("未知坐标系 %r" % coord)


def analyze(lng, lat):
    bbox, roads, n_tiles = fetch_roads(lng, lat)
    dens, cell = density(bbox, roads)
    dens = smooth(dens, SMOOTH)

    valid = dens[dens > 0]
    ref = float(np.percentile(valid, 92)) if valid.size else 0.0
    mask = dens >= max(ref * MASK_PCT, 1e-9)
    for _ in range(CLOSE_ITERS):
        mask = _min3(_max3(mask))
    comp = largest_component(mask)

    row = (dens * comp).sum(axis=1)
    col = (dens * comp).sum(axis=0)
    i0, i1 = weighted_span(row)
    j0, j1 = weighted_span(col)

    w = (j1 - j0 + 1) * cell
    h = (i1 - i0 + 1) * cell
    aspect = w / h if h else 1.0

    # 方向只看 15 km 核心：外围的邻市/卫星城不参与判断
    core_mask = mask.copy()
    yy, xx = np.mgrid[0:GRID, 0:GRID]
    core_r = ((yy - (GRID - 1) / 2.0) ** 2 + (xx - (GRID - 1) / 2.0) ** 2) ** 0.5 * cell
    core_mask &= core_r <= CORE_R
    core_comp = largest_component(core_mask)
    if core_comp.sum() < 50:
        core_comp = comp
    cy0, cy1 = weighted_span((dens * core_comp).sum(axis=1), TRIM_CORE)
    cx0, cx1 = weighted_span((dens * core_comp).sum(axis=0), TRIM_CORE)
    core_w = (cx1 - cx0 + 1) * cell
    core_h = (cy1 - cy0 + 1) * cell
    core_aspect = core_w / core_h if core_h else 1.0

    orient = "landscape" if aspect >= LANDSCAPE_AT else "portrait"
    r = max(w / 2.0, h / H_FACTOR[orient]) / FILL
    r = float(np.clip(r, R_MIN, R_MAX))
    vw, vh = 2 * r, H_FACTOR[orient] * r

    # 取景中心：路网密度质心，向行政中心回拉 30%，避免偏离地标太远
    wt = dens * comp
    cy_i = float((wt * yy).sum() / wt.sum())
    cx_j = float((wt * xx).sum() / wt.sum())
    off_x = (cx_j - (GRID - 1) / 2.0) * cell
    off_y = ((GRID - 1) / 2.0 - cy_i) * cell
    clng, clat = geo.merc_to_lnglat(
        geo.lnglat_to_merc(lng, lat)[0] + off_x * CENTER_BLEND,
        geo.lnglat_to_merc(lng, lat)[1] + off_y * CENTER_BLEND)

    return {
        "center": (lng, lat),
        "bbox": bbox,
        "cell": cell,
        "density": dens,
        "mask": mask,
        "comp": comp,
        "urban_w": w,
        "urban_h": h,
        "aspect": aspect,
        "core_w": core_w,
        "core_h": core_h,
        "core_aspect": core_aspect,
        "orientation": orient,
        "focus": (clng, clat),
        "offset_km": (off_x / 1000.0, off_y / 1000.0),
        "radius": r,
        "view_w": vw,
        "view_h": vh,
        "fill": (w * h) / (vw * vh),
        "tiles": n_tiles,
        "roads": len(roads),
        "saturated": max(w, h) > 0.86 * 2 * ANALYSIS_HALF,
    }


# ------------------------------------------------------------------ 调试图
def debug_png(res, path, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from matplotlib import font_manager

    fp = os.environ.get("MAP_POSTER_FONT") or "/System/Library/Fonts/STHeiti Medium.ttc"
    if os.path.exists(fp):
        font_manager.fontManager.addfont(fp)
        plt.rcParams["font.family"] = \
            font_manager.FontProperties(fname=fp).get_name()
    elif not os.environ.get("MAP_POSTER_FONT"):
        for cand in ("/System/Library/Fonts/PingFang.ttc",
                     "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
            if os.path.exists(cand):
                font_manager.fontManager.addfont(cand)
                plt.rcParams["font.family"] = \
                    font_manager.FontProperties(fname=cand).get_name()
                break

    d = res["density"]
    comp = res["comp"]
    shown = np.where(comp, d, 0)
    fig, ax = plt.subplots(figsize=(6, 6), dpi=150)
    ax.imshow(shown, cmap="magma", interpolation="nearest")
    ax.contour(res["mask"].astype(float), levels=[0.5], colors="#4fd1c5",
               linewidths=0.8)
    r = res["radius"]
    w, s, e, n = res["bbox"]
    cell = res["cell"]
    vw, vh = res["view_w"], res["view_h"]
    x0 = (w + e) / 2 - vw / 2
    y0 = (s + n) / 2 - vh / 2
    ax.add_patch(Rectangle(((x0 - w) / cell, (n - (y0 + vh)) / cell),
                           vw / cell, vh / cell, fill=False,
                           edgecolor="#38bdf8", linewidth=1.6))
    ax.set_title("%s  %s  r=%.1f km  urban %.0f×%.0f  core %.0f×%.0f (%.2f)"
                 % (title, res["orientation"], r / 1000,
                    res["urban_w"] / 1000, res["urban_h"] / 1000,
                    res["core_w"] / 1000, res["core_h"] / 1000,
                    res["core_aspect"]), fontsize=9)
    ax.set_xticks([])
    ax.set_yticks([])
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    import argparse

    ap = argparse.ArgumentParser(
        description="按路网密度评估系列城市的取景半径与横竖版，输出 analysis.json")
    ap.add_argument("manifest", help="城市清单 JSON（数组或 {cities:[...]}）")
    ap.add_argument("--out", help="输出目录，默认 <清单目录>/analysis")
    ap.add_argument("--keys", nargs="*", default=[], help="只跑指定 key")
    ap.add_argument("--coord", help="覆盖清单里的 coord（wgs84/gcj02/bd09）")
    ap.add_argument("--r-min", type=float, default=18, help="自动半径下限 km，默认 18")
    ap.add_argument("--r-max", type=float, default=32, help="自动半径上限 km，默认 32")
    ap.add_argument("--half", type=float, default=26, help="分析范围半宽 km，默认 26")
    ap.add_argument("--zoom", type=int, default=13, help="分析瓦片级别，默认 13")
    ap.add_argument("--debug", action="store_true", help="额外输出密度/框选调试图")
    args = ap.parse_args()

    global R_MIN, R_MAX, ANALYSIS_HALF, ZOOM
    R_MIN = int(args.r_min * 1000)
    R_MAX = int(args.r_max * 1000)
    ANALYSIS_HALF = int(args.half * 1000)
    ZOOM = args.zoom

    manifest = os.path.abspath(args.manifest)
    out_dir = os.path.abspath(
        args.out or os.path.join(os.path.dirname(manifest), "analysis"))
    os.makedirs(out_dir, exist_ok=True)
    cities = load_cities(manifest)
    want = set(args.keys)

    rows = []
    for c in cities:
        if want and c["key"] not in want:
            continue
        if args.coord:
            c["coord"] = args.coord
        print("分析 %s ..." % c["cn"], flush=True)
        wlng, wlat = geo.to_wgs84(c["lng"], c["lat"], c["coord"])
        res = analyze(wlng, wlat)
        if args.debug:
            debug_png(res, os.path.join(out_dir, c["key"] + ".png"), c["cn"])
        flng, flat = coord_from_wgs84(res["focus"][0], res["focus"][1], c["coord"])
        row = {
            "key": c["key"], "cn": c["cn"], "en": c["en"],
            "country": c["country"], "coord": c["coord"],
            "lng": c["lng"], "lat": c["lat"],
            "old_radius_km": c["old_radius_km"],
            "urban_w_km": round(res["urban_w"] / 1000, 1),
            "urban_h_km": round(res["urban_h"] / 1000, 1),
            "aspect": round(res["aspect"], 3),
            "core_w_km": round(res["core_w"] / 1000, 1),
            "core_h_km": round(res["core_h"] / 1000, 1),
            "core_aspect": round(res["core_aspect"], 3),
            "orientation": res["orientation"],
            "radius_km": round(res["radius"] / 1000, 1),
            "focus_lng": round(flng, 5),
            "focus_lat": round(flat, 5),
            "offset_e_km": round(res["offset_km"][0], 1),
            "offset_n_km": round(res["offset_km"][1], 1),
            "fill": res["fill"],
            "view_w_km": round(res["view_w"] / 1000, 1),
            "view_h_km": round(res["view_h"] / 1000, 1),
            "saturated": bool(res["saturated"]),
            "tiles": res["tiles"],
            "roads": res["roads"],
        }
        rows.append(row)
        print("  %s %s 轮廓 %.1f×%.1f (%.2f) 偏移 E%+.1f N%+.1f -> r=%.1f km "
              "画幅 %.0f×%.0f fill=%.0f%%"
              % (c["cn"], row["orientation"], row["urban_w_km"], row["urban_h_km"],
                 row["aspect"], row["offset_e_km"], row["offset_n_km"],
                 row["radius_km"], row["view_w_km"], row["view_h_km"],
                 row["fill"] * 100), flush=True)

    out = os.path.join(out_dir, "analysis.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, ensure_ascii=False, indent=2)
    print("写出 %s（%d 城）" % (out, len(rows)))


if __name__ == "__main__":
    main()
