#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_cities.py — 生成 assets/cities.json（离线城市坐标库）。

坐标来源（全部离线，不依赖 Nominatim，避免地理编码不可达时无法定位）：
  1. quanguo_Point.geojson   34 个省会/直辖市点位（最准，优先）
  2. 天地图/中国_市.geojson   388 个地级市边界 -> 最大多边形质心（兜底）
  3. 内置世界主要城市表

质心对海报够用（误差通常在城区尺度内）；要精确到某条街，用 --center 覆盖。

用法：
  python3 build_cities.py [--src 数据目录]
"""

import argparse
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")

# 世界主要城市：中文名, 英文名, 经度, 纬度, 国家
WORLD = [
    ("东京", "Tokyo", 139.6917, 35.6895, "日本"),
    ("大阪", "Osaka", 135.5023, 34.6937, "日本"),
    ("京都", "Kyoto", 135.7681, 35.0116, "日本"),
    ("首尔", "Seoul", 126.9780, 37.5665, "韩国"),
    ("新加坡", "Singapore", 103.8198, 1.3521, "新加坡"),
    ("曼谷", "Bangkok", 100.5018, 13.7563, "泰国"),
    ("吉隆坡", "Kuala Lumpur", 101.6869, 3.1390, "马来西亚"),
    ("雅加达", "Jakarta", 106.8456, -6.2088, "印度尼西亚"),
    ("马尼拉", "Manila", 120.9842, 14.5995, "菲律宾"),
    ("河内", "Hanoi", 105.8342, 21.0278, "越南"),
    ("胡志明市", "Ho Chi Minh City", 106.6297, 10.8231, "越南"),
    ("金边", "Phnom Penh", 104.9282, 11.5564, "柬埔寨"),
    ("新德里", "New Delhi", 77.2090, 28.6139, "印度"),
    ("孟买", "Mumbai", 72.8777, 19.0760, "印度"),
    ("迪拜", "Dubai", 55.2708, 25.2048, "阿联酋"),
    ("伊斯坦布尔", "Istanbul", 28.9784, 41.0082, "土耳其"),
    ("莫斯科", "Moscow", 37.6173, 55.7558, "俄罗斯"),
    ("圣彼得堡", "Saint Petersburg", 30.3351, 59.9343, "俄罗斯"),
    ("伦敦", "London", -0.1276, 51.5072, "英国"),
    ("巴黎", "Paris", 2.3522, 48.8566, "法国"),
    ("柏林", "Berlin", 13.4050, 52.5200, "德国"),
    ("慕尼黑", "Munich", 11.5820, 48.1351, "德国"),
    ("罗马", "Rome", 12.4964, 41.9028, "意大利"),
    ("米兰", "Milan", 9.1900, 45.4642, "意大利"),
    ("威尼斯", "Venice", 12.3155, 45.4408, "意大利"),
    ("巴塞罗那", "Barcelona", 2.1734, 41.3851, "西班牙"),
    ("马德里", "Madrid", -3.7038, 40.4168, "西班牙"),
    ("里斯本", "Lisbon", -9.1393, 38.7223, "葡萄牙"),
    ("阿姆斯特丹", "Amsterdam", 4.9041, 52.3676, "荷兰"),
    ("布鲁塞尔", "Brussels", 4.3517, 50.8503, "比利时"),
    ("维也纳", "Vienna", 16.3738, 48.2082, "奥地利"),
    ("布拉格", "Prague", 14.4378, 50.0755, "捷克"),
    ("布达佩斯", "Budapest", 19.0402, 47.4979, "匈牙利"),
    ("雅典", "Athens", 23.7275, 37.9838, "希腊"),
    ("苏黎世", "Zurich", 8.5417, 47.3769, "瑞士"),
    ("哥本哈根", "Copenhagen", 12.5683, 55.6761, "丹麦"),
    ("斯德哥尔摩", "Stockholm", 18.0686, 59.3293, "瑞典"),
    ("奥斯陆", "Oslo", 10.7522, 59.9139, "挪威"),
    ("赫尔辛基", "Helsinki", 24.9384, 60.1699, "芬兰"),
    ("纽约", "New York", -74.0060, 40.7128, "美国"),
    ("旧金山", "San Francisco", -122.4194, 37.7749, "美国"),
    ("洛杉矶", "Los Angeles", -118.2437, 34.0522, "美国"),
    ("芝加哥", "Chicago", -87.6298, 41.8781, "美国"),
    ("西雅图", "Seattle", -122.3321, 47.6062, "美国"),
    ("波士顿", "Boston", -71.0589, 42.3601, "美国"),
    ("华盛顿", "Washington", -77.0369, 38.9072, "美国"),
    ("迈阿密", "Miami", -80.1918, 25.7617, "美国"),
    ("多伦多", "Toronto", -79.3832, 43.6532, "加拿大"),
    ("温哥华", "Vancouver", -123.1207, 49.2827, "加拿大"),
    ("蒙特利尔", "Montreal", -73.5673, 45.5017, "加拿大"),
    ("墨西哥城", "Mexico City", -99.1332, 19.4326, "墨西哥"),
    ("圣保罗", "Sao Paulo", -46.6333, -23.5505, "巴西"),
    ("里约热内卢", "Rio de Janeiro", -43.1729, -22.9068, "巴西"),
    ("布宜诺斯艾利斯", "Buenos Aires", -58.3816, -34.6037, "阿根廷"),
    ("圣地亚哥", "Santiago", -70.6693, -33.4489, "智利"),
    ("利马", "Lima", -77.0428, -12.0464, "秘鲁"),
    ("开罗", "Cairo", 31.2357, 30.0444, "埃及"),
    ("开普敦", "Cape Town", 18.4241, -33.9249, "南非"),
    ("内罗毕", "Nairobi", 36.8219, -1.2921, "肯尼亚"),
    ("马拉喀什", "Marrakech", -7.9811, 31.6295, "摩洛哥"),
    ("悉尼", "Sydney", 151.2093, -33.8688, "澳大利亚"),
    ("墨尔本", "Melbourne", 144.9631, -37.8136, "澳大利亚"),
    ("奥克兰", "Auckland", 174.7633, -36.8485, "新西兰"),
]

# 城区中心坐标（WGS84）。天地图的点落在行政中心/几何中心，直辖市能偏出十几公里，
# 海报要拍的是建成区，所以这些城市用人工校准值，优先级最高。
CN_CENTER = {
    "北京市": (116.3974, 39.9093), "上海市": (121.4737, 31.2304),
    "天津市": (117.2010, 39.0842), "重庆市": (106.5516, 29.5630),
    "广州市": (113.2644, 23.1291), "深圳市": (114.0579, 22.5431),
    "杭州市": (120.1551, 30.2741), "南京市": (118.7969, 32.0603),
    "苏州市": (120.5853, 31.2989), "成都市": (104.0665, 30.5723),
    "武汉市": (114.3055, 30.5928), "西安市": (108.9398, 34.3416),
    "长沙市": (112.9388, 28.2282), "郑州市": (113.6254, 34.7466),
    "济南市": (117.1205, 36.6510), "青岛市": (120.3826, 36.0671),
    "沈阳市": (123.4315, 41.8057), "大连市": (121.6147, 38.9140),
    "长春市": (125.3235, 43.8171), "哈尔滨市": (126.5349, 45.8038),
    "合肥市": (117.2272, 31.8206), "福州市": (119.2965, 26.0745),
    "厦门市": (118.0894, 24.4798), "南昌市": (115.8581, 28.6820),
    "南宁市": (108.3669, 22.8170), "昆明市": (102.8329, 24.8801),
    "贵阳市": (106.6302, 26.6477), "兰州市": (103.8343, 36.0611),
    "西宁市": (101.7782, 36.6171), "银川市": (106.2309, 38.4872),
    "乌鲁木齐市": (87.6168, 43.8256), "拉萨市": (91.1409, 29.6456),
    "呼和浩特市": (111.7492, 40.8424), "石家庄市": (114.5149, 38.0428),
    "太原市": (112.5489, 37.8706), "宁波市": (121.5503, 29.8749),
    "温州市": (120.6994, 27.9944), "无锡市": (120.3119, 31.4912),
    "佛山市": (113.1220, 23.0288), "东莞市": (113.7518, 23.0209),
    "珠海市": (113.5767, 22.2707), "海口市": (110.1999, 20.0442),
    "三亚市": (109.5082, 18.2479), "桂林市": (110.2900, 25.2736),
    "丽江市": (100.2330, 26.8721), "泉州市": (118.6757, 24.8741),
    "徐州市": (117.1848, 34.2618), "洛阳市": (112.4540, 34.6197),
    "宜昌市": (111.2865, 30.6919), "绍兴市": (120.5820, 30.0020),
    "烟台市": (121.4479, 37.4638), "嘉兴市": (120.7555, 30.7461),
    "香港特别行政区": (114.1694, 22.3193), "澳门特别行政区": (113.5439, 22.1987),
    "台北市": (121.5654, 25.0330), "高雄市": (120.3014, 22.6273),
    "台中市": (120.6736, 24.1477),
}

CN_EN = {
    "北京市": "Beijing", "天津市": "Tianjin", "上海市": "Shanghai", "重庆市": "Chongqing",
    "石家庄市": "Shijiazhuang", "太原市": "Taiyuan", "呼和浩特市": "Hohhot",
    "沈阳市": "Shenyang", "大连市": "Dalian", "长春市": "Changchun", "哈尔滨市": "Harbin",
    "南京市": "Nanjing", "苏州市": "Suzhou", "无锡市": "Wuxi", "徐州市": "Xuzhou",
    "杭州市": "Hangzhou", "宁波市": "Ningbo", "温州市": "Wenzhou", "绍兴市": "Shaoxing",
    "合肥市": "Hefei", "福州市": "Fuzhou", "厦门市": "Xiamen", "泉州市": "Quanzhou",
    "南昌市": "Nanchang", "济南市": "Jinan", "青岛市": "Qingdao", "烟台市": "Yantai",
    "郑州市": "Zhengzhou", "洛阳市": "Luoyang", "武汉市": "Wuhan", "宜昌市": "Yichang",
    "长沙市": "Changsha", "广州市": "Guangzhou", "深圳市": "Shenzhen", "珠海市": "Zhuhai",
    "佛山市": "Foshan", "东莞市": "Dongguan", "南宁市": "Nanning", "桂林市": "Guilin",
    "海口市": "Haikou", "三亚市": "Sanya", "成都市": "Chengdu", "贵阳市": "Guiyang",
    "昆明市": "Kunming", "丽江市": "Lijiang", "拉萨市": "Lhasa", "西安市": "Xi'an",
    "兰州市": "Lanzhou", "西宁市": "Xining", "银川市": "Yinchuan", "乌鲁木齐市": "Urumqi",
    "香港特别行政区": "Hong Kong", "澳门特别行政区": "Macau", "台北市": "Taipei",
    "高雄市": "Kaohsiung", "台中市": "Taichung",
}


def _ring_centroid(ring):
    """多边形环的 shoelace 质心与面积（度坐标，小范围近似足够）。"""
    n = len(ring)
    if n < 3:
        return None
    a = cx = cy = 0.0
    for i in range(n - 1):
        x0, y0 = ring[i][0], ring[i][1]
        x1, y1 = ring[i + 1][0], ring[i + 1][1]
        cross = x0 * y1 - x1 * y0
        a += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(a) < 1e-12:
        return None
    a *= 0.5
    return abs(a), cx / (6 * a), cy / (6 * a)


def _feature_center(geom):
    """取面积最大的多边形环的质心。"""
    if not geom:
        return None
    gtype = geom.get("type")
    if gtype == "Polygon":
        polys = [geom["coordinates"]]
    elif gtype == "MultiPolygon":
        polys = geom["coordinates"]
    else:
        return None
    best = None
    for poly in polys:
        if not poly:
            continue
        res = _ring_centroid(poly[0])
        if res and (best is None or res[0] > best[0]):
            best = res
    return (best[1], best[2]) if best else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.expanduser("~/Documents/chinamap"),
                    help="存放 天地图/中国_市.geojson 与 quanguo_Point.geojson 的目录")
    args = ap.parse_args()

    out, by_name = [], {}

    city_path = os.path.join(args.src, "天地图", "中国_市.geojson")
    if os.path.exists(city_path):
        with open(city_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        for feat in data["features"]:
            props = feat.get("properties") or {}
            name = (props.get("name") or "").strip()
            if not name:
                continue
            center = _feature_center(feat.get("geometry"))
            if not center:
                continue
            short = name.rstrip("市")
            en = CN_EN.get(name, "")
            item = {
                "name": name, "en": en, "short": short,
                "lng": round(center[0], 6), "lat": round(center[1], 6),
                "country": "中国", "admin": "",
                "alias": sorted({name, short} | ({en} if en else set())),
                "source": "centroid",
            }
            out.append(item)
            by_name[name] = item

    # 省会点覆盖质心（更贴近建成区）
    point_path = os.path.join(args.src, "quanguo_Point.geojson")
    if os.path.exists(point_path):
        with open(point_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        for feat in data["features"]:
            props = feat.get("properties") or {}
            name = (props.get("NAME") or "").strip()
            coords = (feat.get("geometry") or {}).get("coordinates")
            if not name or not coords:
                continue
            full = name if name.endswith("市") else name + "市"
            item = by_name.get(full)
            if item is None:
                short = name.rstrip("市")
                en = CN_EN.get(full, "")
                item = {
                    "name": full, "en": en, "short": short,
                    "lng": 0.0, "lat": 0.0, "country": "中国", "admin": "",
                    "alias": sorted({full, short} | ({en} if en else set())),
                    "source": "seat",
                }
                out.append(item)
                by_name[full] = item
            item["lng"] = round(coords[0], 6)
            item["lat"] = round(coords[1], 6)
            item["source"] = "seat"

    # 人工校准的城区中心，覆盖前面所有来源
    for name, (lng, lat) in CN_CENTER.items():
        item = by_name.get(name)
        if item is None:
            short = name.rstrip("市")
            en = CN_EN.get(name, "")
            item = {
                "name": name, "en": en, "short": short,
                "lng": 0.0, "lat": 0.0, "country": "中国", "admin": "",
                "alias": sorted({name, short} | ({en} if en else set())),
                "source": "manual",
            }
            out.append(item)
            by_name[name] = item
        item["lng"] = round(lng, 6)
        item["lat"] = round(lat, 6)
        item["source"] = "manual"

    for name, en, lng, lat, country in WORLD:
        if name in by_name:
            continue
        out.append({
            "name": name, "en": en, "short": name,
            "lng": lng, "lat": lat, "country": country, "admin": "",
            "alias": sorted({name, en}), "source": "builtin",
        })

    os.makedirs(ASSETS, exist_ok=True)
    path = os.path.join(ASSETS, "cities.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=0)
    seats = sum(1 for c in out if c.get("source") == "seat")
    print("写入 %s：%d 个城市（省会精确 %d，质心 %d，内置 %d）" % (
        path, len(out), seats,
        sum(1 for c in out if c.get("source") == "centroid"),
        sum(1 for c in out if c.get("source") == "builtin")))


if __name__ == "__main__":
    main()