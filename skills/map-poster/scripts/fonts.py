#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fonts.py — 中文字体查找与注册。

海报要写中文城市名，matplotlib 默认字体没有中文字形，会变成方框。
这里按平台常见路径找一款可用的中文字体并注册给 matplotlib。

优先级：环境变量 MAP_POSTER_FONT > 阿里巴巴普惠体 > PingFang > 思源/Noto > 文泉驿
"""

import os

import matplotlib
from matplotlib import font_manager

_CANDIDATES = [
    # macOS（普惠体自带完整中文字形，观感也最适合海报）
    "/Library/Fonts/Alibaba-PuHuiTi-Medium.otf",
    "/Library/Fonts/Alibaba-PuHuiTi-Regular.otf",
    "/Library/Fonts/Alibaba-PuHuiTi-Bold.otf",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    # Linux
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/arphic/uming.ttc",
    # Windows
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
]

_CACHE = {"cn": None, "latin": None}


def find_cn_font():
    """返回可用的中文字体文件路径，找不到返回 None。"""
    if _CACHE["cn"] is not None:
        return _CACHE["cn"]
    env = os.environ.get("MAP_POSTER_FONT")
    paths = ([env] if env else []) + _CANDIDATES
    for path in paths:
        if path and os.path.exists(path):
            _CACHE["cn"] = path
            return path
    # 退一步：从已安装字体里按名字找
    for name in ("PingFang SC", "Noto Sans CJK SC", "Source Han Sans SC",
                 "Microsoft YaHei", "WenQuanYi Zen Hei", "Heiti SC"):
        try:
            found = font_manager.findfont(
                font_manager.FontProperties(family=name), fallback_to_default=False)
            if found and os.path.exists(found):
                _CACHE["cn"] = found
                return found
        except Exception:
            continue
    _CACHE["cn"] = ""
    return None


def register(font_path=None):
    """把中文字体加进 matplotlib 字体表，返回 FontProperties 用的 family 名。"""
    path = font_path or find_cn_font()
    if not path:
        return None
    try:
        prop = font_manager.FontProperties(fname=path)
        font_manager.fontManager.addfont(path) if path.lower().endswith(
            (".ttf", ".otf")) else None
        name = prop.get_name()
        families = list(matplotlib.rcParams.get("font.sans-serif", []))
        if name not in families:
            matplotlib.rcParams["font.sans-serif"] = [name] + families
        matplotlib.rcParams["axes.unicode_minus"] = False
        return name
    except Exception:
        return None


def props(size, weight="normal", path=None):
    """拿到指定字号的 FontProperties（中文可用）。"""
    from matplotlib.font_manager import FontProperties
    p = path or find_cn_font()
    if p:
        return FontProperties(fname=p, size=size, weight=weight)
    return FontProperties(size=size, weight=weight)


def has_cjk(text):
    return any("\u4e00" <= ch <= "\u9fff" for ch in text or "")