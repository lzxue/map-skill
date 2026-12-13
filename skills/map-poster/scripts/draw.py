#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""draw.py — 把 Scene 渲染成海报。

两种画法共用同一套场景模型和主题：

  poster   路网是主角。地块只留极淡一层，道路按等级分粗细，像城市肌理速写。
  block    街区是主角。地块分色、建筑填色描边、道路压细，像插画地图。

线宽不写死像素，而是按「真实道路宽度（米）」换算成 points：
视野宽 2×radius 米对应 fig_w×72 points，所以同一套参数在 5km 和 20km
视野下粗细比例自动一致，不会出现放大后变成一团黑线。
"""

import math

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import to_rgb
from matplotlib.patches import Circle

import fonts

# 各等级道路的「视觉宽度」（米），用于换算线宽。
# 比真实路面窄一档：真实宽度含辅路、绿化带、人行道，照搬会把主干道画成色带，
# 把支路挤没。海报要看的是城市肌理，主次分明比尺寸精确重要。
ROAD_WIDTH_M = {
    "motorway": 38, "trunk": 30, "primary": 23, "secondary": 17,
    "tertiary": 12.5, "residential": 8, "service": 4.5, "path": 2.2, "rail": 3.5,
}

# 绘制顺序：细的在下，粗的压在上面
ROAD_DRAW_ORDER = ["path", "rail", "service", "residential", "tertiary",
                   "secondary", "primary", "trunk", "motorway"]

# 地块绘制顺序：(类别, 向墨色混合量, zorder)
# 面积大的在下、细碎的在上；城市地块垫底，林地/绿地压在上面，
# 冰川最上（山体雪线不该被别的色块盖住）。
LAND_DRAW_ORDER = [
    ("urban", 0.10, 1.00),
    ("farm", 0.12, 1.10),
    ("green", 0.16, 1.20),
    ("barren", 0.10, 1.15),
    ("wood", 0.10, 1.30),
    ("glacier", 0.05, 1.35),
    ("site", 0.14, 1.40),
]


class Layout:
    """版式参数。尺寸单位英寸，半径单位米。"""

    def __init__(self, fig_w=8.27, fig_h=11.69, dpi=300, radius=5000,
                 style="poster", shape="rect", text_ratio=0.14,
                 fade=True, labels=True, buildings=None, min_lw=0.22,
                 road_boost=1.0, text_scale=1.0, attribution=True,
                 bleed=False, text_lift=0.0):
        self.fig_w = fig_w
        self.fig_h = fig_h
        self.dpi = dpi
        self.radius = radius
        self.style = style
        self.shape = shape
        self.text_ratio = text_ratio
        self.fade = fade
        self.labels = labels
        self.buildings = (style == "block") if buildings is None else buildings
        self.min_lw = min_lw
        self.road_boost = road_boost
        self.text_scale = text_scale
        self.attribution = attribution
        self.bleed = bleed
        # 文字块整体上移的页面高度比例：手机壁纸用来避开底部 Dock。
        self.text_lift = text_lift

    # 地图区域（不含文字区）的英寸尺寸
    @property
    def map_h(self):
        # bleed：地图铺满整页，文字压在渐变遮罩上，不再切出独立文字区
        if self.bleed:
            return self.fig_h
        return self.fig_h * (1 - self.text_ratio) if self.text_ratio else self.fig_h

    @property
    def aspect(self):
        return self.fig_w / self.map_h

    def view(self, cx, cy):
        """返回 (x0, x1, y0, y1)，保证覆盖半径 radius 的圆且填满地图区域。"""
        w = 2 * self.radius
        h = w / self.aspect
        if h < 2 * self.radius:
            h = 2 * self.radius
            w = h * self.aspect
        return cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2

    def bbox(self, cx, cy):
        """view() 的 (w, s, e, n) 形式，给瓦片计算和数据过滤用。"""
        x0, x1, y0, y1 = self.view(cx, cy)
        return (x0, y0, x1, y1)

    def meters_per_point(self):
        """地图区域 1 point 对应多少米，用于线宽换算。"""
        return (2 * self.radius) / (self.fig_w * 72.0)

    def circle_geom(self):
        """圆形裁切的 (cx, cy, r_in)：cx/cy 是整页 figure 占比，r_in 是英寸。

        直径按「文字区以上」的可视区取，圆心也落在这块区域的中心。
        bleed 满幅时整页都是地图，若仍按整页居中取圆，圆会压到文字上，
        底弧还会被渐变洗掉。
        """
        vis_h_in = (self.fig_h * (1 - self.text_ratio)
                    if self.text_ratio else self.fig_h)
        r_in = min(self.fig_w, vis_h_in) / 2 * 0.94
        cy = (self.text_ratio + (1 - self.text_ratio) / 2) if self.text_ratio else 0.5
        return 0.5, cy, r_in


# ------------------------------------------------------------------ 小工具
def _polys(rings_list):
    """[[ring, ...], ...] -> PolyCollection 需要的顶点列表。

    MVT 的环方向不保证，这里不做洞的判断（海报尺度下影响很小），
    每个环都当独立面画，视觉效果一致。
    """
    verts = []
    for rings in rings_list:
        for ring in rings:
            if len(ring) >= 3:
                verts.append(ring)
    return verts


def _signed_area(ring):
    a = 0.0
    for i in range(len(ring) - 1):
        a += ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1]
    return a / 2.0


def _ring_path(rings):
    """把一个多环要素拼成带洞的 Path。

    MVT 的面要素 rings[0] 是外环、其余是洞（湖中岛、建筑内院）。
    直接每环独立填充会把岛一起涂掉，所以按 nonzero 规则把洞反向绕，
    matplotlib 就会真的挖空。
    """
    from matplotlib.path import Path
    verts, codes = [], []
    for idx, ring in enumerate(rings):
        if len(ring) < 3:
            continue
        r = list(ring)
        if r[0] != r[-1]:
            r.append(r[0])
        if len(r) < 4:
            continue
        want_ccw = (idx == 0)
        if (_signed_area(r) > 0) != want_ccw:
            r = r[::-1]
        verts.extend(r)
        codes.append(Path.MOVETO)
        codes.extend([Path.LINETO] * (len(r) - 2))
        codes.append(Path.CLOSEPOLY)
    if not verts:
        return None
    return Path(verts, codes)


def _poly_patches(rings_list, facecolor, edgecolor="none", linewidth=0.0,
                  zorder=1, alpha=1.0, hatch=None, hatch_color=None):
    """带洞的多面绘制。数量不大时用（水面、绿地、场地）。

    给了 hatch 时，edgecolor 只用来给斜纹着色、不画边框
    （matplotlib 的 hatch 颜色跟随 edgecolor）。
    """
    from matplotlib.patches import PathPatch
    patches = []
    for rings in rings_list:
        path = _ring_path(rings)
        if path is None:
            continue
        ec = (hatch_color or edgecolor) if hatch else edgecolor
        lw = 0.0 if hatch else linewidth
        patches.append(PathPatch(path, facecolor=facecolor,
                                 edgecolor=ec, linewidth=lw,
                                 hatch=hatch, zorder=zorder, alpha=alpha))
    return patches


def _add_patches(ax, patches, artists):
    for patch in patches:
        ax.add_patch(patch)
        artists.append(patch)


def _blend(color, theme, alpha):
    """把半透明色预混到纸面，得到等价的不透明色。

    MVT 瓦片带缓冲，跨越瓦片边界的多边形会被相邻两片各画一次。半透明填充
    在重叠带里叠加两次（0.55 → 0.80），就会沿瓦片边界显出一道浅色接缝。
    预混成不透明色后重复绘制不再改变颜色，接缝随之消失。
    """
    c = np.array(to_rgb(color))
    bg = np.array(to_rgb(theme["bg"]))
    return tuple(c * alpha + bg * (1 - alpha))


def _tone(color, theme, amount):
    """把颜色朝墨色/纸色方向推一档。

    主题里的 building / green / urban 是按「几乎不显示」调的，
    block 风格要让它们真正看得见，又不想给 12 套主题各写一份深色值，
    所以按比例向墨色混合，深色主题自动变亮、浅色主题自动变深。
    """
    c = np.array(to_rgb(color))
    ink = np.array(to_rgb(theme["text"]))
    bg = np.array(to_rgb(theme["bg"]))
    dark = float(np.mean(c)) > 0.55          # 浅底主题：向墨色压深
    target = ink if dark else bg
    return tuple(c * (1 - amount) + target * amount)


# 主题没定义某类地块颜色时的回落链
_LAND_FALLBACK = {"wood": "green", "farm": "green",
                  "barren": "site", "glacier": "bg"}


def _land_color(theme, kind):
    """取地块颜色；主题没配这一类就回落到相近类别。"""
    if theme.get(kind):
        return theme[kind]
    return theme.get(_LAND_FALLBACK.get(kind, "green"), theme["green"])


def _stable_hash(s):
    """稳定哈希（内置 hash 对字符串随机化，跨进程不可复现）。

    FNV-1a 加 murmur3 终混，保证取模到 16/32/40 这类非质数时也均匀；
    只乘 31 的旧写法在 mod 32 时等于字符码交替和，会让色板明显偏色。
    """
    h = 2166136261
    for ch in s:
        h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    h ^= h >> 16
    h = (h * 0x7FEB352D) & 0xFFFFFFFF
    h ^= h >> 15
    h = (h * 0x846CA68B) & 0xFFFFFFFF
    h ^= h >> 16
    return h


def _label_free(free):
    """四邻接连通域标记，返回 (labels, 区块数, 游程信息)；0 保留给道路。

    逐行提取游程（run），相邻两行游程有 x 重叠就并查集合并。
    纯 numpy 实现，避免给技能引入 scipy 依赖。
    """
    H, W = free.shape
    padded = np.zeros((H, W + 2), dtype=np.int8)
    padded[:, 1:-1] = free
    diff = np.diff(padded, axis=1)

    starts_list, ends_list, rows_list = [], [], []
    for y in range(H):
        s = np.flatnonzero(diff[y] == 1)
        starts_list.append(s)
        ends_list.append(np.flatnonzero(diff[y] == -1))
        rows_list.append(np.full(s.size, y, np.int32))

    starts = np.concatenate(starts_list).astype(np.int32)
    ends = np.concatenate(ends_list).astype(np.int32)
    rowno = np.concatenate(rows_list)
    if starts.size == 0:
        return np.zeros((H, W), np.int32), 0, None
    counts = np.array([a.size for a in starts_list], dtype=np.int64)
    offsets = np.concatenate(([0], np.cumsum(counts)))

    n = starts.size
    parent = np.arange(n, dtype=np.int32)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for y in range(H - 1):
        i, i_end = offsets[y], offsets[y + 1]
        j, j_end = offsets[y + 1], offsets[y + 2]
        while i < i_end and j < j_end:
            if starts[i] < ends[j] and starts[j] < ends[i]:
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[rj] = ri
            if ends[i] < ends[j]:
                i += 1
            else:
                j += 1

    roots = np.array([find(i) for i in range(n)], dtype=np.int32)
    uniq, inv = np.unique(roots, return_inverse=True)
    run_label = (inv + 1).astype(np.int32)
    ncomp = int(uniq.size)

    labels = np.zeros((H, W), dtype=np.int32)
    for i in range(n):
        labels[rowno[i], starts[i]:ends[i]] = run_label[i]
    return labels, ncomp, (run_label, starts, ends, rowno)


def _street_fill_rgb(scene, theme, layout, view):
    """按路网围合的街区填色：先把道路栅格化成墙，再给每个封闭区块上色。

    这样填的是「街区/园区/公园」这一级围栏，而不是逐栋建筑；道路本身
    留白，最后再画一遍路网压在上面。返回 (rgb, extent) 供 imshow 使用。
    """
    from PIL import Image, ImageDraw

    x0, x1, y0, y1 = view
    dpi = layout.dpi
    W = max(64, int(round(layout.fig_w * dpi)))
    H = max(64, int(round(layout.map_h * dpi)))

    mask = Image.new("L", (W, H), 0)
    pen = ImageDraw.Draw(mask)
    fill_kinds = set(theme.get("street_fill_kinds") or (
        "motorway", "trunk", "primary", "secondary", "tertiary", "residential"))
    mpp = layout.meters_per_point()
    scale = theme.get("road_scale", 1.0) * layout.road_boost
    road_scale = (theme.get("block_road_scale", 0.52)
                  if layout.style == "block" else 1.0)
    px_per_pt = dpi / 72.0
    dx = x1 - x0
    dy = y1 - y0
    for kind, pts in scene.roads:
        if kind not in fill_kinds or len(pts) < 2:
            continue
        lw = max(layout.min_lw, ROAD_WIDTH_M.get(kind, 8) * scale / mpp)
        wpx = max(1, int(round(lw * road_scale * px_per_pt + 0.7)))
        xy = [((mx - x0) / dx * W, (1.0 - (my - y0) / dy) * H)
              for mx, my in pts]
        pen.line(xy, fill=255, width=wpx, joint="curve")

    free = np.asarray(mask) == 0
    labels, ncomp, runs = _label_free(free)
    run_label, starts, ends, rowno = runs if runs else (None,) * 4

    # 街区取色：小街区整块一个颜色，跟路网走；远郊/公园这类巨型街区
    # 再按网格细分，避免一个巨大色块吃掉整片画面。
    grid = float(theme.get("street_fill_grid_m") or 700)
    cmap = theme.get("land_cmap") or theme.get("building_cmap") or [theme["building"]]
    palette = np.array([tuple(int(round(v * 255)) for v in to_rgb(c))
                        for c in cmap], dtype=np.uint8)
    ncol = len(palette)

    rgb = np.empty((H, W, 3), dtype=np.uint8)
    rgb[:] = tuple(int(round(v * 255)) for v in to_rgb(theme["bg"]))

    if ncomp:
        minx = np.full(ncomp + 1, W, np.int32)
        maxx = np.full(ncomp + 1, -1, np.int32)
        miny = np.full(ncomp + 1, H, np.int32)
        maxy = np.full(ncomp + 1, -1, np.int32)
        np.minimum.at(minx, run_label, starts)
        np.maximum.at(maxx, run_label, ends - 1)
        np.minimum.at(miny, run_label, rowno)
        np.maximum.at(maxy, run_label, rowno)

        lut = np.empty((ncomp + 1, 3), dtype=np.uint8)
        lut[0] = tuple(int(round(v * 255)) for v in to_rgb(theme["bg"]))
        for i in range(1, ncomp + 1):
            cx = x0 + (minx[i] + maxx[i] + 1) * 0.5 / W * dx
            cy = y0 + (miny[i] + maxy[i] + 1) * 0.5 / H * dy
            key = "%d,%d" % (int(cx // grid), int(cy // grid))
            lut[i] = palette[_stable_hash(key) % ncol]
        rgb = lut[labels]

    # 掩膜的 row 0 在画面顶部，imshow 用 origin="lower"，翻转一次
    return rgb[::-1], [x0, x1, y0, y1]


def _building_colors(scene, theme):
    """建筑填充色，按轮廓顺序展开。

    主题给了 building_cmap 就按要素 id 哈希取色——同一栋楼颜色稳定、
    不同楼在 cmap 里轮转，整片街区才有层次。
    一栋建筑可能有多个环，颜色要按环展开，否则和 PolyCollection 的顶点数对不上。
    """
    fallback = _tone(theme["building"], theme, theme.get("tone_building", 0.26))
    cmap = theme.get("building_cmap")
    ids = getattr(scene, "building_ids", None)
    if not cmap or not ids or len(ids) != len(scene.buildings):
        return fallback
    colors = []
    n = len(cmap)
    grid = theme.get("building_grid_m")
    skip = float(theme.get("building_skip") or 0)
    for i, rings in enumerate(scene.buildings):
        if grid:
            # 按建筑质心所在网格取色，相邻建筑共享色块，避免逐栋噪点。
            ring = next((r for r in rings if len(r) >= 3), None)
            if ring:
                xs = [p[0] for p in ring]
                ys = [p[1] for p in ring]
                key = "%d,%d" % (int(sum(xs) / len(xs) // grid),
                                 int(sum(ys) / len(ys) // grid))
            else:
                key = str(ids[i])
        else:
            key = str(ids[i])
        if skip and (_stable_hash("skip" + key) % 1000) < int(skip * 1000):
            color = theme["bg"]
        else:
            color = cmap[_stable_hash(key) % n]
        for ring in rings:
            if len(ring) >= 3:
                colors.append(color)
    return colors or fallback


def _clip_to_circle(artists, cx, cy, radius, ax):
    circle = Circle((cx, cy), radius, transform=ax.transData, facecolor="none")
    for art in artists:
        art.set_clip_path(circle)


def _fade_band(ax, view, color, top=True, strength=0.88, zorder=9,
               height_ratio=0.34):
    """底部向背景色渐隐，参数对齐常见地图海报的底部文字遮罩。

    色标（从底部算起）：1.0 → 0.58 → 0.26 → 0.08 → 0，
    头 12% 就掉到一半以下，往上几乎透明，只留最底下一小段压住文字。
    """
    x0, x1, y0, y1 = view
    h = (y1 - y0) * height_ratio
    rgba = np.zeros((256, 1, 4))
    rgba[:, :, 0:3] = to_rgb(color)
    # ramp[0] = 最实（strength），ramp[255] = 全透明
    t = np.linspace(0, 1, 256)
    stops_t = [0.0, 0.12, 0.30, 0.55, 1.0]
    stops_a = [1.0, 0.58, 0.26, 0.08, 0.0]
    ramp = np.interp(t, stops_t, stops_a) * strength

    # 数组第 0 行画在 extent 的下边、第 255 行画在上边（origin="lower"）。
    # 底部带：下边最实 → 直接用 ramp；顶部带：上边最实 → 反过来。
    if top:
        rgba[:, :, 3] = ramp[::-1][:, None]
        extent = [x0, x1, y1 - h, y1]
    else:
        rgba[:, :, 3] = ramp[:, None]
        extent = [x0, x1, y0, y0 + h]
    ax.imshow(rgba, extent=extent, origin="lower", aspect="auto",
              interpolation="bilinear", zorder=zorder)


def _overlay_fade(fig, theme, layout, strength=1.0):
    """bleed 版式专用：整页大小的渐变遮罩，地图从文字区往上渐隐。

    和 _fade_band() 的区别：_fade_band 画在地图 ax 的数据坐标里，
    到 ax 下边缘就截断了，所以文字区只能另起一块纯色底（就是那张「卡片」）。
    这里改成 figure 级 ax，坐标 0–1，渐变从页面最底部（不透明）连续过渡到
    文字区上方（全透明），地图始终铺到纸边。
    """
    color = theme.get("fade") or theme["bg"]
    # 渐变高度：盖住文字区，再往上多留一截，让文字不压在密集路网上。
    # 圆形版式不能越界——渐变一旦爬过圆的底弧，那条描边就被洗没了。
    if layout.shape == "circle":
        _, cy, r_in = layout.circle_geom()
        h = max(layout.text_ratio + 0.01, cy - r_in / layout.fig_h - 0.01)
    else:
        h = layout.text_ratio + 0.16
    h = min(1.0, h)

    # zorder 必须低于版式文字（fig.text 默认 3），否则渐变会把标题盖掉。
    # 只要高于地图 ax（0）就能压住路网。
    gax = fig.add_axes([0, 0, 1, 1], zorder=2)
    gax.set_axis_off()
    gax.patch.set_alpha(0.0)
    gax.set_xlim(0, 1)
    gax.set_ylim(0, 1)

    rgba = np.zeros((256, 1, 4))
    rgba[:, :, 0:3] = to_rgb(color)
    # 色标（从底往上）：底部完全压住地图 → 到文字区顶端基本消失
    t = np.linspace(0, 1, 256)
    stops_t = [0.0, 0.42, 0.68, 0.86, 1.0]
    stops_a = [1.0, 0.94, 0.62, 0.22, 0.0]
    rgba[:, :, 3] = (np.interp(t, stops_t, stops_a) * strength)[:, None]

    gax.imshow(rgba, extent=[0, 1, 0, h], origin="lower", aspect="auto",
               interpolation="bilinear", zorder=1)
    return gax


# ------------------------------------------------------------------ 主渲染
def render(scene, theme, layout, center, out_path,
           title="", subtitle="", note="", coords_text="",
           places_limit=6, extra_labels=()):
    """渲染并保存。center 为 (lng, lat)，返回输出路径。"""
    fonts.register()
    cn_font = fonts.find_cn_font()

    fig = plt.figure(figsize=(layout.fig_w, layout.fig_h), dpi=layout.dpi)
    fig.patch.set_facecolor(theme["bg"])

    if layout.bleed or not layout.text_ratio:
        # 满幅：地图铺满整页，文字后面只有渐变遮罩，没有独立色块
        ax = fig.add_axes([0, 0, 1, 1])
    else:
        ax = fig.add_axes([0, layout.text_ratio, 1, 1 - layout.text_ratio])
    ax.set_facecolor(theme["bg"])
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)

    cx, cy = center
    view = layout.view(cx, cy)
    ax.set_xlim(view[0], view[1])
    ax.set_ylim(view[2], view[3])
    ax.set_aspect("equal")

    mpp = layout.meters_per_point()
    scale = theme.get("road_scale", 1.0) * layout.road_boost
    artists = []

    # ---------------- 地块
    if layout.style == "block":
        if theme.get("street_fill"):
            # 街区填色：路网围合的每一块区域取一个颜色，建筑和空地一起填满。
            rgb, extent = _street_fill_rgb(scene, theme, layout, view)
            artists.append(ax.imshow(
                rgb, extent=extent, origin="lower", aspect="auto",
                interpolation="nearest", zorder=0.75))
        else:
            # 地块按类别分层画，顺序即压盖关系。
            # 主题没给某类颜色时回落到相近类别，避免 KeyError。
            for kind, amt, z in LAND_DRAW_ORDER:
                rings = [r for k, r in scene.land if k == kind]
                if not rings:
                    continue
                base = _land_color(theme, kind)
                hatch = theme.get("hatch_" + kind) if kind in ("green", "wood") else None
                _add_patches(ax, _poly_patches(
                    rings, _tone(base, theme, amt), zorder=z,
                    hatch=hatch,
                    hatch_color=_tone(base, theme, -0.22) if hatch else None), artists)
            if scene.sites:
                _add_patches(ax, _poly_patches(
                    [rings for _, rings in scene.sites],
                    _tone(theme["site"], theme, 0.14), zorder=1.45), artists)
    else:
        # poster 风格：地块几乎不可见，只给水面和绿地一点底色暗示
        green = [rings for kind, rings in scene.land
                 if kind in ("green", "wood")]
        _add_patches(ax, _poly_patches(
            green, _blend(theme["green"], theme, 0.55), zorder=1), artists)

    # ---------------- 水面
    _add_patches(ax, _poly_patches(
        [rings for _, rings in scene.water_polygons],
        theme["water"], zorder=2,
        hatch=theme.get("hatch_water"),
        hatch_color=theme.get("water_line")), artists)
    if scene.water_lines:
        segs = [pts for _, pts in scene.water_lines if len(pts) >= 2]
        if segs:
            artists.append(ax.add_collection(LineCollection(
                segs, colors=theme["water_line"],
                linewidths=max(0.4, 14 * scale / mpp), zorder=2.1,
                capstyle="round")))

    # ---------------- 建筑
    if layout.buildings and scene.buildings:
        verts = _polys(scene.buildings)
        if verts:
            facecolors = _building_colors(scene, theme)
            grow_pt = float(theme.get("building_grow_pt") or 0)
            if grow_pt > 0:
                # 同色外扩垫底：把相邻建筑和院落连成街区色块。
                artists.append(ax.add_collection(PolyCollection(
                    verts, facecolors=facecolors, edgecolors=facecolors,
                    linewidths=grow_pt, antialiased=False, zorder=2.9)))
            edge_lw = max(0.08, theme.get("building_edge_lw", 1.2) / mpp)
            artists.append(ax.add_collection(PolyCollection(
                verts, facecolors=facecolors,
                edgecolors=theme["building_edge"], linewidths=edge_lw,
                zorder=3)))

    # ---------------- 路网
    by_kind = {}
    for kind, pts in scene.roads:
        if len(pts) >= 2:
            by_kind.setdefault(kind, []).append(pts)

    for kind in ROAD_DRAW_ORDER:
        segs = by_kind.get(kind)
        if not segs:
            continue
        width_m = ROAD_WIDTH_M.get(kind, 8)
        lw = max(layout.min_lw, width_m * scale / mpp)
        color = theme.get("road_" + kind, theme["road_residential"])
        z = 4 + ROAD_DRAW_ORDER.index(kind) * 0.1
        if layout.style == "block":
            # 街区填色时只画围合街区的道路，service/path 会把色块切碎。
            if theme.get("street_fill"):
                keep = theme.get("street_fill_kinds")
                if keep and kind not in keep:
                    continue
            # 街区风格里建筑是主角：道路默认压细、颜色向纸面靠，只留骨架。
            # 需要更清晰的路网时用主题字段覆盖这两个系数。
            road_color = _tone(color, theme, theme.get("block_road_tone", 0.22))
            artists.append(ax.add_collection(LineCollection(
                segs, colors=road_color,
                linewidths=max(layout.min_lw,
                               lw * theme.get("block_road_scale", 0.52)),
                zorder=5 + ROAD_DRAW_ORDER.index(kind) * 0.1,
                capstyle="round", joinstyle="round")))
        else:
            artists.append(ax.add_collection(LineCollection(
                segs, colors=color, linewidths=lw, zorder=z,
                capstyle="round", joinstyle="round")))

    # ---------------- 地名
    if layout.labels and scene.places:
        _draw_places(ax, scene, theme, layout, view, cn_font, places_limit, artists)

    # ---------------- 底部渐变遮罩
    # bleed：整页级渐变，地图一路铺到纸边，文字压在渐变上；
    # 否则：只在底部压一层从下往上 1 → 0 的透明度渐变，顶部保持干净。
    if layout.fade:
        if layout.bleed:
            # 满幅版式必须有渐变，否则文字直接压在路网上。
            # 主题没配 fade（浅色主题普遍是 None）就回落到纸面底色。
            _overlay_fade(fig, theme, layout)
        elif theme.get("fade"):
            _fade_band(ax, view, theme["fade"], top=False, zorder=9)

    # ---------------- 裁切
    if layout.shape == "circle":
        gx, gy, r_in = layout.circle_geom()
        x0, x1, y0, y1 = view
        # 页面占比 → 数据坐标。垂直方向用 ax 实际覆盖的英寸数换算，
        # 这样 bleed（整页）和切文字区两种版式都能对上。
        y_ax = ((gy - layout.text_ratio) / (1 - layout.text_ratio)
                if (layout.text_ratio and not layout.bleed) else gy)
        cx_c = x0 + gx * (x1 - x0)
        cy_c = y0 + y_ax * (y1 - y0)
        r_c = r_in * (y1 - y0) / layout.map_h
        _clip_to_circle(artists, cx_c, cy_c, r_c, ax)
        ax.add_patch(Circle((cx_c, cy_c), r_c, facecolor="none",
                            edgecolor=theme["accent"], linewidth=1.2, zorder=20))

    # ---------------- 文字
    _draw_text(fig, theme, layout, title, subtitle, note, coords_text,
               scene, cn_font)

    fig.savefig(out_path, facecolor=theme["bg"], dpi=layout.dpi)
    plt.close(fig)
    return out_path


# ------------------------------------------------------------------ 地名
# 地名标注的级别权重。z14 的 place 层在城市里基本都是「XX街道」「XX社区」，
# 社区居委会太碎，一律不标；街道级是这一级视野里最合适的地名。
_KIND_RANK = {"city": 0, "town": 1, "borough": 2, "suburb": 3,
              "quarter": 4, "hamlet": 5, "village": 6,
              "neighbourhood": 7, "locality": 8, "island": 9}
_LABEL_MAX_RANK = 4


def _draw_places(ax, scene, theme, layout, view, cn_font, limit, artists):
    x0, x1, y0, y1 = view
    # 离边缘太近的标注会被裁掉一半，直接不画
    mx = (x1 - x0) * 0.07
    my = (y1 - y0) * 0.05
    inside = [(pop, name, kind, xy) for name, kind, xy, pop in scene.places
              if x0 + mx <= xy[0] <= x1 - mx and y0 + my <= xy[1] <= y1 - my]
    if not inside:
        return
    inside.sort(key=lambda t: (_KIND_RANK.get(t[2], 9), -(t[0] or 0), len(t[1])))
    # 先只取街道及以上；一个都没有（郊区/国外小镇）时再放宽到社区级
    primary = [t for t in inside if _KIND_RANK.get(t[2], 9) <= _LABEL_MAX_RANK]
    pool = primary if len(primary) >= 2 else inside

    size = max(6.5, layout.fig_w * 1.05)
    seen = set()
    drawn = 0
    for _pop, name, kind, (px, py) in pool:
        if name in seen:
            continue
        if drawn >= limit:
            break
        seen.add(name)
        rank = _KIND_RANK.get(kind, 9)
        fs = size * (1.28 if rank <= 1 else 1.08 if rank <= 3 else 0.92)
        txt = ax.text(px, py, name, fontproperties=fonts.props(fs),
                      color=theme["text"], ha="center", va="center",
                      zorder=12, alpha=0.94)
        txt.set_path_effects(_halo(theme["bg"]))
        artists.append(txt)
        drawn += 1


def _halo(color, width=2.2):
    from matplotlib import patheffects
    return [patheffects.withStroke(linewidth=width, foreground=color, alpha=0.85)]


# ------------------------------------------------------------------ 版式文字
def _draw_text(fig, theme, layout, title, subtitle, note, coords_text,
               scene, cn_font):
    if not layout.text_ratio:
        return
    bottom = layout.text_ratio + layout.text_lift
    x_center = 0.5
    text_color = theme["text"]
    dim = theme["text_dim"]

    # 用 figure 坐标摆位，避免受地图 ax 影响
    def put(y, text, size, color, weight="normal", spacing=0.0, alpha=1.0):
        if not text:
            return None
        fig.text(x_center, y, text, ha="center", va="center",
                 fontproperties=fonts.props(size * layout.text_scale, weight),
                 color=color, alpha=alpha, zorder=10)

    has_cjk_title = fonts.has_cjk(title)
    # 中文标题：不加字距；拉丁标题：拉宽字距更像画册
    disp_title = title if has_cjk_title else " ".join(title.upper())
    title_size = layout.fig_w * (3.1 if has_cjk_title else 2.7)

    y_title = bottom * 0.62
    put(y_title, disp_title, title_size, text_color, "medium")

    # 装饰线
    line_y = bottom * 0.47
    line_w = 0.11
    fig.add_artist(plt.Line2D([x_center - line_w, x_center + line_w],
                              [line_y, line_y], color=theme["accent"],
                              linewidth=0.9, transform=fig.transFigure,
                              alpha=0.85, zorder=10))

    sub_size = layout.fig_w * 1.05
    put(bottom * 0.36, subtitle, sub_size, dim)
    if coords_text:
        put(bottom * 0.26, coords_text, layout.fig_w * 0.78, dim, alpha=0.9)
    if note:
        put(bottom * 0.17, note, layout.fig_w * 0.72, dim, alpha=0.8)

    if layout.attribution:
        fig.text(0.985, 0.012 + layout.text_lift * 0.45,
                 "OpenStreetMap contributors · %s" % (scene.source or "OSM"),
                 ha="right", va="bottom",
                 fontproperties=fonts.props(layout.fig_w * 0.5), color=dim,
                 alpha=0.55, zorder=10)


# ------------------------------------------------------------------ 尺寸预设
SIZES = {
    # 名称: (宽英寸, 高英寸)
    "a4p": (8.27, 11.69),
    "a4l": (11.69, 8.27),
    "a3p": (11.69, 16.54),
    "a2p": (16.54, 23.39),
    "square": (8.0, 8.0),
    "phone": (3.6, 6.4),
    # 真机比例：300DPI 下分别输出 1179×2556（iPhone 19.5:9）与 1440×3200（Android 20:9）
    "phone19": (3.93, 8.52),
    "phone20": (4.8, 10.6667),
    "4k": (12.8, 7.2),
    "hd": (6.4, 3.6),
    "ig": (3.6, 3.6),
    "wechat": (3.0, 4.0),
}


def size_inches(name):
    key = (name or "a4p").lower()
    if key in SIZES:
        return SIZES[key]
    if "x" in key:
        a, b = key.split("x", 1)
        return float(a), float(b)
    raise KeyError("未知尺寸 %r，可选：%s 或 WxH（英寸）" % (name, ", ".join(SIZES)))