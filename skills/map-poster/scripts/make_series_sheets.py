#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_series_sheets.py — 生成每城 N 套总览、系列总览与样式对照图。

用法：
    python3 scripts/make_series_sheets.py cities_manifest.json
    python3 scripts/make_series_sheets.py cities_manifest.json --only tokyo
    python3 scripts/make_series_sheets.py cities_manifest.json --sample tokyo

依赖 Pillow（随 matplotlib 一起安装）。
"""

import argparse
import os
import sys

import series_common as sc

BG = "#101519"
INK = "#E8EFEC"
DIM = "#93A39C"


def centered(dr, cx, y, text, fnt, fill):
    dr.text((cx - dr.textlength(text, font=fnt) / 2, y), text, font=fnt, fill=fill)


def scaled(path, max_w, max_h):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(path)
    im.thumbnail((max_w, max_h), Image.LANCZOS)
    return im


def grid_sheet(items, cols, cell_w, cell_h, out, title, subtitle,
               font_path=None, label_h=52):
    """items = [(path, line1, line2)]，等宽网格。"""
    from PIL import Image, ImageDraw
    ims = [scaled(p, cell_w - 26, cell_h) for p, _, _ in items]
    chunks = [items[i:i + cols] for i in range(0, len(items), cols)]
    row_h = [max(im.height for im in ims[i:i + cols]) + label_h
             for i in range(0, len(items), cols)]
    width = 26 * 2 + cols * cell_w + (cols - 1) * 16
    height = 26 * 2 + 96 + sum(row_h) + (len(chunks) - 1) * 16
    sheet = Image.new("RGB", (width, height), BG)
    dr = ImageDraw.Draw(sheet)
    dr.text((26, 26), title, font=sc.load_font(30, font_path), fill=INK)
    dr.text((26, 64), subtitle, font=sc.load_font(16, font_path), fill=DIM)
    y = 26 + 96
    for r, chunk in enumerate(chunks):
        for c, (path, l1, l2) in enumerate(chunk):
            im = ims[r * cols + c]
            x = 26 + c * (cell_w + 16)
            sheet.paste(im, (x + (cell_w - im.width) // 2, y))
            cx = x + cell_w // 2
            centered(dr, cx, y + im.height + 8, l1,
                     sc.load_font(16, font_path), INK)
            if l2:
                centered(dr, cx, y + im.height + 30, l2,
                         sc.load_font(13, font_path), DIM)
        y += row_h[r] + 16
    sheet.save(out, quality=90)
    print("sheet", out, sheet.size)


def city_sheet(row, meta, out_dir, themes, font_path=None):
    items = []
    for t in themes:
        path = sc.poster_path(out_dir, row, t["key"], meta)
        if not os.path.exists(path):
            print("缺少 %s，跳过该城总览" % path)
            return
        items.append((path, t["label"], t["cn"]))
    w_cm, h_cm = sc.page_cm(row, meta)
    sub = "半径 %s km · %s · 画幅 %g × %g cm · 纯路网" % (
        sc.radius_token(row["radius_km"]),
        "横版" if sc.is_landscape(row) else "竖版", w_cm, h_cm)
    out = os.path.join(out_dir, row["key"], "00-contact-sheet.jpg")
    grid_sheet(items, 4, 330, 400, out,
               "%s · %d 套" % (row["en"], len(items)), sub, font_path)


def band(dr, sheet, rows, y, height, caption, out_dir, meta, cover,
         font_path=None, per_row=5):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    first = True
    for i in range(0, len(rows), per_row):
        chunk = rows[i:i + per_row]
        ims = []
        for row in chunk:
            path = sc.poster_path(out_dir, row, cover, meta)
            if not os.path.exists(path):
                break
            im = Image.open(path)
            w = round(height * im.width / im.height)
            ims.append(im.resize((w, height), Image.LANCZOS))
        if len(ims) != len(chunk) or not ims:
            print("缺少 %s 封面图，跳过系列总览" % cover)
            return None
        total = sum(im.width for im in ims) + 22 * (len(ims) - 1)
        x = max(26, (sheet.width - total) // 2)
        if first:
            dr.text((x, y), caption, font=sc.load_font(15, font_path), fill=DIM)
            first = False
        top = y + 26
        for row, im in zip(chunk, ims):
            sheet.paste(im, (x, top))
            cx = x + im.width // 2
            centered(dr, cx, top + height + 10, row["en"],
                     sc.load_font(21, font_path), INK)
            tag = " · ".join(v for v in (
                "%s km" % sc.radius_token(row["radius_km"]),
                row.get("country") or "",
                "LANDSCAPE" if sc.is_landscape(row) else "PORTRAIT") if v)
            centered(dr, cx, top + height + 38, tag,
                     sc.load_font(12, font_path), DIM)
            x += im.width + 22
        y = top + height + 62 + 14
    return y


def series_overview(rows, meta, out_dir, themes, font_path=None):
    from PIL import Image, ImageDraw
    cover = meta.get("cover_theme") or themes[0]["key"]
    portrait = [r for r in rows if not sc.is_landscape(r)]
    landscape = [r for r in rows if sc.is_landscape(r)]
    per_p, per_l = 6, 5
    hp, hl = 300, 238
    wp = min(len(portrait), per_p) * (hp * 5 / 7) + 22 * (min(len(portrait), per_p) - 1)
    wl = min(len(landscape), per_l) * (hl * 7 / 5) + 22 * (min(len(landscape), per_l) - 1)
    width = int(max(wp, wl, 760)) + 60
    rp = (len(portrait) + per_p - 1) // per_p
    rl = (len(landscape) + per_l - 1) // per_l
    height = int(30 + 110 + rp * (26 + hp + 62 + 14) + (16 if rp and rl else 0)
                 + rl * (26 + hl + 62 + 14) + 20)
    sheet = Image.new("RGB", (width, height), BG)
    dr = ImageDraw.Draw(sheet)
    title = (meta.get("title") or "CITY MAP POSTERS").upper()
    dr.text((30, 26), "%s · %d %s" % (
                title, len(rows), "CITY" if len(rows) == 1 else "CITIES"),
            font=sc.load_font(34, font_path), fill=INK)
    w_cm, h_cm = sc.page_cm(rows[0], meta)
    size_tokens = []
    for r in rows:
        rw, rh = sc.page_cm(r, meta)
        tok = "%g × %g" % (rw, rh)
        if tok not in size_tokens:
            size_tokens.append(tok)
    size_text = " / ".join(size_tokens) + " cm"
    dpi = int(meta.get("dpi") or sc.DEFAULT_DPI)
    sub = meta.get("subtitle") or (
        "OSM 矢量路网程序化生成 · %s · %d DPI" % (size_text, dpi))
    dr.text((30, 72), sub, font=sc.load_font(16, font_path), fill=DIM)
    y = 30 + 110
    if portrait:
        y = band(dr, sheet, portrait, y, hp,
                 "PORTRAIT %g × %g cm · %d" % (min(w_cm, h_cm), max(w_cm, h_cm),
                                               len(portrait)),
                 out_dir, meta, cover, font_path, per_p)
        if y is None:
            return
    if landscape:
        y = band(dr, sheet, landscape, y + (16 if portrait else 0), hl,
                 "LANDSCAPE %g × %g cm · %d" % (max(w_cm, h_cm), min(w_cm, h_cm),
                                                len(landscape)),
                 out_dir, meta, cover, font_path, per_l)
        if y is None:
            return
    out = os.path.join(out_dir, "00-cities-overview.jpg")
    sheet.save(out, quality=90)
    print("overview", out, sheet.size)


def themes_overview(row, meta, out_dir, themes, font_path=None):
    items = [(sc.poster_path(out_dir, row, t["key"], meta),
              "%s · %s" % (t["label"], t["cn"]) if t["cn"] else t["label"], "")
             for t in themes]
    out = os.path.join(out_dir, "00-themes-overview.jpg")
    grid_sheet(items, 4, 340, 340, out,
               "%d 套样式 · %s" % (len(items), row["en"]),
               "同一取景、同一线宽，只换配色", font_path, label_h=36)


def pick_sample(rows, meta, out_dir, themes, wanted=None):
    if wanted:
        hit = next((r for r in rows if r["key"] == wanted), None)
        if hit:
            return hit
        print("警告：没有 key=%s，改用第一个完整城市" % wanted)
    order = ([meta["sample"]] if meta.get("sample") else []) + [r["key"] for r in rows]
    for key in order:
        row = next((r for r in rows if r["key"] == key), None)
        if not row:
            continue
        if all(os.path.exists(sc.poster_path(out_dir, row, t["key"], meta))
               for t in themes):
            return row
    return None


def main():
    ap = argparse.ArgumentParser(description="生成系列总览与每城 N 套总览")
    ap.add_argument("manifest", help="城市清单 JSON")
    ap.add_argument("--out", help="输出根目录，默认清单目录或清单里的 out/root")
    ap.add_argument("--themes", nargs="+", help="主题 key，默认清单 themes")
    ap.add_argument("--only", nargs="+", default=[], help="只为这些城市生成总览")
    ap.add_argument("--sample", help="样式对照用的城市 key")
    ap.add_argument("--font", help="字体路径；默认 MAP_POSTER_FONT 或系统字体")
    ap.add_argument("--no-city-sheets", action="store_true", help="不生成各城总览")
    ap.add_argument("--no-overview", action="store_true", help="不生成系列总览")
    args = ap.parse_args()

    sc.require_pillow()
    meta, rows = sc.load_manifest(args.manifest)
    out_dir = sc.series_dir(meta, args.manifest, args.out)
    themes = sc.theme_specs(meta, args.themes)
    if args.only:
        rows = [r for r in rows if r["key"] in set(args.only)]
        if not rows:
            raise SystemExit("没有匹配的城市")

    if not args.no_city_sheets:
        for row in rows:
            city_sheet(row, meta, out_dir, themes, args.font)
    if not args.no_overview:
        series_overview(rows, meta, out_dir, themes, args.font)
        sample = pick_sample(rows, meta, out_dir, themes, args.sample)
        if sample:
            themes_overview(sample, meta, out_dir, themes, args.font)
        else:
            print("没有一座城市集齐全部主题，跳过样式对照图")


if __name__ == "__main__":
    main()