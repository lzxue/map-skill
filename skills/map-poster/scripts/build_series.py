#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_series.py — 按清单批量渲染城市海报系列。

清单格式见 references/series-production.md。默认每城 11 套 Mapiful 配色，
可用清单里的 themes 或 --themes 覆盖。已存在的成品默认跳过，可断点续跑。

示例：
    python3 scripts/build_series.py cities_manifest.json --dry-run
    python3 scripts/build_series.py cities_manifest.json --preview
    python3 scripts/build_series.py cities_manifest.json --only tokyo newyork
    python3 scripts/build_series.py cities_manifest.json --force --themes mp_modern
"""

import argparse
import os
import shlex
import subprocess
import sys
import time

import series_common as sc
import themes as theme_lib

HERE = os.path.dirname(os.path.abspath(__file__))
POSTER = os.path.join(HERE, "poster.py")

# 系列默认渲染参数；清单的 params 和命令行都能覆盖。
DEFAULTS = sc.DEFAULT_PARAMS


def parse_args():
    ap = argparse.ArgumentParser(
        description="按清单批量渲染城市海报系列（默认 Mapiful 11 套）")
    ap.add_argument("manifest", help="城市清单 JSON")
    ap.add_argument("--out", help="输出根目录，默认清单目录或清单里的 out/root")
    ap.add_argument("--themes", nargs="+",
                    help="主题 key，可空格或逗号分隔；默认清单 themes 或 Mapiful 11 套")
    ap.add_argument("--only", nargs="+", default=[], help="只渲染这些城市 key")
    ap.add_argument("--dpi", type=int, help="输出 DPI，默认清单 dpi 或 508")
    ap.add_argument("--preview", action="store_true",
                    help="试版：DPI 降到 100，取景与正式版一致")
    ap.add_argument("--coord", choices=["wgs84", "gcj02", "bd09"],
                    help="覆盖清单坐标系")
    ap.add_argument("--format", default="jpg", choices=["jpg", "png", "pdf", "svg"],
                    help="输出格式，默认 jpg")
    ap.add_argument("--font", help="字体路径；等价于设置 MAP_POSTER_FONT")
    ap.add_argument("--python", help="渲染用的 Python，默认当前解释器")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--force", action="store_true", help="覆盖已有成品")
    group.add_argument("--skip-existing", action="store_true",
                       help="跳过已有成品（默认行为，显式写出便于阅读）")
    ap.add_argument("--dry-run", action="store_true", help="只打印命令，不渲染")
    return ap.parse_args()


def split_themes(values):
    if not values:
        return None
    out = []
    for v in values:
        out.extend(s.strip() for s in v.split(",") if s.strip())
    return out


def merged_params(meta, row):
    params = dict(DEFAULTS)
    params.update(meta.get("params") or {})
    params.update(row.get("params") or {})
    return params


def build_command(row, theme, meta, out_dir, dpi, coord, fmt, python):
    w_in, h_in = sc.inches(row, meta)
    params = merged_params(meta, row)
    radius_m = int(round(row["radius_km"] * 1000))
    subtitle = row.get("subtitle") or row.get("country") or meta.get("subtitle") or ""
    out = sc.poster_path(out_dir, row, theme, meta, fmt)
    cmd = [
        python, POSTER,
        "--center=%s,%s" % (repr(row["focus_lng"]), repr(row["focus_lat"])),
        "--coord", coord,
        "--radius", str(radius_m),
        "--theme", theme,
        "--title", row["en"],
        "--subtitle", subtitle,
        "--width", "%.3f" % w_in,
        "--height", "%.3f" % h_in,
        "--dpi", str(dpi),
        "--format", fmt,
        "--out", out,
    ]
    for key, flag in (
        ("style", "--style"), ("zoom", "--zoom"), ("text_ratio", "--text-ratio"),
        ("text_scale", "--text-scale"), ("road_boost", "--road-boost"),
        ("min_lw", "--min-lw"), ("buildings", "--buildings"),
    ):
        if params.get(key) is not None:
            cmd.extend([flag, str(params[key])])
    if params.get("labels") is not None:
        cmd.extend(["--labels", str(params["labels"])])
    if params.get("fade") is not None:
        cmd.extend(["--fade", str(params["fade"])])
    return cmd, out


def main():
    args = parse_args()
    if not os.path.exists(POSTER):
        raise SystemExit("找不到 poster.py：%s" % POSTER)

    meta, rows = sc.load_manifest(args.manifest)
    out_dir = sc.series_dir(meta, args.manifest, args.out)
    themes = [t["key"] for t in sc.theme_specs(meta, split_themes(args.themes))]
    unknown = [t for t in themes if t not in theme_lib.THEMES]
    if unknown:
        raise SystemExit("没有主题 %s，可选：%s" % (
            ", ".join(unknown), ", ".join(theme_lib.names())))
    only = set(args.only)
    if only:
        missing = only - {r["key"] for r in rows}
        if missing:
            print("警告：清单里没有这些 key：%s" % ", ".join(sorted(missing)))
        rows = [r for r in rows if r["key"] in only]
    if not rows:
        raise SystemExit("没有可渲染的城市")

    dpi = args.dpi or (100 if args.preview else None) \
        or int(meta.get("dpi") or sc.DEFAULT_DPI)
    if args.preview and not args.dpi:
        dpi = 100
    python = args.python or sys.executable

    env = dict(os.environ)
    if args.font:
        env["MAP_POSTER_FONT"] = args.font

    total = len(rows) * len(themes)
    done = skip = fail = 0
    started = time.time()
    print("系列：%s" % (meta.get("title") or os.path.basename(out_dir)))
    print("城市 %d × 主题 %d = %d 张；%d DPI；输出 %s"
          % (len(rows), len(themes), total, dpi, out_dir))
    if args.dry_run:
        print("（dry-run，不写文件）")

    for row in rows:
        coord = args.coord or row.get("coord") or "wgs84"
        city_dir = os.path.join(out_dir, row["key"])
        if not args.dry_run:
            os.makedirs(city_dir, exist_ok=True)
        for theme in themes:
            done += 1
            cmd, out = build_command(row, theme, meta, out_dir, dpi,
                                     coord, args.format, python)
            tag = "[%d/%d]" % (done, total)
            if args.dry_run:
                print("%s %s" % (tag, shlex.join(cmd)))
                continue
            if os.path.exists(out) and os.path.getsize(out) > 0 and not args.force:
                skip += 1
                print("%s SKIP %s" % (tag, out))
                continue
            t0 = time.time()
            proc = subprocess.run(cmd, env=env, capture_output=True, text=True)
            if proc.returncode != 0 or not os.path.exists(out) \
                    or os.path.getsize(out) == 0:
                fail += 1
                print("%s FAIL %s (rc=%d)" % (tag, out, proc.returncode))
                err = (proc.stderr or proc.stdout or "").strip().splitlines()
                for line in err[-8:]:
                    print("    " + line)
                continue
            print("%s OK   %s (%.1fs)" % (tag, out, time.time() - t0))

    elapsed = time.time() - started
    if args.dry_run:
        print("--- dry-run: %d commands ---" % total)
        return 0
    print("--- done: cities=%d themes=%d total=%d ok=%d skip=%d fail=%d "
          "elapsed=%.1fs ---"
          % (len(rows), len(themes), total, total - skip - fail, skip, fail, elapsed))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())