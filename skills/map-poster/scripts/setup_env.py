#!/usr/bin/env python3
"""Prepare a cached isolated environment using only the standard library."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent.parent
REQUIREMENTS = ROOT / "requirements.txt"
CHECK = """
import sys,json,importlib.metadata as m
import numpy,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
fig=plt.figure(); fig.canvas.draw(); plt.close(fig)
print(json.dumps({'python':sys.executable,'versions':{p:m.version(p) for p in ('numpy','matplotlib')}}))
"""


def inspect(python):
    result = subprocess.run([str(python), "-c", CHECK], capture_output=True, text=True)
    if result.returncode:
        return None
    try:
        info = json.loads(result.stdout)
        expected = dict(line.split("==") for line in REQUIREMENTS.read_text().splitlines()
                        if line and not line.startswith("#"))
        return info if info["versions"] == expected else None
    except (ValueError, KeyError):
        return None


def main():
    parser = argparse.ArgumentParser(description="准备地图海报 Skill 环境，不修改全局 Python")
    parser.add_argument("--check", action="store_true", help="只检查，不安装")
    parser.add_argument("--index-url", help="指定可信包源")
    parser.add_argument("--wheel-dir", type=Path, help="包含全部依赖的离线 wheel 目录")
    parser.add_argument("--cache-dir", type=Path, help="独立环境缓存目录")
    parser.add_argument("--run", nargs=argparse.REMAINDER, help="运行 scripts 下的脚本及参数")
    args = parser.parse_args()
    if not (3, 11) <= sys.version_info[:2] <= (3, 13):
        parser.error("请使用已有 Python 3.11–3.13，不会自动安装系统软件")
    if args.check and args.run:
        parser.error("--check 不执行业务脚本，请勿与 --run 同用")
    script = None
    if args.run:
        script = (ROOT / "scripts" / args.run[0]).resolve()
        if script.parent != ROOT / "scripts" or script.suffix != ".py" or not script.is_file():
            parser.error("--run 只允许 scripts 下已有的 Python 脚本")
    info = inspect(sys.executable)
    python = Path(sys.executable)
    if not info:
        key = hashlib.sha256(REQUIREMENTS.read_bytes() + sys.version.encode()
                             + sys.executable.encode()).hexdigest()[:16]
        cache = (args.cache_dir or Path(os.environ.get("MAP_POSTER_ENV_CACHE", "~/.cache/map-poster-env"))).expanduser()
        env = cache / key
        python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        info = inspect(python) if python.exists() else None
        if not info and args.check:
            print(json.dumps({"ready": False, "environment": str(env)}, ensure_ascii=False))
            return 1
        if not info:
            if not python.exists():
                venv.EnvBuilder(with_pip=True).create(env)
            command = [str(python), "-m", "pip", "install", "--only-binary=:all:",
                       "--disable-pip-version-check", "--retries", "2", "--timeout", "30",
                       "-r", str(REQUIREMENTS)]
            if args.wheel_dir:
                command += ["--no-index", "--find-links", str(args.wheel_dir.resolve())]
            elif args.index_url:
                command += ["--index-url", args.index_url]
            subprocess.run(command, check=True, stdout=sys.stderr)
            info = inspect(python)
            if not info:
                raise RuntimeError("依赖版本或 Agg 绘图检查失败，未运行业务脚本")
    print(json.dumps({"ready": True, **info}, ensure_ascii=False), flush=True)
    if script:
        return subprocess.run([str(python), str(script), *args.run[1:]]).returncode
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
        print("环境准备失败：%s；请检查 Python 版本、网络/可信包源或离线 wheel。未修改全局环境。" % exc, file=sys.stderr)
        raise SystemExit(1)
