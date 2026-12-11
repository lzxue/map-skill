#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_series_readmes.py — 为系列生成每城 README 与系列索引 README。

用法：
    python3 scripts/make_series_readmes.py cities_manifest.json
    python3 scripts/make_series_readmes.py cities_manifest.json --no-index
"""

import argparse
import math
import os

import series_common as sc


def fmt(v):
    return sc.fmt(v)


def coord_label(coord):
    return {"wgs84": "WGS-84", "gcj02": "GCJ-02", "bd09": "BD-09"}.get(coord, coord)


def offset_text(row):
    d_lng = row["focus_lng"] - row["_lng0"]
    d_lat = row["focus_lat"] - row["_lat0"]
    east = d_lng * 111.32 * math.cos(math.radians(row["_lat0"]))
    north = d_lat * 110.57
    parts = []
    if abs(east) >= 0.5:
        parts.append("%s %.1f km" % ("东" if east > 0 else "西", abs(east)))
    if abs(north) >= 0.5:
        parts.append("%s %.1f km" % ("北" if north > 0 else "南", abs(north)))
    return "、".join(parts) if parts else "基本重合"


def params_text(meta, row):
    p = dict(sc.DEFAULT_PARAMS)
    p.update(meta.get("params") or {})
    p.update(row.get("params") or {})
    bits = []
    for key, flag in (("zoom", "--zoom"), ("road_boost", "--road-boost"),
                      ("min_lw", "--min-lw"), ("text_ratio", "--text-ratio"),
                      ("text_scale", "--text-scale")):
        if p.get(key) is not None:
            bits.append("%s %s" % (flag, p[key]))
    return p, " ".join(bits)


def city_readme(row, meta, out_dir, themes, manifest_name):
    key, en, cn = row["key"], row["en"], row["cn"]
    land = sc.is_landscape(row)
    w_cm, h_cm = sc.page_cm(row, meta)
    w_in, h_in = sc.inches(row, meta)
    dpi = int(meta.get("dpi") or sc.DEFAULT_DPI)
    px_w, px_h = sc.pixels(row, meta, dpi)
    view_w, view_h = sc.view_km(row, meta)
    radius = sc.radius_token(row["radius_km"])
    coord = row.get("coord") or meta.get("coord") or "wgs84"
    subtitle = row.get("subtitle") or row.get("country") or meta.get("subtitle") or ""
    params, params_line = params_text(meta, row)
    buildings = str(params.get("buildings", "off")).lower()
    layer_word = "纯路网无建筑" if buildings == "off" else "含建筑层"
    layer_label = "纯路网" if buildings == "off" else "路网 + 建筑"
    size = sc.size_token(row, meta)

    urban = ""
    crop = ""
    if row.get("urban_w") and row.get("urban_h"):
        urban = "（自动评估路网轮廓 %s × %s km，宽高比 %.2f" % (
            fmt(row["urban_w"]), fmt(row["urban_h"]),
            row["urban_w"] / row["urban_h"])
        if row["urban_w"] > view_w + 0.5 or row["urban_h"] > view_h + 0.5:
            crop = "；本版按构图收缩，未覆盖全部评估范围"
        urban += crop + "）"

    center_src = row.get("center_source") or (
        "人工校正" if row.get("note") else "路网密度质心")
    note = row.get("note")
    note_block = ("\n> 说明：%s\n" % note) if note else ""
    coord_note = sc.SUBTITLE_NOTE.get(coord, "坐标在渲染前自动转 WGS-84。")
    theme_rows = "\n".join(
        "| `%s` | %s | %s | %s |" % (t["key"], t["label"], t["cn"], t["note"])
        for t in themes)
    why = row.get("why") or row.get("description") or ""

    readme = f"""# {en} {cn} · 城市路网海报（{len(themes)} 套）

程序化生成（OpenStreetMap 矢量瓦片 + matplotlib），非 AI 生图，{layer_word}。

## 取景

| 项目 | 取值 |
|---|---|
| 方向 | **{"横版" if land else "竖版"} {w_cm:g} × {h_cm:g} cm**{urban} |
| 半径 | **{radius} km**，画面约 {fmt(view_w)} × {fmt(view_h)} km |
| 中心 | {coord_label(coord)} `{row['focus_lng']:.4f}, {row['focus_lat']:.4f}`（{center_src}，相对行政中心{offset_text(row)}） |
| 标题 | `{en}` / 副标题 `{subtitle}` |
| 分辨率 | {dpi} DPI，标称 **{px_w} × {px_h} px** |
| 画布 | {w_in:.3f} × {h_in:.3f} 英寸 |
| 图层 | {layer_label}，`--buildings {buildings}`，`--zoom {params.get('zoom', 13)}` |
| 线宽 | `--road-boost {params.get('road_boost', 1.15)} --min-lw {params.get('min_lw', 0.34)}` |

{why}{note_block}
{coord_note}系列总览见 `../00-cities-overview.jpg`。

## {len(themes)} 套配色

| 主题 key | 名称 | 中文 | 观感 |
|---|---|---|---|
{theme_rows}

## 目录内容

```
{key}/
├── 00-contact-sheet.jpg                 # {len(themes)} 套总览
├── {key}_{radius}km_{size}_<theme>.jpg  # {len(themes)} 张成品
└── README.md
```

## 复现单张

在任意目录执行（`$SKILL` 指向 map-poster 技能根目录）：

```bash
export SKILL=/path/to/map-poster
export MAP_POSTER_FONT="/System/Library/Fonts/STHeiti Medium.ttc"
python3 "$SKILL/scripts/poster.py" \\
  --center="{row['focus_lng']:.4f},{row['focus_lat']:.4f}" --coord {coord} \\
  --radius {int(round(row['radius_km'] * 1000))} --theme {themes[0]['key']} \\
  {params_line} --buildings {buildings} \\
  --title "{en}" --subtitle "{subtitle}" \\
  --width {w_in:.3f} --height {h_in:.3f} --dpi {dpi} \\
  --out {out_dir}/{key}/{key}_{radius}km_{size}_{themes[0]['key']}.jpg
```

批量重出整城（在系列根目录执行）：

```bash
export SKILL=/path/to/map-poster
python3 "$SKILL/scripts/build_series.py" {manifest_name} --only {key} --force
```
"""
    path = os.path.join(out_dir, key, "README.md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(readme)
    print("readme", path)


def index_readme(rows, meta, out_dir, themes, manifest_name):
    land = sc.is_landscape
    dpi = int(meta.get("dpi") or sc.DEFAULT_DPI)
    coord = meta.get("coord") or (rows[0].get("coord") if rows else "wgs84")

    def table_row(r):
        w_cm, h_cm = sc.page_cm(r, meta)
        view_w, view_h = sc.view_km(r, meta)
        subtitle = r.get("subtitle") or r.get("country") or meta.get("subtitle") or ""
        return "| %s | %s | `%s/` | %s | %s km | %s %g×%g | %s × %s km | %.4f, %.4f |" % (
            r["en"], r["cn"], r["key"], subtitle, sc.radius_token(r["radius_km"]),
            "横版" if land(r) else "竖版", w_cm, h_cm,
            fmt(view_w), fmt(view_h), r["focus_lng"], r["focus_lat"])

    city_table = "\n".join(table_row(r) for r in rows)
    theme_table = "\n".join(
        "| `%s` | %s | %s | %s |" % (t["key"], t["label"], t["cn"], t["note"])
        for t in themes)
    n_portrait = sum(1 for r in rows if not land(r))
    n_landscape = len(rows) - n_portrait
    image_block = ""
    if os.path.exists(os.path.join(out_dir, "00-cities-overview.jpg")):
        image_block += "![系列总览](00-cities-overview.jpg)\n\n"
    if os.path.exists(os.path.join(out_dir, "00-themes-overview.jpg")):
        image_block += "![样式对照](00-themes-overview.jpg)\n\n"

    rules = meta.get("framing_rules")
    if isinstance(rules, list):
        rules_text = "\n".join("- " + s for s in rules)
    elif rules:
        rules_text = str(rules)
    else:
        rules_text = (
            "- 以城市中心取 52 km 方形范围，z13 拉路网，500 m 网格统计街区道路条数。\n"
            "- 密度掩膜 → 闭运算跨江 → 最大连通块 → 3% 分位裁剪，得到建成区外接框。\n"
            "- 宽高比 ≥ 1.15 用横版，否则竖版；半径按画幅反推并限幅，默认 18–32 km。\n"
            "- 中心取路网密度质心，向行政中心回拉 30%；海湾、半岛、潟湖城市按 100 DPI 试版人工校正。")

    corrections = [r for r in rows if r.get("note")]
    corr_text = ""
    if corrections:
        corr_text = "\n## 人工校正\n\n" + "\n".join(
            "- **%s**：%s" % (r["en"], r["note"]) for r in corrections) + "\n"

    title = meta.get("index_title") or meta.get("title") or "城市地图海报系列"
    p0 = dict(sc.DEFAULT_PARAMS)
    p0.update(meta.get("params") or {})
    if rows:
        p0.update(rows[0].get("params") or {})
    layer_word = ("纯路网无建筑" if str(p0.get("buildings", "off")).lower() == "off"
                  else "含建筑层")
    intro = meta.get("intro") or (
        "OpenStreetMap 矢量瓦片 + matplotlib 程序化生成，非 AI 生图，%s。" % layer_word)
    intro = intro.strip()
    sep = "" if intro.endswith(("。", ".", "！", "!", "？", "?")) else "。"
    coord_note = sc.SUBTITLE_NOTE.get(coord, "坐标在渲染前自动转 WGS-84。")

    text = f"""# {title}

{intro}{sep}共 **{len(rows)} 城 × {len(themes)} 套 = {len(rows) * len(themes)} 张**，{dpi} DPI。{coord_note}

{image_block}## 城市表

| 城市 | 中文 | 目录 | 副标题 | 半径 | 方向 尺寸 cm | 画面约 | 中心（{coord_label(coord)}） |
|---|---|---|---|---|---|---|---|
{city_table}

竖版 {n_portrait} 城、横版 {n_landscape} 城。

## {len(themes)} 套配色

| 主题 key | 名称 | 中文 | 观感 |
|---|---|---|---|
{theme_table}

## 结构

```
{os.path.basename(out_dir)}/
├── 00-cities-overview.jpg        # 系列总览
├── 00-themes-overview.jpg        # 样式对照
├── {manifest_name}               # 取景参数与校正记录
├── README.md
└── <city>/                       # 每城 {len(themes)} 张 + 00-contact-sheet.jpg + README.md
```

## 批量复现

在系列根目录执行（`$SKILL` 指向 map-poster 技能根目录）：

```bash
export SKILL=/path/to/map-poster
python3 "$SKILL/scripts/build_series.py" {manifest_name}                  # 全部，已存在自动跳过
python3 "$SKILL/scripts/build_series.py" {manifest_name} --preview        # 100 DPI 试版
python3 "$SKILL/scripts/build_series.py" {manifest_name} --only {rows[0]['key']} --force
python3 "$SKILL/scripts/make_series_sheets.py" {manifest_name}            # 各城总览 + 系列总览
python3 "$SKILL/scripts/make_series_readmes.py" {manifest_name}           # 重写本索引与各城 README
```

## 取景规则

{rules_text}
{corr_text}"""
    path = os.path.join(out_dir, "README.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("readme", path)


def main():
    ap = argparse.ArgumentParser(description="生成系列索引与每城 README")
    ap.add_argument("manifest", help="城市清单 JSON")
    ap.add_argument("--out", help="输出根目录，默认清单目录或清单里的 out/root")
    ap.add_argument("--themes", nargs="+", help="主题 key，默认清单 themes")
    ap.add_argument("--no-index", action="store_true", help="不写系列索引 README")
    args = ap.parse_args()

    meta, rows = sc.load_manifest(args.manifest)
    out_dir = sc.series_dir(meta, args.manifest, args.out)
    themes = sc.theme_specs(meta, args.themes)
    manifest_name = os.path.basename(os.path.abspath(args.manifest))
    for row in rows:
        city_readme(row, meta, out_dir, themes, manifest_name)
    if not args.no_index:
        index_readme(rows, meta, out_dir, themes, manifest_name)


if __name__ == "__main__":
    main()