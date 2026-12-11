#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""geo.py — Web Mercator 换算、瓦片编号、城市坐标库。

海报是中小尺度出图（几公里到几十公里），Web Mercator 的形变可以忽略，
所以整条链路统一用 EPSG:3857 米坐标作画布，不做额外重投影。

对外接口：
  lnglat_to_merc(lng, lat)            -> (x, y) 米
  merc_to_lnglat(x, y)                -> (lng, lat)
  tile_size(z)                        -> 该级别一张瓦片的边长（米）
  tiles_covering(bbox, z)             -> [(z, x, y)]
  circle_bbox(lng, lat, radius_m)     -> (w, s, e, n)
  resolve_place(text)                 -> dict(lng, lat, name, country) 或 None
"""

import json
import math
import os
import re

R = 6378137.0
ORIGIN = math.pi * R                       # 3857 半幅
MAX_LAT = 85.05112877980659
ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")

_CITY_CACHE = None


# ------------------------------------------------------------------ 投影
def lnglat_to_merc(lng, lat):
    lat = max(-MAX_LAT, min(MAX_LAT, lat))
    x = math.radians(lng) * R
    y = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * R
    return x, y


# ------------------------------------------------------------------ 坐标系
# OSM / PMTiles 用 WGS-84；高德、腾讯用 GCJ-02（火星坐标，偏移 300–700m）；
# 百度用 BD-09。直接拿高德坐标去定位会整体偏 500m 左右——故宫会跑出画面中心，
# 这正是「地图没居中」最常见的原因。
_A = 6378245.0                  # 克拉索夫斯基椭球长半轴
_EE = 0.00669342162296594323    # 偏心率平方


def _out_of_china(lng, lat):
    return not (73.66 < lng < 135.05 and 3.86 < lat < 53.55)


def _tf_lat(x, y):
    ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(y * math.pi) + 40.0 * math.sin(y / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (160.0 * math.sin(y / 12.0 * math.pi) + 320 * math.sin(y * math.pi / 30.0)) * 2.0 / 3.0
    return ret


def _tf_lng(x, y):
    ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(x * math.pi) + 40.0 * math.sin(x / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (150.0 * math.sin(x / 12.0 * math.pi) + 300.0 * math.sin(x / 30.0 * math.pi)) * 2.0 / 3.0
    return ret


def wgs84_to_gcj02(lng, lat):
    """WGS-84 -> GCJ-02。"""
    if _out_of_china(lng, lat):
        return lng, lat
    dlat = _tf_lat(lng - 105.0, lat - 35.0)
    dlng = _tf_lng(lng - 105.0, lat - 35.0)
    radlat = math.radians(lat)
    magic = 1 - _EE * math.sin(radlat) ** 2
    sqrtmagic = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((_A * (1 - _EE)) / (magic * sqrtmagic) * math.pi)
    dlng = (dlng * 180.0) / (_A / sqrtmagic * math.cos(radlat) * math.pi)
    return lng + dlng, lat + dlat


def gcj02_to_wgs84(lng, lat):
    """GCJ-02 -> WGS-84（迭代逼近，误差 < 1cm）。"""
    if _out_of_china(lng, lat):
        return lng, lat
    wlng, wlat = lng, lat
    for _ in range(10):
        glng, glat = wgs84_to_gcj02(wlng, wlat)
        wlng += lng - glng
        wlat += lat - glat
    return wlng, wlat


def bd09_to_gcj02(lng, lat):
    x_pi = math.pi * 3000.0 / 180.0
    x, y = lng - 0.0065, lat - 0.006
    z = math.sqrt(x * x + y * y) - 0.00002 * math.sin(y * x_pi)
    theta = math.atan2(y, x) - 0.000003 * math.cos(x * x_pi)
    return z * math.cos(theta), z * math.sin(theta)


def to_wgs84(lng, lat, coord="wgs84"):
    """把任意坐标系转成 WGS-84。coord 取 wgs84 / gcj02 / bd09。"""
    c = (coord or "wgs84").lower()
    if c in ("wgs84", "wgs", "epsg4326"):
        return lng, lat
    if c in ("gcj02", "gcj", "amap", "gaode", "tencent"):
        return gcj02_to_wgs84(lng, lat)
    if c in ("bd09", "bd09ll", "baidu"):
        return gcj02_to_wgs84(*bd09_to_gcj02(lng, lat))
    raise ValueError("未知坐标系 %r（可选 wgs84 / gcj02 / bd09）" % coord)


def merc_to_lnglat(x, y):
    lng = math.degrees(x / R)
    lat = math.degrees(2 * math.atan(math.exp(y / R)) - math.pi / 2)
    return lng, lat


def tile_size(z):
    return 2 * ORIGIN / (2 ** z)


def tile_bounds(z, x, y):
    """返回瓦片的米坐标范围 (xmin, ymin, xmax, ymax)。"""
    size = tile_size(z)
    xmin = -ORIGIN + x * size
    ymax = ORIGIN - y * size
    return xmin, ymax - size, xmin + size, ymax


def tiles_covering(bbox, z):
    """bbox 为米坐标 (w, s, e, n)，返回覆盖它的瓦片列表。"""
    w, s, e, n = bbox
    size = tile_size(z)
    n_tiles = 2 ** z
    x0 = max(0, min(n_tiles - 1, int((w + ORIGIN) // size)))
    x1 = max(0, min(n_tiles - 1, int((e + ORIGIN) // size)))
    y0 = max(0, min(n_tiles - 1, int((ORIGIN - n) // size)))
    y1 = max(0, min(n_tiles - 1, int((ORIGIN - s) // size)))
    return [(z, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


def circle_bbox(lng, lat, radius_m):
    """以 (lng, lat) 为中心、radius_m 为半径的经纬度外接框。"""
    dlat = math.degrees(radius_m / R)
    dlon = math.degrees(radius_m / (R * max(0.15, math.cos(math.radians(lat)))))
    return (lng - dlon, lat - dlat, lng + dlon, lat + dlat)


def haversine(lng1, lat1, lng2, lat2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def bbox_merc(lng, lat, radius_m):
    """以中心点和半径生成米坐标 bbox（正方形，按纬度修正经度方向）。"""
    cx, cy = lnglat_to_merc(lng, lat)
    # 米坐标下半径等比，纬度方向的米与经度方向一致（3857 定义）
    return (cx - radius_m, cy - radius_m, cx + radius_m, cy + radius_m)


def bbox_merc_from_lnglat(w, s, e, n):
    x0, y0 = lnglat_to_merc(w, s)
    x1, y1 = lnglat_to_merc(e, n)
    return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


# ------------------------------------------------------------------ 城市库
def _load_cities():
    global _CITY_CACHE
    if _CITY_CACHE is not None:
        return _CITY_CACHE
    path = os.path.join(ASSETS, "cities.json")
    cities = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            cities = json.load(fh)
    _CITY_CACHE = cities
    return cities


def _norm(s):
    s = (s or "").strip().lower()
    s = re.sub(r"[\s\-_'’,.]+", "", s)
    # 后缀必须从长到短匹配：否则「香港特别行政区」会先被「区」截成
    # 「香港特别行政」，跟输入的「香港」对不上。
    for suffix in ("特别行政区", "自治区", "自治州", "自治县", "地区", "市", "县", "区", "省"):
        if s.endswith(suffix) and len(s) > len(suffix) + 1:
            s = s[: -len(suffix)]
    return s


def resolve_place(text):
    """把「杭州」「Hangzhou」「杭州, 中国」解析成中心点。

    优先用内置离线库（不依赖网络），命不中时返回 None，由调用方报错提示用 --center。
    """
    if not text:
        return None
    raw = text.strip()
    # 直接给坐标："120.15,30.28"
    m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*", raw)
    if m:
        a, b = float(m.group(1)), float(m.group(2))
        # 中国范围经度在前；若第一个数像纬度则交换
        if abs(a) <= 90 and abs(b) > 90:
            return {"lng": b, "lat": a, "name": "", "country": "", "source": "coord"}
        return {"lng": a, "lat": b, "name": "", "country": "", "source": "coord"}

    parts = [p for p in re.split(r"[,，]", raw) if p.strip()]
    head = parts[0].strip()
    keys = {_norm(head), _norm(raw)}
    if len(parts) > 1:
        keys.add(_norm(parts[-1]))

    cities = _load_cities()

    # 1) 精确 + 别名：同时收集所有候选再打分，避免被「香港市」这类
    #    seat 数据（落在西贡）抢在「香港特别行政区」（人工校准的市区）前面。
    cands = []
    for city in cities:
        score = 0
        if _norm(city["name"]) in keys:
            score += 100
        if city.get("en") and _norm(city["en"]) in keys:
            score += 100
        if not score:
            for alias in city.get("alias", []):
                if _norm(alias) in keys:
                    score += 60
                    break
        if not score:
            # 包含匹配：输入「香港」也要能命中「香港特别行政区」，
            # 否则会被 seat 数据里同名的「香港市」抢走。
            n = _norm(city["name"])
            if n and (n in _norm(head) or _norm(head) in n):
                score += 40
        if not score:
            continue
        if city.get("source") == "manual":   # 人工校准过的优先
            score += 20
        if city.get("en"):                   # 有英文名的通常是主要城市
            score += 10
        cands.append((score, city))
    if cands:
        cands.sort(key=lambda t: -t[0])
        return dict(cands[0][1], source="offline")
    # 3) 包含匹配（"浙江杭州" -> 杭州），取名字最长的
    best = None
    for city in cities:
        n = _norm(city["name"])
        if n and (n in _norm(head) or _norm(head) in n):
            if best is None or len(city["name"]) > len(best["name"]):
                best = city
    if best:
        return dict(best, source="offline")
    return None


def city_names(limit=0):
    cities = _load_cities()
    return cities[:limit] if limit else cities

# ------------------------------------------------------------------ 尺度标定表
# dist 是「地图区域长边覆盖的米数」。
# 取值按城市建成区实际尺度定：小城 5-8km，中等城市 10-13km，大都市 16-22km。
# 为什么不用算法自动探测：实测环带道路密度对连片都市区（巴塞罗那周边）
# 和狭长城市（曼哈顿岛）都失效，只有威尼斯这类边界清晰的小城能测出拐点。
DIST_TABLE = {
    # 中国
    "北京": 18000, "上海": 18000, "广州": 16000, "深圳": 16000, "天津": 16000,
    "重庆": 18000, "成都": 16000, "杭州": 14000, "南京": 14000, "武汉": 15000,
    "西安": 7000, "苏州": 13000, "郑州": 14000, "长沙": 13000, "青岛": 13000,
    "沈阳": 14000, "大连": 12000, "厦门": 11000, "福州": 11000, "济南": 13000,
    "合肥": 13000, "昆明": 12000, "南宁": 12000, "贵阳": 11000, "太原": 11000,
    "石家庄": 12000, "哈尔滨": 13000, "长春": 12000, "南昌": 11000, "兰州": 11000,
    "西宁": 9000, "银川": 9000, "乌鲁木齐": 11000, "呼和浩特": 10000, "拉萨": 8000,
    "海口": 10000, "三亚": 8000, "宁波": 12000, "无锡": 11000, "温州": 10000,
    "佛山": 12000, "东莞": 12000, "珠海": 9000, "澳门": 7000, "台北": 12000,
    "高雄": 10000, "香港": 12000,
    # 亚太
    "东京": 18000, "大阪": 16000, "京都": 10000, "首尔": 18000, "新加坡": 18000,
    "曼谷": 16000, "吉隆坡": 14000, "雅加达": 18000, "马尼拉": 16000, "河内": 12000,
    "胡志明市": 14000, "新德里": 18000, "孟买": 18000, "迪拜": 12000,
    "伊斯坦布尔": 18000, "悉尼": 18000, "墨尔本": 18000, "奥克兰": 12000,
    # 欧洲
    "莫斯科": 18000, "圣彼得堡": 16000, "伦敦": 18000, "巴黎": 11000, "柏林": 16000,
    "慕尼黑": 12000, "罗马": 14000, "米兰": 13000, "威尼斯": 5000, "巴塞罗那": 13000,
    "马德里": 15000, "里斯本": 11000, "阿姆斯特丹": 13000, "布鲁塞尔": 11000,
    "维也纳": 13000, "布拉格": 12000, "布达佩斯": 13000, "雅典": 12000,
    "苏黎世": 10000, "哥本哈根": 11000, "斯德哥尔摩": 18000, "奥斯陆": 11000,
    "赫尔辛基": 11000,
    # 美洲 / 非洲
    "纽约": 18000, "曼哈顿": 18000, "旧金山": 14000, "洛杉矶": 22000, "芝加哥": 18000,
    "西雅图": 14000, "波士顿": 12000, "华盛顿": 18000, "迈阿密": 15000,
    "多伦多": 16000, "温哥华": 12000, "蒙特利尔": 13000, "墨西哥城": 20000,
    "圣保罗": 20000, "里约热内卢": 18000, "布宜诺斯艾利斯": 18000,
    "圣地亚哥": 16000, "利马": 16000, "开罗": 18000, "开普敦": 14000,
    "内罗毕": 14000, "马拉喀什": 9000,
}

DEFAULT_DIST = 12000


def suggest_dist(name=None, en=None):
    """按城市名查标定表，返回合适的 dist（米）；查不到返回 None。

    先精确匹配，再按子串匹配（内置库里可能写作「香港特别行政区」），
    最后用英文名兜底。
    """
    for raw in (name, en):
        if not raw:
            continue
        key = raw.strip()
        if key in DIST_TABLE:
            return DIST_TABLE[key]
        # 长名优先，避免「京」这类单字误命中
        for k in sorted(DIST_TABLE, key=len, reverse=True):
            if k in key:
                return DIST_TABLE[k]
        low = key.lower()
        for k in sorted(DIST_TABLE, key=len, reverse=True):
            if k.lower() in low:
                return DIST_TABLE[k]
    return None
