#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""poster.py — 城市地图海报生成器（OpenStreetMap 矢量瓦片）。

    python3 poster.py --city 杭州 --theme mp_modern --size a4p
    python3 poster.py --city 上海 --style block --theme mp_nautical --shape circle
    python3 poster.py --center 120.1551,30.2741 --radius 3000 --theme mp_ocean
    python3 poster.py --list-themes

数据来自免 key 的公开矢量瓦片（VersaTiles / OpenFreeMap），
不需要 osmnx、不需要 Overpass，首次抓瓦片后会缓存在本地。
"""

import argparse
import json
import os
import sys
import time

# 不要把 __pycache__ 写进 skill 目录：这是随 skill 分发的脚本，
# 一跑就多出九个 .pyc，污染目录也不该跟着版本走。
sys.dont_write_bytecode = True

import draw
import geo
import source
import themes
import tiles

HERE = os.path.dirname(os.path.abspath(__file__))


# ------------------------------------------------------------------ 参数
def build_parser():
    p = argparse.ArgumentParser(
        prog="poster.py",
        description="用 OpenStreetMap 矢量瓦片生成城市地图海报",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""示例:
  python3 poster.py --city 杭州                              # 默认 A4 竖版 + mp_modern
  python3 poster.py --city 上海 --style block --theme mp_nautical  # 街区精细 + 海图
  python3 poster.py --city 北京 --theme mp_asphalt --radius 8000
  python3 poster.py --center 120.15,30.28 --radius 2000 --theme mp_ocean --size square
  python3 poster.py --city 苏州 --all-themes                 # 一次出所有主题
  python3 poster.py --list-themes                            # 看主题清单
""")
    p.add_argument("--city", "-c", help="城市名，中英文均可（内置离线坐标库）")
    p.add_argument("--cities", help="批量：逗号分隔的多个城市")
    p.add_argument("--center", help="直接给中心点：经度,纬度")
    p.add_argument("--coord", choices=["wgs84", "gcj02", "bd09"], default="wgs84",
                   help="--center 的坐标系。高德/腾讯用 gcj02，百度用 bd09，"
                        "OSM/PMTiles 是 wgs84（默认）")
    p.add_argument("--radius", "-r", type=float, default=5000,
                   help="地图覆盖半径（米），默认 5000。4000 以下更密，15000 以上更全")
    p.add_argument("--dist",
                   help="地图区域长边覆盖的米数。"
                        "auto=按城市尺度标定表自动取（默认行为），也可直接给数值")
    p.add_argument("--theme", "-t", default=themes.DEFAULT_THEME, help="配色主题")
    p.add_argument("--all-themes", action="store_true", help="把每个主题各出一张")
    p.add_argument("--list-themes", action="store_true", help="列出所有主题")
    p.add_argument("--list-cities", nargs="?", const="", help="列出内置城市（可带关键字过滤）")
    p.add_argument("--style", choices=["poster", "block"], default="poster",
                   help="poster 路网速写（默认）/ block 街区精细")
    p.add_argument("--size", default="a4p",
                   help="版式：a4p/a4l/a3p/a2p/square/phone/4k/hd/ig/wechat 或 WxH（英寸）")
    p.add_argument("--width", type=float, help="自定义宽度（英寸），需与 --height 同用")
    p.add_argument("--height", type=float, help="自定义高度（英寸）")
    p.add_argument("--dpi", type=int, default=300, help="输出 DPI，默认 300")
    p.add_argument("--shape", choices=["rect", "circle"], default="rect",
                   help="裁切形状，circle 为圆形")
    p.add_argument("--title", help="主标题，默认用城市名")
    p.add_argument("--subtitle", help="副标题，默认用国家/省份")
    p.add_argument("--note", help="第三行小字（例如区县、日期）")
    p.add_argument("--no-text", action="store_true", help="只要地图，不要文字版式")
    p.add_argument("--text-ratio", type=float, default=0.14,
                   help="底部文字区占比，默认 0.14；0 表示满幅")
    p.add_argument("--text-lift", type=float, default=0.0,
                   help="文字块整体上移的页面高度比例（0–0.3），手机壁纸用来避开底部 Dock")
    p.add_argument("--fade", choices=["on", "off"], default="on", help="上下渐变淡出")
    p.add_argument("--bleed", choices=["on", "off"], default="on",
                   help="地图满幅铺到纸边，文字压在透明渐变上（默认 on）；"
                        "off 则切出独立纯色文字区")
    p.add_argument("--labels", choices=["on", "off"], default="off",
                   help="地名标注，默认 off（画面只有路网，不加地名）")
    p.add_argument("--buildings", choices=["on", "off", "auto"], default="auto",
                   help="建筑层：poster 默认关，block 默认开")
    p.add_argument("--source", choices=sorted(tiles.SOURCES), default="pmtiles",
                   help="瓦片数据源，默认 versatiles")
    p.add_argument("--zoom", type=int, default=0,
                   help="瓦片级别，默认按半径自动（最大 14）")
    p.add_argument("--paper", help="覆盖纸面底色")
    p.add_argument("--ink", help="覆盖主文字/主干道颜色")
    p.add_argument("--accent", help="覆盖强调色")
    p.add_argument("--road", help="统一覆盖所有道路颜色")
    p.add_argument("--water", help="覆盖水面颜色")
    p.add_argument("--road-boost", type=float, default=None,
                   help="线宽系数，默认 poster 1.0 / block 0.6（街区画法路网更细）")
    p.add_argument("--min-lw", type=float, default=None,
                   help="最细路网线宽（pt），默认 poster 0.22 / block 0.14；"
                        "大范围出图可提到 0.3 以上")
    p.add_argument("--text-scale", type=float, default=1.0, help="字号系数")
    p.add_argument("--workers", type=int, default=8, help="瓦片并发数，默认 8")
    p.add_argument("--out", "-o", help="输出文件路径")
    p.add_argument("--outdir", default="posters", help="输出目录，默认 posters/")
    p.add_argument("--format", choices=["jpg", "png", "pdf", "svg"], default="jpg")
    p.add_argument("--preview", action="store_true", help="快速试版：降 DPI、降半径")
    p.add_argument("--no-cache", action="store_true", help="不用瓦片缓存，强制重下")
    p.add_argument("--json", action="store_true", help="打印生成信息（JSON）")
    return p


# ------------------------------------------------------------------ 主题清单
def print_themes():
    """列出全部主题：Mapiful Streetmap 11 套 + 可选彩色街区。"""
    print("共 %d 套主题：\n" % len(themes.THEMES))
    for family, label in (("mpf", "Mapiful Streetmap 11 套"),
                          ("block", "彩色街区（可选）")):
        keys = themes.by_family(family)
        if not keys:
            continue
        print("%s：" % label)
        for k in keys:
            t = themes.THEMES[k]
            print("  %-14s %-10s 底色 %s  路网 %s" % (
                k, t["label"], t["bg"], t["road_primary"]))
        print()


def print_cities(keyword=""):
    cities = geo.city_names()
    hits = [c for c in cities
            if not keyword or keyword in c["name"] or keyword.lower() in (c.get("en") or "").lower()]
    print("内置 %d 个城市（命中 %d）：" % (len(cities), len(hits)))
    line = []
    for c in hits:
        line.append("%s(%s)" % (c["short"], c.get("en") or "-"))
        if len(line) >= 6:
            print("  " + "  ".join(line))
            line = []
    if line:
        print("  " + "  ".join(line))


# ------------------------------------------------------------------ 主流程
def pick_zoom(radius, aspect, source_key, requested=0):
    maxzoom = tiles.SOURCES[source_key]["maxzoom"]
    if requested:
        return min(requested, maxzoom)
    # 视野里瓦片数控制在 ~120 张以内，兼顾速度和细节
    for z in range(maxzoom, 8, -1):
        size = geo.tile_size(z)
        nx = (2 * radius) / size + 2
        ny = (2 * radius / max(aspect, 0.2)) / size + 2
        if nx * ny <= 130:
            return z
    return 9


def resolve_target(args):
    """返回 (center_lng, center_lat, 城市字典或 None)。

    --center 给的坐标按 --coord 统一转成 WGS-84 再画；
    内置城市库本身是 WGS-84，不做转换。
    """
    if args.center:
        r = geo.resolve_place(args.center)
        if not r:
            raise SystemExit("无法解析 --center %r，请写成 经度,纬度" % args.center)
        lng, lat = geo.to_wgs84(r["lng"], r["lat"], args.coord)
        if abs(lng - r["lng"]) > 1e-9 or abs(lat - r["lat"]) > 1e-9:
            print("  坐标 %s -> WGS-84：%.5f,%.5f -> %.5f,%.5f"
                  % (args.coord, r["lng"], r["lat"], lng, lat))
        return lng, lat, None
    name = args.city
    if not name:
        raise SystemExit("请用 --city 指定城市，或用 --center 经度,纬度")
    r = geo.resolve_place(name)
    if not r:
        raise SystemExit(
            "内置库里没有 %r。\n"
            "  试试 --center 经度,纬度，或用 --list-cities 看看有哪些城市。" % name)
    return r["lng"], r["lat"], r


def make_one(args, lng, lat, city, theme_name, out_path, layout_radius=None):
    theme = themes.get(theme_name)
    theme = themes.apply_overrides(theme, paper=args.paper, ink=args.ink,
                                   accent=args.accent, road=args.road,
                                   water=args.water)

    fig_w, fig_h = args.fig_w, args.fig_h
    text_ratio = 0.0 if args.no_text else args.text_ratio

    # dist 是地图区域「长边」覆盖的米数。
    # Layout.view()：aspect<=1 时 w=2r、h=w/aspect，长边=h=2r/aspect；
    # aspect>1 时反过来 w=h*aspect，长边=w=2r*aspect。
    # 两种情况合并为 dist = 2r / min(aspect, 1/aspect)
    bleed = (args.bleed == "on") and bool(text_ratio)
    map_h = fig_h if (bleed or not text_ratio) else fig_h * (1 - text_ratio)
    aspect = (fig_w / map_h) if map_h else 1.0
    shrink = min(aspect, 1.0 / aspect)

    raw_dist = getattr(args, "dist", None)
    raw_key = str(raw_dist).strip().lower() if raw_dist is not None else ""
    dist_val = None
    if raw_key and raw_key != "auto":
        dist_val = float(raw_dist)
    else:
        # auto（或没指定）：有城市名就查标定表，按城市实际尺度定 dist
        if city:
            dist_val = geo.suggest_dist(city.get("name"), city.get("en"))
        if dist_val is None and raw_key == "auto":
            dist_val = geo.DEFAULT_DIST
            print("  提示：%s 不在尺度标定表里，用默认 %d m（可用 --dist 指定）"
                  % ((city or {}).get("name", "该坐标"), dist_val), file=sys.stderr)

    if dist_val:
        radius = dist_val / 2.0 * shrink
    else:
        radius = layout_radius if layout_radius is not None else args.radius

    # 主题可以声明自己的建筑层默认值；命令行显式 --buildings on/off 优先
    buildings = None if args.buildings == "auto" else args.buildings == "on"
    if buildings is None and theme.get("buildings") is not None:
        buildings = bool(theme.get("buildings"))
    # 街区画法默认细线：路网只做街区分隔，不该抢色块。显式传参仍然优先。
    if args.road_boost is not None:
        road_boost = args.road_boost
    else:
        road_boost = 0.6 if args.style == "block" else 1.0
    if args.min_lw is not None:
        min_lw = args.min_lw
    else:
        min_lw = theme.get("min_lw", 0.14 if args.style == "block" else 0.22)

    layout = draw.Layout(
        fig_w=fig_w, fig_h=fig_h, dpi=args.dpi, radius=radius,
        style=args.style, shape=args.shape, text_ratio=text_ratio,
        fade=(args.fade == "on"), labels=(args.labels == "on"),
        buildings=buildings,
        road_boost=road_boost, text_scale=args.text_scale,
        min_lw=min_lw,
        attribution=not args.no_text, bleed=bleed,
        text_lift=args.text_lift,
    )

    zoom = pick_zoom(radius, layout.aspect, args.source, args.zoom)
    cx, cy = geo.lnglat_to_merc(lng, lat)
    bbox = layout.bbox(cx, cy)
    tile_list = geo.tiles_covering(bbox, zoom)

    t0 = time.time()
    blobs = tiles.fetch_many(args.source, tile_list, workers=args.workers,
                             use_cache=not args.no_cache)
    if not blobs:
        raise SystemExit("一张瓦片都没取到，检查网络或换 --source")
    scene = source.build(blobs, tiles.SOURCES[args.source]["schema"], bbox,
                         source=tiles.SOURCES[args.source]["name"], zoom=zoom)
    fetch_secs = time.time() - t0

    if not scene.roads and not scene.buildings:
        raise SystemExit("该范围内没有取到道路或建筑数据，换个城市或加大 --radius")

    # 标题与副标题
    if city:
        title = args.title or city.get("short") or city["name"]
        default_sub = city.get("country") or ""
        if city.get("admin") and city["admin"] != city.get("country"):
            default_sub = "%s · %s" % (city["admin"], city.get("country") or "")
        subtitle = args.subtitle if args.subtitle is not None else default_sub
    else:
        title = args.title or ""
        subtitle = args.subtitle or ""

    coords_text = ""
    if not args.no_text:
        ns = "N" if lat >= 0 else "S"
        ew = "E" if lng >= 0 else "W"
        coords_text = "%.4f°%s  %.4f°%s" % (abs(lat), ns, abs(lng), ew)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    t1 = time.time()
    draw.render(scene, theme, layout, (cx, cy), out_path,
                title=title, subtitle=subtitle or "", note=args.note or "",
                coords_text=coords_text)
    render_secs = time.time() - t1

    info = {
        "out": out_path,
        "city": (city or {}).get("name") or args.center,
        "lng": lng, "lat": lat,
        "radius_m": radius,
        "zoom": zoom,
        "tiles": {"requested": len(tile_list), "used": len(blobs)},
        "source": args.source,
        "theme": theme["key"],
        "style": args.style,
        "size": "%sx%s in" % (fig_w, fig_h),
        "dpi": args.dpi,
        "scene": scene.stats(),
        "seconds": {"fetch": round(fetch_secs, 2), "render": round(render_secs, 2)},
    }
    # 缓存超限时后台淘汰，不阻塞本次出图
    tiles.maybe_prune_cache()
    return info


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.list_themes:
        print_themes()
        return 0
    if args.list_cities is not None:
        print_cities(args.list_cities)
        return 0

    if not args.all_themes:
        try:
            themes.get(args.theme)
        except KeyError as exc:
            raise SystemExit(str(exc.args[0]))

    if args.width and args.height:
        args.fig_w, args.fig_h = args.width, args.height
    else:
        args.fig_w, args.fig_h = draw.size_inches(args.size)

    if args.preview:
        args.dpi = min(args.dpi, 110)
        if not args.radius or args.radius == 5000:
            args.radius = 3000

    targets = []
    if args.cities:
        for name in [x.strip() for x in args.cities.split(",") if x.strip()]:
            r = geo.resolve_place(name)
            if not r:
                print("跳过（库里没有）：%s" % name, file=sys.stderr)
                continue
            targets.append((r["lng"], r["lat"], r))
    else:
        lng, lat, city = resolve_target(args)
        targets.append((lng, lat, city))

    theme_list = sorted(themes.THEMES) if args.all_themes else [args.theme]

    infos = []
    for lng, lat, city in targets:
        slug = (city or {}).get("en") or (city or {}).get("name") or "map"
        slug = str(slug).replace(" ", "").replace("'", "")
        for theme_name in theme_list:
            if args.out and len(targets) == 1 and len(theme_list) == 1:
                out_path = args.out
            else:
                fname = "%s_%s_%s.%s" % (slug, theme_name, args.style, args.format)
                out_path = os.path.join(args.outdir, fname)
            print("出图 %s ..." % out_path, file=sys.stderr)
            info = make_one(args, lng, lat, city, theme_name, out_path)
            infos.append(info)
            print("  完成：%d 瓦片 / %d 道路 / %d 建筑，耗时 %.1fs" % (
                info["tiles"]["used"], info["scene"]["roads"],
                info["scene"]["buildings"],
                info["seconds"]["fetch"] + info["seconds"]["render"]), file=sys.stderr)

    if args.json:
        print(json.dumps(infos, ensure_ascii=False, indent=2))
    else:
        for info in infos:
            print(info["out"])
    return 0


if __name__ == "__main__":
    sys.exit(main())