#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""source.py — 把两种瓦片 schema 归一化成同一套「场景模型」。

Shortbread（VersaTiles）与 OpenMapTiles（OpenFreeMap）的层名、属性名都不同，
渲染层不该关心这些差异，所以这里统一成：

  Scene.roads          [(kind, [(x, y), ...])]        道路中心线，米坐标
  Scene.water_polygons [(kind, [ring, ...])]          水面（含洞）
  Scene.water_lines    [(kind, [(x, y), ...])]        河流/运河中心线
  Scene.land           [(kind, [ring, ...])]          地块：绿地 / 居住 / 商业 ...
  Scene.sites          [(kind, [ring, ...])]          学校、医院、停车场等场地
  Scene.buildings      [[ring, ...]]                  建筑轮廓
  Scene.places         [(name, kind, (x, y))]         城市/街区名标注点
  Scene.street_labels  [(name, kind, [(x, y), ...])]  路名（沿线排字用）
  Scene.bbox           米坐标 (w, s, e, n)

kind 已归一化成渲染层认得的取值，见 ROAD_KINDS / GREEN_KINDS / URBAN_KINDS。
"""

import geo

# ------------------------------------------------------------------ 归一化表
ROAD_ALIAS = {
    "motorway": "motorway", "motorway_link": "motorway", "expressway": "motorway",
    "trunk": "trunk", "trunk_link": "trunk",
    "primary": "primary", "primary_link": "primary",
    "secondary": "secondary", "secondary_link": "secondary",
    "tertiary": "tertiary", "tertiary_link": "tertiary",
    "residential": "residential", "living_street": "residential",
    "unclassified": "residential", "road": "residential", "minor": "residential",
    "service": "service", "track": "service", "busway": "service",
    "pedestrian": "path", "footway": "path", "path": "path", "cycleway": "path",
    "steps": "path", "bridleway": "path", "corridor": "path",
    "rail": "rail", "railway": "rail", "subway": "rail", "tram": "rail",
    "light_rail": "rail", "narrow_gauge": "rail", "monorail": "rail",
    "transit": "rail",
    # Protomaps 的 pmap:kind 三级（kind_detail 缺失时兜底）。
    # dituhui-map-creator 就是按这三级配线宽的。
    "major_road": "primary", "medium_road": "secondary", "minor_road": "residential",
}

ROAD_ORDER = ["rail", "path", "service", "residential", "tertiary",
              "secondary", "primary", "trunk", "motorway"]

# 地块细分：对齐 dituhui-map-creator 的 STREET_SETTINGS / landcover 分类，
# 不同类别给不同底色，画面才有层次（只有一个 green 会糊成一片）。
WOOD_KINDS = {
    "forest", "wood", "nature_reserve", "national_park", "tree_row",
    "protected_area",
}
GREEN_KINDS = {
    "grass", "grassland", "meadow", "scrub", "heath", "wetland", "park",
    "garden", "recreation_ground", "zoo", "playground", "village_green",
    "dog_park", "orchard", "vineyard", "allotments", "pitch", "golf_course",
    "cemetery", "greenfield", "flowerbed", "common", "garden:botanical",
}
FARM_KINDS = {
    "farmland", "farm", "farmyard", "plant_nursery", "greenhouse_horticulture",
}
BARREN_KINDS = {
    "sand", "beach", "bare_rock", "scree", "desert", "dune", "shingle",
}
GLACIER_KINDS = {"glacier", "ice", "ice_shelf"}

# 18 种 urban landuse（对齐 dituhui 的 STREET_SETTINGS.urban）
URBAN_KINDS = {
    "residential", "neighbourhood", "commercial", "retail", "industrial",
    "railway", "construction", "quarry", "landfill", "brownfield", "garages",
    "military", "port", "harbour", "parking",
    # dituhui 额外收录的设施类地块，画出来能填掉大片空白
    "aerodrome", "attraction", "cafe", "grocery", "hospital", "hotel",
    "kindergarten", "library", "marina", "post_office", "school", "stadium",
    "supermarket", "townhall", "university", "pedestrian", "plaza", "square",
}

SITE_KINDS = {
    "school", "university", "college", "kindergarten", "hospital", "clinic",
    "parking", "construction", "cemetery", "stadium", "pitch",
}


def _norm_road(kind):
    return ROAD_ALIAS.get(kind or "", None)


def _norm_land(kind, subclass=None):
    """地块类型归一化。

    输出 wood / green / farm / barren / glacier / urban / site 七类，
    顺序即优先级：forest 同时属于林地与绿地，先命中林地。
    """
    kind = kind or ""
    subclass = subclass or ""
    for k in (kind, subclass):
        if k in WOOD_KINDS:
            return "wood"
        if k in GREEN_KINDS:
            return "green"
        if k in FARM_KINDS:
            return "farm"
        if k in BARREN_KINDS:
            return "barren"
        if k in GLACIER_KINDS:
            return "glacier"
        if k in URBAN_KINDS:
            return "urban"
        if k in SITE_KINDS:
            return "site"
    return None


class Scene:
    def __init__(self, bbox):
        self.bbox = bbox
        self.roads = []
        self.water_polygons = []
        self.water_lines = []
        self.land = []
        self.sites = []
        self.buildings = []
        # 与 buildings 平行：每个建筑的要素 id，用于按 id 哈希分色
        self.building_ids = []
        self.places = []
        self.street_labels = []
        self.tiles = 0
        self.source = ""
        self.zoom = 0

    def road_count(self):
        return len(self.roads)

    def stats(self):
        from collections import Counter
        return {
            "tiles": self.tiles,
            "roads": len(self.roads),
            "road_kinds": dict(Counter(k for k, _ in self.roads)),
            "water": len(self.water_polygons),
            "land": len(self.land),
            "sites": len(self.sites),
            "buildings": len(self.buildings),
            "places": len(self.places),
        }


# ------------------------------------------------------------------ 坐标换算
def _to_merc(z, tx, ty, extent, pts):
    size = geo.tile_size(z)
    ox = -geo.ORIGIN + tx * size
    oy = geo.ORIGIN - ty * size
    scale = size / float(extent)
    return [(ox + px * scale, oy - py * scale) for px, py in pts]


def _tile_rect(z, tx, ty, extent):
    """瓦片核心范围（不含缓冲）的墨卡托矩形。"""
    c0 = _to_merc(z, tx, ty, extent, [(0, 0)])[0]
    c1 = _to_merc(z, tx, ty, extent, [(extent, extent)])[0]
    return (min(c0[0], c1[0]), min(c0[1], c1[1]),
            max(c0[0], c1[0]), max(c0[1], c1[1]))


def _clip_seg(p, q, rect):
    """Liang–Barsky 线段裁剪，完全在外返回 None。"""
    x0, y0, x1, y1 = rect
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for num, den in ((x0 - p[0], dx), (p[0] - x1, -dx),
                     (y0 - p[1], dy), (p[1] - y1, -dy)):
        if den == 0:
            if num > 0:
                return None
            continue
        t = num / den
        if den > 0:
            if t > t1:
                return None
            if t > t0:
                t0 = t
        else:
            if t < t0:
                return None
            if t < t1:
                t1 = t
    if t0 > t1:
        return None
    return ((p[0] + t0 * dx, p[1] + t0 * dy), (p[0] + t1 * dx, p[1] + t1 * dy))


def _clip_line(pts, rect):
    """把折线裁到矩形内，返回若干连续子折线。

    MVT 瓦片带缓冲，跨边界的道路会在相邻两片里各存一份，且各自量化到本片的
    4096 网格，坐标对不齐。两份叠着画，边界处就多出一道浅色接缝。裁到核心
    范围后每段只属于一片，接缝消失。
    """
    out, cur = [], []
    for i in range(len(pts) - 1):
        seg = _clip_seg(pts[i], pts[i + 1], rect)
        if seg is None:
            if len(cur) >= 2:
                out.append(cur)
            cur = []
            continue
        a, b = seg
        if cur and abs(cur[-1][0] - a[0]) < 1e-6 and abs(cur[-1][1] - a[1]) < 1e-6:
            cur.append(b)
        else:
            if len(cur) >= 2:
                out.append(cur)
            cur = [a, b]
    if len(cur) >= 2:
        out.append(cur)
    return out


def _bbox_hit(bbox, pts):
    w, s, e, n = bbox
    for x, y in pts:
        if w <= x <= e and s <= y <= n:
            return True
    return False


def _ring_hit(bbox, ring):
    if not ring:
        return False
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    w, s, e, n = bbox
    return not (max(xs) < w or min(xs) > e or max(ys) < s or min(ys) > n)


def _any_ring_hit(bbox, rings):
    """多环要素只要有一环落在视野内就要保留。

    只看第一个环会把「外环在界外、内环/子面在界内」的要素整块丢掉，
    湖面跨瓦片被切开时尤其容易出现，结果是地图上缺一块水面。
    """
    return any(_ring_hit(bbox, r) for r in rings)


# ------------------------------------------------------------------ Shortbread
def _add_shortbread(scene, tile, layers):
    z, tx, ty = tile
    bbox = scene.bbox

    if "streets" in layers:
        layer = layers["streets"]
        ext = layer.extent
        for feat in layer:
            kind = _norm_road(feat.get("kind"))
            if not kind or feat.get("tunnel") in (1, True):
                continue
            for ring in feat.rings:
                pts = _to_merc(z, tx, ty, ext, ring)
                if _bbox_hit(bbox, pts):
                    scene.roads.append((kind, pts))

    if "water_polygons" in layers:
        layer = layers["water_polygons"]
        ext = layer.extent
        for feat in layer:
            rings = [_to_merc(z, tx, ty, ext, r) for r in feat.rings]
            if rings and _any_ring_hit(bbox, rings):
                scene.water_polygons.append(("water", rings))

    if "water_lines" in layers:
        layer = layers["water_lines"]
        ext = layer.extent
        for feat in layer:
            for ring in feat.rings:
                pts = _to_merc(z, tx, ty, ext, ring)
                if _bbox_hit(bbox, pts):
                    scene.water_lines.append((feat.get("kind") or "river", pts))

    if "land" in layers:
        layer = layers["land"]
        ext = layer.extent
        for feat in layer:
            kind = _norm_land(feat.get("kind"))
            if not kind:
                continue
            rings = [_to_merc(z, tx, ty, ext, r) for r in feat.rings]
            if rings and _any_ring_hit(bbox, rings):
                scene.land.append((kind, rings))

    if "sites" in layers:
        layer = layers["sites"]
        ext = layer.extent
        for feat in layer:
            kind = feat.get("kind") or "site"
            rings = [_to_merc(z, tx, ty, ext, r) for r in feat.rings]
            if rings and _any_ring_hit(bbox, rings):
                scene.sites.append((kind, rings))

    if "buildings" in layers:
        layer = layers["buildings"]
        ext = layer.extent
        for feat in layer:
            rings = [_to_merc(z, tx, ty, ext, r) for r in feat.rings]
            if rings and _any_ring_hit(bbox, rings):
                scene.buildings.append(rings)
                scene.building_ids.append(feat.fid)

    if "place_labels" in layers:
        layer = layers["place_labels"]
        ext = layer.extent
        for feat in layer:
            name = feat.get("name_zh") or feat.get("name")
            if not name:
                continue
            pts = _to_merc(z, tx, ty, ext, feat.rings[0])
            if pts and _bbox_hit(bbox, pts):
                scene.places.append((name, feat.get("kind") or "place", pts[0],
                                     feat.get("population") or 0))

    if "street_labels" in layers:
        layer = layers["street_labels"]
        ext = layer.extent
        for feat in layer:
            name = feat.get("name_zh") or feat.get("name")
            kind = _norm_road(feat.get("kind"))
            if not name or not kind:
                continue
            for ring in feat.rings:
                pts = _to_merc(z, tx, ty, ext, ring)
                if _bbox_hit(bbox, pts):
                    scene.street_labels.append((name, kind, pts))


# ------------------------------------------------------------------ OpenMapTiles
def _add_openmaptiles(scene, tile, layers):
    z, tx, ty = tile
    bbox = scene.bbox

    if "transportation" in layers:
        layer = layers["transportation"]
        ext = layer.extent
        for feat in layer:
            if feat.geom_type != "line":
                continue
            kind = _norm_road(feat.get("class"))
            if not kind or feat.get("brunnel") == "tunnel":
                continue
            for ring in feat.rings:
                pts = _to_merc(z, tx, ty, ext, ring)
                if _bbox_hit(bbox, pts):
                    scene.roads.append((kind, pts))

    if "water" in layers:
        layer = layers["water"]
        ext = layer.extent
        for feat in layer:
            if feat.geom_type != "polygon":
                continue
            rings = [_to_merc(z, tx, ty, ext, r) for r in feat.rings]
            if rings and _any_ring_hit(bbox, rings):
                scene.water_polygons.append((feat.get("class") or "water", rings))

    if "waterway" in layers:
        layer = layers["waterway"]
        ext = layer.extent
        for feat in layer:
            if feat.geom_type != "line":
                continue
            for ring in feat.rings:
                pts = _to_merc(z, tx, ty, ext, ring)
                if _bbox_hit(bbox, pts):
                    scene.water_lines.append((feat.get("class") or "river", pts))

    for layer_name in ("landcover", "landuse", "park"):
        layer = layers.get(layer_name)
        if not layer:
            continue
        ext = layer.extent
        for feat in layer:
            if feat.geom_type != "polygon":
                continue
            kind = _norm_land(feat.get("class"), feat.get("subclass"))
            if not kind:
                continue
            rings = [_to_merc(z, tx, ty, ext, r) for r in feat.rings]
            if rings and _any_ring_hit(bbox, rings):
                if kind == "site":
                    scene.sites.append((feat.get("class") or "site", rings))
                else:
                    scene.land.append((kind, rings))

    if "building" in layers:
        layer = layers["building"]
        ext = layer.extent
        for feat in layer:
            if feat.geom_type != "polygon":
                continue
            rings = [_to_merc(z, tx, ty, ext, r) for r in feat.rings]
            if rings and _any_ring_hit(bbox, rings):
                scene.buildings.append(rings)
                scene.building_ids.append(feat.fid)

    if "place" in layers:
        layer = layers["place"]
        ext = layer.extent
        for feat in layer:
            name = feat.get("name:zh") or feat.get("name") or feat.get("name:nonlatin")
            if not name:
                continue
            pts = _to_merc(z, tx, ty, ext, feat.rings[0])
            if pts and _bbox_hit(bbox, pts):
                scene.places.append((name, feat.get("class") or "place", pts[0],
                                     feat.get("rank") or 0))

    if "transportation_name" in layers:
        layer = layers["transportation_name"]
        ext = layer.extent
        for feat in layer:
            name = feat.get("name:zh") or feat.get("name") or feat.get("name:nonlatin")
            kind = _norm_road(feat.get("class"))
            if not name or not kind or feat.geom_type == "point":
                continue
            for ring in feat.rings:
                pts = _to_merc(z, tx, ty, ext, ring)
                if _bbox_hit(bbox, pts):
                    scene.street_labels.append((name, kind, pts))


# ------------------------------------------------------------------ Protomaps
def _pmap_get(feat, *names):
    for n in names:
        v = feat.get(n)
        if v not in (None, ""):
            return v
    return None


def _add_protomaps(scene, tile, layers):
    """Protomaps Basemap（planetiler 构建）→ 统一场景模型。

    属性统一带 `pmap:` 前缀。roads 的 `pmap:kind_detail` 取值为
    trunk / primary / secondary / residential / service / path / rail ...
    正好落在 ROAD_ALIAS 上；landuse 与 natural 的 `pmap:kind`
    落在 GREEN_KINDS / URBAN_KINDS 上。
    """
    z, tx, ty = tile
    bbox = scene.bbox

    if "roads" in layers:
        layer = layers["roads"]
        ext = layer.extent
        rect = _tile_rect(z, tx, ty, ext)
        for feat in layer:
            if feat.geom_type != "line":
                continue
            kind = _norm_road(_pmap_get(feat, "pmap:kind_detail", "pmap:kind"))
            if not kind:
                continue
            name = _pmap_get(feat, "name:zh", "name", "name:latin")
            for ring in feat.rings:
                pts = _to_merc(z, tx, ty, ext, ring)
                # 裁到本片核心范围，避免与相邻瓦片重复绘制
                for piece in _clip_line(pts, rect):
                    if not _bbox_hit(bbox, piece):
                        continue
                    scene.roads.append((kind, piece))
                    if name:
                        scene.street_labels.append((name, kind, piece))

    if "water" in layers:
        layer = layers["water"]
        ext = layer.extent
        for feat in layer:
            rings = [_to_merc(z, tx, ty, ext, r) for r in feat.rings]
            if rings and _any_ring_hit(bbox, rings):
                scene.water_polygons.append(("water", rings))

    if "physical_line" in layers:
        layer = layers["physical_line"]
        ext = layer.extent
        rect = _tile_rect(z, tx, ty, ext)
        for feat in layer:
            kind = _pmap_get(feat, "pmap:kind") or "river"
            if kind not in ("river", "stream", "canal", "ditch", "drain"):
                continue
            for ring in feat.rings:
                pts = _to_merc(z, tx, ty, ext, ring)
                for piece in _clip_line(pts, rect):
                    if _bbox_hit(bbox, piece):
                        scene.water_lines.append((kind, piece))

    # landuse 与 natural 都是地块，统一走 _norm_land
    for lname in ("landuse", "natural", "landcover"):
        if lname not in layers:
            continue
        layer = layers[lname]
        ext = layer.extent
        for feat in layer:
            if feat.geom_type != "polygon":
                continue
            raw = _pmap_get(feat, "pmap:kind", "pmap:kind_detail")
            kind = _norm_land(raw)
            if not kind:
                continue
            rings = [_to_merc(z, tx, ty, ext, r) for r in feat.rings]
            if rings and _any_ring_hit(bbox, rings):
                scene.land.append((kind, rings))

    if "buildings" in layers:
        layer = layers["buildings"]
        ext = layer.extent
        for feat in layer:
            rings = [_to_merc(z, tx, ty, ext, r) for r in feat.rings]
            if rings and _any_ring_hit(bbox, rings):
                scene.buildings.append(rings)
                scene.building_ids.append(feat.fid)

    if "places" in layers:
        layer = layers["places"]
        ext = layer.extent
        for feat in layer:
            name = _pmap_get(feat, "name:zh", "name", "name:latin")
            if not name:
                continue
            pts = _to_merc(z, tx, ty, ext, feat.rings[0])
            if pts and _bbox_hit(bbox, pts):
                scene.places.append((name, _pmap_get(feat, "pmap:kind_detail",
                                                     "pmap:kind") or "place",
                                     pts[0], feat.get("population") or 0))

    if "transit" in layers:
        layer = layers["transit"]
        ext = layer.extent
        for feat in layer:
            if feat.geom_type != "line":
                continue
            for ring in feat.rings:
                pts = _to_merc(z, tx, ty, ext, ring)
                if _bbox_hit(bbox, pts):
                    scene.roads.append(("rail", pts))


# ------------------------------------------------------------------ 入口
def build(blobs, schema, bbox, source="", zoom=0):
    """blobs 为 {(z,x,y): bytes}，返回归一化后的 Scene。"""
    scene = Scene(bbox)
    scene.source = source
    scene.zoom = zoom
    handler = {
        "shortbread": _add_shortbread,
        "openmaptiles": _add_openmaptiles,
        "protomaps": _add_protomaps,
    }.get(schema, _add_openmaptiles)

    import mvt
    for tile, data in blobs.items():
        try:
            layers = mvt.parse(data)
        except Exception:
            continue
        if not layers:
            continue
        scene.tiles += 1
        handler(scene, tile, layers)

    # 同一批数据里可能有重复要素（瓦片边界、多面拆环），去重靠渲染层
    return scene


def build_from_files(paths, schema, bbox, zoom=14):
    """从本地 pbf 文件构建（离线调试用）。"""
    blobs = {}
    for p in paths:
        with open(p, "rb") as fh:
            blobs[(zoom, 0, 0)] = fh.read()
    return build(blobs, schema, bbox)