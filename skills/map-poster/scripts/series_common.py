#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""series_common.py — 系列生产脚本共用的清单、主题与画幅工具。

被 build_series.py / make_series_sheets.py / make_series_readmes.py 引用。
只依赖标准库；字体查找会在需要时用 matplotlib 自带的 DejaVu 兜底。
"""

import json
import os
import sys

# 系列默认渲染参数；清单的 params 和命令行都能覆盖。
DEFAULT_DPI = 508
DEFAULT_PARAMS = {
    "style": "poster",
    "zoom": 13,
    "text_ratio": 0.18,
    "text_scale": 1.15,
    "road_boost": 1.15,
    "min_lw": 0.34,
    "buildings": "off",
}

# Mapiful 官网 Streetmap 11 套。清单里可用 "themes" 覆盖。
DEFAULT_THEMES = [
    "mp_modern", "mp_asphalt", "mp_nautical", "mp_pantone", "mp_ocean",
    "mp_abstract", "mp_nara", "mp_gaia", "mp_playroom", "mp_sky", "mp_humble",
]

# key -> (英文名, 中文名, 一句话观感)
THEME_INFO = {
    "mp_modern": ("Modern", "现代", "白底黑线，最百搭"),
    "mp_asphalt": ("Asphalt", "沥青", "深蓝黑底 + 浅灰路网"),
    "mp_nautical": ("Nautical", "海图", "奶油陆地 + 青绿水面 + 陶土路"),
    "mp_pantone": ("Pantone", "潘通", "纯白底，均匀细灰线"),
    "mp_ocean": ("Ocean", "海洋", "浅蓝水面 + 白陆地 + 蓝路网"),
    "mp_abstract": ("Abstract", "抽象", "灰阶地块 + 粗黑主干"),
    "mp_nara": ("Nära", "奈拉", "暖白底，极细灰路网"),
    "mp_gaia": ("Gaia", "盖亚", "锈红陆地 + 奶油水面"),
    "mp_playroom": ("Playroom", "游戏室", "薄荷绿底 + 粉色路网"),
    "mp_sky": ("Sky", "天空", "浅天蓝底 + 蓝色路网"),
    "mp_humble": ("Humble", "质朴", "暖沙底 + 锈橙路网"),
    "blocks": ("Blocks", "彩块", "多色建筑 + 白色路网"),
}

# 没有清单 note 时的默认副标题
SUBTITLE_NOTE = {
    "wgs84": "直接使用 WGS-84 坐标，不做 GCJ-02 偏移。",
    "gcj02": "取景中心以 GCJ-02 给出，渲染前自动转 WGS-84。",
    "bd09": "取景中心以 BD-09 给出，渲染前自动转 WGS-84。",
}


def load_manifest(path):
    """读取城市清单，返回 (meta, rows)。

    支持两种写法：
    1. 纯数组 ``[{...}, ...]``
    2. 对象 ``{"series": {...}, "cities": [...]}``；数组键也接受 rows / items。
    每行至少要有 key、lng、lat、radius_km（或 radius_m）。
    """
    path = os.path.abspath(path)
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        rows = data.get("cities") or data.get("rows") or data.get("items")
        if rows is None:
            raise SystemExit("清单里没有 cities / rows / items 数组：%s" % path)
        meta = data
    else:
        rows, meta = data, {}
    if not isinstance(rows, list) or not rows:
        raise SystemExit("清单为空：%s" % path)

    out = []
    for i, raw in enumerate(rows):
        if not isinstance(raw, dict):
            raise SystemExit("第 %d 条不是对象：%s" % (i + 1, path))
        r = dict(raw)
        r["key"] = str(r.get("key") or r.get("slug") or "city%02d" % (i + 1))
        lng = _first(r, "focus_lng", "center_lng", "lng", "lon")
        lat = _first(r, "focus_lat", "center_lat", "lat")
        if lng is None or lat is None:
            raise SystemExit("第 %d 条缺少经纬度：%s" % (i + 1, r["key"]))
        r["_lng0"] = float(_first(r, "lng", "lon", "center_lng", default=lng))
        r["_lat0"] = float(_first(r, "lat", "center_lat", default=lat))
        r["focus_lng"] = float(lng)
        r["focus_lat"] = float(lat)
        r["en"] = str(r.get("en") or r.get("title") or r["key"].upper())
        r["cn"] = str(r.get("cn") or r.get("name") or r["en"])
        r["country"] = str(r.get("country") or r.get("subtitle") or "")
        r["orientation"] = str(r.get("orientation") or "portrait").lower()
        if r["orientation"] not in ("portrait", "landscape"):
            raise SystemExit("orientation 只能是 portrait / landscape：%s" % r["key"])
        if r.get("radius_km") is None:
            if r.get("radius_m") is None:
                raise SystemExit("缺少 radius_km / radius_m：%s" % r["key"])
            r["radius_km"] = float(r["radius_m"]) / 1000.0
        r["radius_km"] = float(r["radius_km"])
        r["coord"] = str(r.get("coord") or meta.get("coord") or "wgs84").lower()
        out.append(r)
    return meta, out


def _first(row, *keys, **kw):
    for k in keys:
        if row.get(k) is not None:
            return row[k]
    return kw.get("default")


def series_dir(meta, manifest_path, override=None):
    """输出目录：--out > meta.out > meta.root > 清单所在目录。"""
    if override:
        return os.path.abspath(override)
    rel = meta.get("out") or meta.get("root")
    base = os.path.dirname(os.path.abspath(manifest_path))
    return os.path.abspath(os.path.join(base, rel)) if rel else base


def _theme_library():
    """读取技能主题库，用于补全主题显示名。失败时返回空表。"""
    try:
        import themes as _t
        return _t.THEMES
    except Exception:  # noqa: BLE001
        return {}


def theme_specs(meta, override=None):
    """把清单里的 themes 统一成 [{key,label,cn,note}]。

    themes 可以是字符串数组，也可以是对象数组（key/label/cn/note）。
    meta.theme_info 可按 key 覆盖 label / cn / note。
    """
    raw = override or meta.get("themes") or DEFAULT_THEMES
    if isinstance(raw, str):
        raw = [s.strip() for s in raw.split(",") if s.strip()]
    custom = meta.get("theme_info") or {}
    specs = []
    for item in raw:
        if isinstance(item, str):
            key = item
            extra = {}
        else:
            key = item.get("key") or item.get("theme")
            extra = item
        if not key:
            continue
        label, cn, note = THEME_INFO.get(key, ("", "", ""))
        if not label:
            label = (_theme_library().get(key) or {}).get("label") or key
        merged = dict(extra)
        merged["key"] = key
        merged["label"] = extra.get("label") or label
        merged["cn"] = extra.get("cn") or cn
        merged["note"] = extra.get("note") or note
        info = custom.get(key) or {}
        for f in ("label", "cn", "note"):
            if info.get(f):
                merged[f] = info[f]
        specs.append(merged)
    return specs


def is_landscape(row):
    return row.get("orientation") == "landscape"


def page_cm(row, meta):
    """返回 (宽 cm, 高 cm)，按横竖版自动交换默认的 50 × 70。"""
    base_w = float(meta.get("width_cm", 50))
    base_h = float(meta.get("height_cm", 70))
    if row.get("width_cm") is not None and row.get("height_cm") is not None:
        return float(row["width_cm"]), float(row["height_cm"])
    return (base_h, base_w) if is_landscape(row) else (base_w, base_h)


def size_token(row, meta):
    w, h = page_cm(row, meta)
    return "%gx%gcm" % (w, h)


def inches(row, meta):
    w, h = page_cm(row, meta)
    return w / 2.54, h / 2.54


def pixels(row, meta, dpi):
    w, h = inches(row, meta)
    return int(round(w * dpi)), int(round(h * dpi))


def text_ratio(meta, row=None):
    params = dict(meta.get("params") or {})
    if row and row.get("params"):
        params.update(row["params"])
    return float(params.get("text_ratio", meta.get("text_ratio", 0.18)))


def view_km(row, meta):
    """按画幅与文字区反推可视范围（km）。"""
    r = row["radius_km"]
    w, h = page_cm(row, meta)
    tr = text_ratio(meta, row)
    map_aspect = w / (h * (1.0 - tr))
    return 2.0 * r, 2.0 * r / map_aspect


def radius_token(km):
    return ("%.1f" % km).rstrip("0").rstrip(".")


def poster_name(row, theme, meta, ext="jpg"):
    return "%s_%skm_%s_%s.%s" % (
        row["key"], radius_token(row["radius_km"]), size_token(row, meta), theme, ext)


def poster_path(out_dir, row, theme, meta, ext="jpg"):
    return os.path.join(out_dir, row["key"], poster_name(row, theme, meta, ext))


def fmt(v):
    return ("%.1f" % float(v)).rstrip("0").rstrip(".")


def font_path(explicit=None):
    """按 --font / MAP_POSTER_FONT / 平台字体 / matplotlib DejaVu 顺序找字体。"""
    cands = [
        explicit,
        os.environ.get("MAP_POSTER_FONT"),
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/msyh.ttc",
    ]
    for p in cands:
        if p and os.path.exists(p):
            return p
    try:
        from matplotlib import font_manager
        return font_manager.findfont("DejaVu Sans")
    except Exception:  # noqa: BLE001
        return None


_FONT = {}


def load_font(size, explicit=None):
    from PIL import ImageFont
    path = font_path(explicit)
    key = (path, size)
    if key not in _FONT:
        _FONT[key] = ImageFont.truetype(path, size) if path else ImageFont.load_default()
    return _FONT[key]


def require_pillow():
    try:
        from PIL import Image  # noqa: F401
    except ImportError:
        raise SystemExit("系列总览需要 Pillow：python3 -m pip install pillow")


def eprint(*args):
    print(*args, file=sys.stderr)