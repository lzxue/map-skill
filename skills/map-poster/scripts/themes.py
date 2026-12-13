#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""themes.py — 海报配色主题。

一套主题同时服务两种画法：
  poster  路网为主，地块只留极淡一层
  block   建筑为主，地块和建筑分色

字段含义：
  bg / text / text_dim     纸面底色、主文字、次要文字
  water / water_line       水面填充、河流线
  green / urban / site     绿地、城市地块、学校医院等场地
  building / building_edge 建筑填充与描边
  road_*                   各等级道路颜色（按等级从重到轻）
  road_scale               线宽整体系数（不同底色观感差异大，用它微调）
  fade                     上下渐变淡出的颜色，None 表示不做渐变
  accent                   装饰线/强调色

配色来源：Mapiful Streetmap 11 套，按官网缩略图取色近似；
另附 1 套彩色街区 blocks（多色建筑 + 白色路网，可选）。
"""

THEMES = {
    "mp_modern": {
        "label": "Modern", "family": "mpf",
        "bg": "#FAFAF7", "text": "#111111", "text_dim": "#8C8C88", "accent": "#111111",
        "water": "#F1F1ED", "water_line": "#D0D0CA",
        "green": "#F6F6F2", "urban": "#FAFAF7", "site": "#F2F2EE",
        "building": "#EFEFEB", "building_edge": "#FAFAF7",
        "road_motorway": "#111111", "road_trunk": "#1C1C1C", "road_primary": "#2E2E2E",
        "road_secondary": "#4A4A4A", "road_tertiary": "#6A6A6A",
        "road_residential": "#8A8A86", "road_service": "#A8A8A2",
        "road_path": "#C4C4BE", "road_rail": "#5A5A5A",
        "road_scale": 0.85, "fade": None,
    },
    "mp_asphalt": {
        "label": "Asphalt", "family": "mpf",
        "bg": "#1C2A33", "text": "#F2F6F7", "text_dim": "#8FA3AD", "accent": "#E8EEF0",
        "water": "#22323B", "water_line": "#3A4E58",
        "green": "#1F2E35", "urban": "#1A272F", "site": "#203039",
        "building": "#24343D", "building_edge": "#1C2A33",
        "road_motorway": "#F2F6F7", "road_trunk": "#DCE6E9", "road_primary": "#C2D0D5",
        "road_secondary": "#A3B6BD", "road_tertiary": "#85999F",
        "road_residential": "#6B7E85", "road_service": "#56686E",
        "road_path": "#41525A", "road_rail": "#9AB0B6",
        "road_scale": 0.9, "fade": None,
    },
    "mp_nautical": {
        "label": "Nautical", "family": "mpf",
        "bg": "#F4E7D3", "text": "#4A3728", "text_dim": "#8C735C", "accent": "#B35C3C",
        "water": "#A9D3C6", "water_line": "#7FB3A4",
        "green": "#E8E0BE", "urban": "#EFE3CD", "site": "#E6D7BE",
        "building": "#E2D1B4", "building_edge": "#F4E7D3",
        "road_motorway": "#9C4F32", "road_trunk": "#AD5C3B", "road_primary": "#BC6C46",
        "road_secondary": "#C97D55", "road_tertiary": "#D69267",
        "road_residential": "#E0A87F", "road_service": "#E8BE9C",
        "road_path": "#EFD2B8", "road_rail": "#B4735A",
        "road_scale": 0.95, "fade": None,
    },
    "mp_pantone": {
        "label": "Pantone", "family": "mpf",
        "bg": "#FFFFFF", "text": "#141414", "text_dim": "#8A8A8A", "accent": "#141414",
        "water": "#F4F4F4", "water_line": "#DDDDDD",
        "green": "#FAFAFA", "urban": "#FEFEFE", "site": "#F6F6F6",
        "building": "#F0F0F0", "building_edge": "#FFFFFF",
        "road_motorway": "#2A2A2A", "road_trunk": "#3A3A3A", "road_primary": "#4E4E4E",
        "road_secondary": "#666666", "road_tertiary": "#808080",
        "road_residential": "#9A9A9A", "road_service": "#B4B4B4",
        "road_path": "#CCCCCC", "road_rail": "#7A7A7A",
        "road_scale": 0.75, "fade": None,
    },
    "mp_ocean": {
        "label": "Ocean", "family": "mpf",
        "bg": "#F8FBFD", "text": "#1F3F55", "text_dim": "#7FA0B4", "accent": "#3E7C9F",
        "water": "#C7DFEE", "water_line": "#9EC4DA",
        "green": "#E6F0E8", "urban": "#F2F8FB", "site": "#E9F2F7",
        "building": "#EDF4F8", "building_edge": "#F8FBFD",
        "road_motorway": "#234F6A", "road_trunk": "#2F6280", "road_primary": "#3E7494",
        "road_secondary": "#5189A8", "road_tertiary": "#6CA0BC",
        "road_residential": "#8AB6CE", "road_service": "#A9CBDD",
        "road_path": "#C6DFEB", "road_rail": "#5C93B2",
        "road_scale": 0.95, "fade": None,
    },
    "mp_abstract": {
        "label": "Abstract", "family": "mpf",
        "bg": "#ECECE8", "text": "#141414", "text_dim": "#6E6E68", "accent": "#141414",
        "water": "#DADAD4", "water_line": "#B8B8B0",
        "green": "#E2E2DA", "urban": "#E8E8E2", "site": "#DEDED6",
        "building": "#D6D6CE", "building_edge": "#ECECE8",
        "road_motorway": "#0E0E0E", "road_trunk": "#171717", "road_primary": "#222222",
        "road_secondary": "#333333", "road_tertiary": "#4A4A45",
        "road_residential": "#666660", "road_service": "#85857E",
        "road_path": "#A5A59D", "road_rail": "#3A3A35",
        "road_scale": 1.15, "fade": None,
    },
    "mp_nara": {
        "label": "Nära", "family": "mpf",
        "bg": "#F4F1EB", "text": "#4C463C", "text_dim": "#948C7E", "accent": "#8A7A62",
        "water": "#E9E4D9", "water_line": "#D2CABA",
        "green": "#E7E6D8", "urban": "#F2EFE7", "site": "#EAE4D8",
        "building": "#E4DED1", "building_edge": "#F4F1EB",
        "road_motorway": "#6A6256", "road_trunk": "#776E61", "road_primary": "#857B6C",
        "road_secondary": "#948A7A", "road_tertiary": "#A59B8A",
        "road_residential": "#B6AC9A", "road_service": "#C7BEAD",
        "road_path": "#D8D0C1", "road_rail": "#8E8372",
        "road_scale": 0.8, "fade": None,
    },
    "mp_gaia": {
        "label": "Gaia", "family": "mpf",
        "bg": "#B4552F", "text": "#F8EDDC", "text_dim": "#E7CDB6", "accent": "#F8EDDC",
        "water": "#F6E9D5", "water_line": "#E0CBB0",
        "green": "#AC4F2B", "urban": "#B0522C", "site": "#A94C29",
        "building": "#A54A27", "building_edge": "#B4552F",
        "road_motorway": "#F3E3CB", "road_trunk": "#ECD8BD", "road_primary": "#E5CDAE",
        "road_secondary": "#DCC1A0", "road_tertiary": "#D2B491",
        "road_residential": "#C7A681", "road_service": "#BA9872",
        "road_path": "#AE8C66", "road_rail": "#D8BC99",
        "road_scale": 0.95, "fade": None,
    },
    "mp_playroom": {
        "label": "Playroom", "family": "mpf",
        "bg": "#D8EFE3", "text": "#B4597A", "text_dim": "#CE8AA1", "accent": "#B4597A",
        "water": "#BFE3D4", "water_line": "#9CCDB9",
        "green": "#CDE9D9", "urban": "#D6EEE1", "site": "#CFE9DB",
        "building": "#C4E2D2", "building_edge": "#D8EFE3",
        "road_motorway": "#D27793", "road_trunk": "#D8839D", "road_primary": "#DE8FA7",
        "road_secondary": "#E39BB1", "road_tertiary": "#E8A8BC",
        "road_residential": "#EDB6C7", "road_service": "#F1C5D2",
        "road_path": "#F6D5DE", "road_rail": "#D98FA4",
        "road_scale": 1.0, "fade": None,
    },
    "mp_sky": {
        "label": "Sky", "family": "mpf",
        "bg": "#DCE8F2", "text": "#2F5A78", "text_dim": "#6D93AB", "accent": "#2F5A78",
        "water": "#C9DCEA", "water_line": "#A8C6DA",
        "green": "#D6E6DE", "urban": "#DAE7F0", "site": "#D2E2EC",
        "building": "#C8DBE6", "building_edge": "#DCE8F2",
        "road_motorway": "#3F6785", "road_trunk": "#4A7594", "road_primary": "#5683A2",
        "road_secondary": "#6392B0", "road_tertiary": "#74A2BE",
        "road_residential": "#8AB4CC", "road_service": "#A2C6DA",
        "road_path": "#BDD8E7", "road_rail": "#5E8CAA",
        "road_scale": 0.95, "fade": None,
    },
    "mp_humble": {
        "label": "Humble", "family": "mpf",
        "bg": "#F6E8D6", "text": "#5A4636", "text_dim": "#9C8168", "accent": "#B9713F",
        "water": "#EFDCC4", "water_line": "#D8BE9E",
        "green": "#E9DCC0", "urban": "#F3E5D2", "site": "#EBD9C0",
        "building": "#E3CFB2", "building_edge": "#F6E8D6",
        "road_motorway": "#8A4A2A", "road_trunk": "#99552F", "road_primary": "#A86236",
        "road_secondary": "#B77040", "road_tertiary": "#C48051",
        "road_residential": "#D09264", "road_service": "#DCA67C",
        "road_path": "#E8BC96", "road_rail": "#A8653C",
        "road_scale": 0.95, "fade": None,
    },
    # 参考彩色街区海报：建筑按调色板轮转填色，路网留白，米色纸面。
    "blocks": {
        "label": "Blocks", "family": "block",
        "bg": "#FFFFFF", "text": "#3A3A3A", "text_dim": "#9C9487", "accent": "#3A3A3A",
        "water": "#CFE0E1", "water_line": "#9CBFC4",
        "green": "#E7DCC4", "urban": "#F0E7D6", "site": "#E9DCC3",
        "building": "#E0D3B9", "building_edge": "#F5EEE1",
        # 参考图主色：橙、深青、砖红、藏蓝；暖灰和浅橙只做少量过渡
        "building_cmap": [
            "#EE982A", "#EE982A", "#EE982A", "#EE982A", "#EE982A", "#EE982A",
            "#CF3E20", "#CF3E20", "#CF3E20", "#CF3E20", "#CF3E20", "#CF3E20",
            "#245C71", "#245C71", "#245C71", "#245C71", "#245C71", "#245C71",
            "#1C2C46", "#1C2C46", "#1C2C46", "#1C2C46", "#1C2C46",
            "#C66A50", "#C66A50", "#C66A50",
            "#5A7887", "#5A7887",
            "#856155", "#856155",
            "#8D8379",
            "#E3A060",
        ],
        "tone_building": 0.0, "building_edge_lw": 0.0,
        "building_grid_m": 2000, "building_grow_pt": 8.0, "building_skip": 0.0,
        "street_fill": True,
        "street_fill_kinds": ("motorway", "trunk", "primary", "secondary",
                              "tertiary", "residential", "service"),
        "street_fill_grid_m": 500,
        # 默认只画街区（公园/园区/建成区这一级），建筑层留作可选叠加
        "buildings": False,
        # 街区默认细线：路网是街区分隔而不是主体，配合 road_boost 0.6
        "min_lw": 0.14,
        "road_motorway": "#FFFFFF", "road_trunk": "#FFFFFF", "road_primary": "#FFFFFF",
        "road_secondary": "#FFFFFF", "road_tertiary": "#FFFFFF",
        "road_residential": "#FFFFFF", "road_service": "#FFFFFF",
        "road_path": "#FFFFFF", "road_rail": "#FFFFFF",
        "road_scale": 1.2, "fade": None,
        "block_road_tone": 0.0, "block_road_scale": 1.0,
    },
}

# ------------------------------------------------------------------ 彩色街区变体
# 11 套同规格的彩色街区主题：字段全部继承 blocks，只换底色、墨色、水系和
# 街区调色板。中国传统色按「主色 6 / 次色 4-5 / 过渡色 2-3 / 点睛 1-2」
# 的比例配权，避免某个颜色独大或整体发灰。


def _block_variant(label, cn, note, paper, ink, dim, water, water_line,
                   weighted, accent=None):
    """以 blocks 为模板生成一套彩色街区变体。"""
    t = dict(THEMES["blocks"])
    palette = []
    for color, w in weighted:
        palette.extend([color] * w)
    t.update({
        "label": label, "cn": cn, "note": note, "family": "block",
        "bg": paper, "text": ink, "text_dim": dim, "accent": accent or ink,
        "water": water, "water_line": water_line,
        # 街区模式整幅被填满，这几层只在边缘露出来，统一跟随纸色
        "green": paper, "urban": paper, "site": paper,
        "building": palette[-1], "building_edge": paper,
        "building_cmap": palette,
    })
    for field in ("road_motorway", "road_trunk", "road_primary",
                  "road_secondary", "road_tertiary", "road_residential",
                  "road_service", "road_path", "road_rail"):
        t[field] = paper
    return t


BLOCK_VARIANTS = [
    # key, label, 中文, 说明, 纸色, 墨色, 弱墨, 水色, 水线, 调色板(色, 权重), 点睛色
    ("blk_dansha", "Dansha", "丹砂", "朱砂、赭石、泥金，宣纸底",
     "#F8F2E6", "#3A2A22", "#A3917F", "#D5DEDE", "#A8BEC0", [
         ("#C33B2C", 6), ("#D9753E", 5), ("#9C4A2F", 4), ("#E0A46A", 2),
         ("#8C2F2A", 3), ("#C9A227", 2), ("#6B4A3A", 3), ("#E8D3B0", 1),
         ("#4A322A", 2), ("#55201A", 4)], "#C33B2C"),
    ("blk_qinglv", "Qinglv", "青绿", "石青、石绿、赭石，青绿山水",
     "#F8F2E6", "#22322F", "#8FA39B", "#D2DEDA", "#A2BAB4", [
         ("#2F6E8F", 6), ("#4E8A6B", 6), ("#1E4A63", 5), ("#7FA36B", 3),
         ("#A9714A", 3), ("#DCE7E3", 3), ("#2E3B38", 2), ("#D9B24A", 2),
         ("#6E8B93", 2)], "#2F6E8F"),
    ("blk_jilan", "Jilan", "霁蓝", "宝蓝、深靛、月白，雨后天青",
     "#FFFFFF", "#16233A", "#8FA0B4", "#C9D8E4", "#94AFC4", [
         ("#2C5F9E", 6), ("#1B3A63", 6), ("#7FA8C9", 5), ("#33455C", 4),
         ("#E3ECF2", 3), ("#9AA7B2", 3), ("#BFD4DE", 2), ("#14202E", 2),
         ("#A9764F", 1)], "#2C5F9E"),
    ("blk_qinghua", "Qinghua", "青花", "钴蓝、靛青、冰白，青花瓷",
     "#F3F7FA", "#14243A", "#8CA0B6", "#D3E2EE", "#9FBBD4", [
         ("#1F4E9C", 7), ("#2F6AAE", 6), ("#6C9AC9", 5), ("#16346B", 4),
         ("#EEF3F7", 3), ("#8FA6BE", 3), ("#C6D2DC", 2), ("#1B2A3A", 1),
         ("#A9C4D6", 1)], "#1F4E9C"),
    ("blk_yanzhi", "Yanzhi", "胭脂", "胭脂、绛紫、藕荷，浓淡相叠",
     "#F8F2E6", "#35202A", "#A98A96", "#DED2D8", "#B3A0A9", [
         ("#B23A5B", 6), ("#6E3B55", 5), ("#C08AA0", 4), ("#C9553F", 4),
         ("#8C2A3A", 3), ("#F0E4E8", 2), ("#E4BFCB", 2), ("#8A7684", 2),
         ("#2E2229", 2), ("#5E2233", 2)], "#B23A5B"),
    ("blk_ouhe", "Ouhe", "藕荷", "藕荷、青莲、月白，柔紫",
     "#FFFFFF", "#322838", "#A395AC", "#DCDCE6", "#ADAEC0", [
         ("#C9A7BC", 5), ("#7B5E86", 5), ("#E9EFF4", 2), ("#C25A4E", 3),
         ("#B9A8CB", 3), ("#DDBBC4", 2), ("#93A2AE", 2), ("#EFE3D9", 1),
         ("#2B2430", 2), ("#4E3559", 4), ("#A87F9A", 3)], "#7B5E86"),
    ("blk_songhua", "Songhua", "松花", "松花、竹青、苔绿，草木",
     "#F8F2E6", "#26301F", "#96A488", "#D2DCD2", "#A2B6A4", [
         ("#B9C86A", 6), ("#4E6E52", 5), ("#6E8B4E", 4), ("#D7DFAE", 2),
         ("#D9A441", 3), ("#9A6B45", 3), ("#EFEAD8", 1), ("#2E3B32", 4),
         ("#C7B370", 2), ("#8FA05A", 2)], "#6E8B4E"),
    ("blk_qiuxiang", "Qiuxiang", "秋香", "琥珀、秋香、缃色，秋收",
     "#F8F2E6", "#3A2A18", "#A89272", "#DCD7C4", "#B4AB90", [
         ("#C9821F", 6), ("#BFA054", 5), ("#E8C25A", 4), ("#8C4A2F", 4),
         ("#6B4A3A", 3), ("#F2E6CC", 3), ("#A8503C", 3), ("#A89070", 2),
         ("#2E2620", 2)], "#C9821F"),
    ("blk_dunhuang", "Dunhuang", "敦煌", "土红、石青、石绿，壁画",
     "#F8F2E6", "#33231C", "#A08A78", "#D2DCD9", "#A5B6B2", [
         ("#B5563A", 6), ("#2F6E8F", 5), ("#4E8A6B", 4), ("#D9A24A", 4),
         ("#6B4A3A", 4), ("#C4432F", 3), ("#EADFC5", 3), ("#7E8C7A", 2),
         ("#2A2420", 1)], "#B5563A"),
    ("blk_zhulacquer", "Zhulacquer", "朱漆", "朱红、漆黑、描金",
     "#F8F2E6", "#26181A", "#A08A86", "#D6D6D2", "#AAA9A2", [
         ("#B33A2B", 7), ("#241C1A", 5), ("#C9A227", 4), ("#8C4A32", 4),
         ("#7E2620", 3), ("#EFE3CD", 3), ("#9C7A3A", 2), ("#DCC08A", 2),
         ("#8A827A", 2)], "#B33A2B"),
    ("blk_moyun", "Moyun", "墨韵", "焦浓重淡清，水墨五色",
     "#F8F2E6", "#1E1E1E", "#8E8A84", "#D9D6CF", "#AFAAA1", [
         ("#262626", 6), ("#3F3F3F", 6), ("#5E5E5E", 4), ("#8A8A8A", 3),
         ("#B8B4AC", 3), ("#EDE8DE", 3), ("#6E6A64", 3), ("#1A1A1A", 2),
         ("#CDC8BE", 2)], "#3F3F3F"),
]

for (_key, _label, _cn, _note, _paper, _ink, _dim, _water, _wline,
     _pal, _accent) in BLOCK_VARIANTS:
    THEMES[_key] = _block_variant(
        _label, _cn, _note, _paper, _ink, _dim, _water, _wline, _pal, _accent)

DEFAULT_THEME = "mp_modern"


def get(name):
    """取主题；名字不存在时抛出带候选列表的错误。"""
    key = (name or DEFAULT_THEME).strip()
    if key in THEMES:
        return dict(THEMES[key], key=key)
    lowered = key.lower().replace("-", "_").replace(" ", "_")
    if lowered in THEMES:
        return dict(THEMES[lowered], key=lowered)
    for k, v in THEMES.items():
        if v.get("label") == key:
            return dict(v, key=k)
    raise KeyError("没有主题 %r，可选：%s" % (name, ", ".join(sorted(THEMES))))


def names():
    return sorted(THEMES)


def by_family(family):
    return [k for k, v in THEMES.items() if v.get("family") == family]


def apply_overrides(theme, paper=None, ink=None, accent=None, road=None, water=None):
    """命令行覆盖：--paper / --ink / --accent / --road / --water。"""
    t = dict(theme)
    if paper:
        t["bg"] = paper
        t["building_edge"] = paper
        t["fade"] = paper
    if ink:
        t["text"] = ink
        t["road_motorway"] = ink
    if accent:
        t["accent"] = accent
    if water:
        t["water"] = water
    if road:
        t["road_motorway"] = road
        t["road_trunk"] = road
        t["road_primary"] = road
        t["road_secondary"] = road
        t["road_tertiary"] = road
    return t