#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tiles.py — 矢量瓦片抓取、磁盘缓存、并发下载。

两个数据源，都是免 key 的公开服务，schema 不同（由 source.py 归一化）：

  versatiles   Shortbread schema，建筑要素多（z14 单瓦片上千栋），默认首选
  openfreemap  OpenMapTiles schema，路网/地名更全，作为备用

两者 maxzoom 都是 14 —— 对海报够用：A4 300DPI 覆盖 10km 时每像素约 4m，
z14 在纬度 30° 的量化精度约 0.6m，远高于输出需求。

对外接口：
  SOURCES                     -> 数据源定义
  tile_url(source, z, x, y)   -> 完整 URL
  fetch(source, z, x, y)      -> bytes（带缓存）
  fetch_many(source, tiles)   -> {(z,x,y): bytes}
"""

import os
import hashlib
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import mvt

UA = "map-poster-skill/1.0 (+https://github.com/marceloprates/prettymaps inspired)"
CACHE_DIR = os.environ.get("MAP_POSTER_CACHE") or os.path.expanduser("~/.cache/map-poster")
TIMEOUT = 25
RETRY = 2

SOURCES = {
    "pmtiles": {
        "name": "Protomaps Basemap",
        "schema": "protomaps",
        "maxzoom": 15,
        # 单文件归档，走 HTTP Range 按需取字节，省掉逐瓦片请求的连接开销
        "pmtiles_url": "https://ganos.oss-cn-hangzhou.aliyuncs.com/tmp/xianshu/v3.pmtiles",
        # 备用/分片源：主源取不到该瓦片时按顺序再试。
        # 主源是全球完整归档，通常第一个就命中，多源不会带来额外开销。
        "pmtiles_urls": [
            "https://antsys-max-rs.cn-shanghai-alipay-office.oss-alipay.aliyuncs.com/"
            "%E6%B0%B8%E4%B9%85%E5%9F%BA%E6%9C%AC%E5%86%9C%E7%94%B0/v3.pmtiles",
        ],
        "attribution": "Protomaps · OpenStreetMap contributors",
    },
    "versatiles": {
        "name": "VersaTiles",
        "schema": "shortbread",
        "maxzoom": 14,
        "template": "https://tiles.versatiles.org/tiles/osm/{z}/{x}/{y}",
        "attribution": "VersaTiles · OpenStreetMap contributors",
    },
    "openfreemap": {
        "name": "OpenFreeMap",
        "schema": "openmaptiles",
        "maxzoom": 14,
        "template": "https://tiles.openfreemap.org/planet/20261101_080013_pt/{z}/{x}/{y}.pbf",
        "attribution": "OpenFreeMap · OpenMapTiles · OpenStreetMap contributors",
    },
}

def _configure_sources():
    """Optional JSON configuration; schema/maxzoom remain controlled by the Skill."""
    path = os.environ.get("MAP_POSTER_SOURCES")
    if not path:
        return
    with open(os.path.expanduser(path), encoding="utf-8") as stream:
        config = json.load(stream)
    if not isinstance(config, dict):
        raise ValueError("MAP_POSTER_SOURCES 必须是数据源对象")
    for key, values in config.items():
        if key not in SOURCES or not isinstance(values, dict):
            raise ValueError("未知数据源或无效配置：%s" % key)
        allowed = {"pmtiles_url", "pmtiles_urls"} if key == "pmtiles" else {"template"}
        if set(values) - allowed:
            raise ValueError("只允许覆盖数据源地址：%s" % key)
        for field, value in values.items():
            urls = value if field == "pmtiles_urls" else [value]
            if not isinstance(urls, list) or not all(isinstance(u, str) and u.startswith(("https://", "http://")) for u in urls):
                raise ValueError("数据源地址必须为 HTTP/HTTPS URL")
            if field == "template" and not all("{" + part + "}" in value for part in ("z", "x", "y")):
                raise ValueError("瓦片模板必须包含 {z}/{x}/{y}")
        SOURCES[key].update(values)
        # 覆盖主归档时不要隐式请求原来的备用地址。
        if "pmtiles_url" in values and "pmtiles_urls" not in values:
            SOURCES[key]["pmtiles_urls"] = []


_configure_sources()

_LOCK = threading.Lock()
_STATS = {"hit": 0, "net": 0, "fail": 0}


_ARCHIVES = {}
_ARCHIVE_LOCK = threading.Lock()


def is_pmtiles(source):
    return bool(SOURCES[source].get("pmtiles_url"))


def pmtiles_urls(source):
    """主源 + 备用/分片源，按顺序尝试。"""
    urls = [SOURCES[source]["pmtiles_url"]]
    urls += list(SOURCES[source].get("pmtiles_urls") or [])
    return urls


def archive(source, idx=0, use_cache=True):
    """按需打开 PMTiles 归档并复用（header 只读一次）。"""
    key = (source, pmtiles_urls(source)[idx], use_cache)
    with _ARCHIVE_LOCK:
        arc = _ARCHIVES.get(key)
        if arc is None:
            import pmtiles
            arc = pmtiles.Archive(pmtiles_urls(source)[idx], use_cache=use_cache)
            _ARCHIVES[key] = arc
        return arc


def tile_url(source, z, x, y):
    if is_pmtiles(source):
        return "%s#%d/%d/%d" % (SOURCES[source]["pmtiles_url"], z, x, y)
    return SOURCES[source]["template"].format(z=z, x=x, y=y)


def _cache_path(source, z, x, y):
    identity = hashlib.sha256(SOURCES[source]["template"].encode()).hexdigest()[:16]
    return os.path.join(CACHE_DIR, source, identity, str(z), str(x), "%d.pbf" % y)


def _read_cache(path):
    try:
        with open(path, "rb") as fh:
            data = fh.read()
        if data:
            # 更新 mtime 作为 LRU 依据：缓存文件只写一次、读很多次，
            # 单看写入时间会淘汰掉最热门的城市。
            try:
                os.utime(path, None)
            except OSError:
                pass
        return data or None
    except OSError:
        return None


def _write_cache(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path)


def fetch(source, z, x, y, use_cache=True):
    """取一张瓦片，返回 bytes；空瓦片返回 None。"""
    if is_pmtiles(source):
        # PMTiles 的目录/瓦片缓存由 Archive 内部管理；
        # 主源没命中就依次试备用/分片源
        import pmtiles
        errors = []
        for idx in range(len(pmtiles_urls(source))):
            try:
                data = archive(source, idx, use_cache=use_cache).get_tile(z, x, y)
            except pmtiles.MissingCompressionDependency:
                raise
            except Exception as exc:
                errors.append(str(exc))
                data = None
            if data:
                with _LOCK:
                    _STATS["net"] += 1
                return data
        with _LOCK:
            _STATS["fail"] += 1
        if errors:
            raise RuntimeError("PMTiles 读取失败：" + errors[0])
        return None

    path = _cache_path(source, z, x, y)
    if use_cache:
        data = _read_cache(path)
        if data is not None:
            with _LOCK:
                _STATS["hit"] += 1
            return data

    url = tile_url(source, z, x, y)
    last_err = None
    for attempt in range(RETRY + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                data = resp.read()
            if not data:
                with _LOCK:
                    _STATS["fail"] += 1
                return None
            if use_cache:
                _write_cache(path, data)
            with _LOCK:
                _STATS["net"] += 1
            return data
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                with _LOCK:
                    _STATS["fail"] += 1
                return None
            last_err = exc
        except Exception as exc:            # 超时、连接重置等
            last_err = exc
        time.sleep(0.6 * (attempt + 1))
    with _LOCK:
        _STATS["fail"] += 1
    raise RuntimeError("瓦片下载失败 %s: %s" % (url, last_err))


def fetch_many(source, tiles, workers=8, use_cache=True, progress=None):
    """并发抓取，返回 {(z,x,y): bytes}，失败的瓦片直接跳过。"""
    import pmtiles
    out = {}
    errors = []
    error_lock = threading.Lock()
    tiles = list(tiles)

    def one(t):
        try:
            data = fetch(source, t[0], t[1], t[2], use_cache=use_cache)
        except pmtiles.MissingCompressionDependency:
            raise
        except Exception as exc:
            with error_lock:
                errors.append(str(exc))
            return None
        return (t, data) if data else None

    done = 0
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for res in pool.map(one, tiles):
            done += 1
            if res:
                out[res[0]] = res[1]
            if progress and (done % 8 == 0 or done == len(tiles)):
                progress(done, len(tiles))
    if errors:
        message = "%d/%d 张瓦片读取发生错误：%s" % (len(errors), len(tiles), errors[0])
        if not out:
            raise RuntimeError(message)
        print("警告：" + message + "；地图可能不完整。", file=sys.stderr)
    return out


def parse_tiles(blobs, schema, z):
    """把瓦片字典解析成 [(tile, layers)]，方便上层做坐标换算。"""
    out = []
    for tile, data in blobs.items():
        try:
            layers = mvt.parse(data)
        except Exception:
            continue
        if layers:
            out.append((tile, layers))
    return out


def stats():
    return dict(_STATS)


def clear_cache():
    import shutil
    shutil.rmtree(CACHE_DIR, ignore_errors=True)


# ------------------------------------------------------------------ 缓存容量（LRU）
# 单城市在 z15 下约 500MB，服务化后磁盘很快见底，所以按容量上限做 LRU 淘汰。
# 依据是 mtime —— 读缓存时会 os.utime 刷新，所以它近似「最近使用时间」。
CACHE_MAX_MB = int(os.environ.get("MAP_POSTER_CACHE_MAX_MB") or 2048)
PRUNE_INTERVAL = float(os.environ.get("MAP_POSTER_CACHE_PRUNE_SEC") or 600)

_PRUNE_LOCK = threading.Lock()
_PRUNE_STATE = {"last": 0.0, "result": None}


def cache_usage():
    """统计缓存占用，返回 (文件数, 字节数)。"""
    count = size = 0
    for root, _dirs, names in os.walk(CACHE_DIR):
        for name in names:
            try:
                size += os.stat(os.path.join(root, name)).st_size
                count += 1
            except OSError:
                pass
    return count, size


def prune_cache(max_mb=None, target=0.9):
    """超出容量上限时按最久未用淘汰，降到上限的 target 比例。

    target 留出余量，避免每次出图都刚好越界再淘汰一轮。
    """
    cap = int(max_mb if max_mb is not None else CACHE_MAX_MB) * 1024 * 1024
    entries = []
    total = 0
    for root, _dirs, names in os.walk(CACHE_DIR):
        for name in names:
            path = os.path.join(root, name)
            try:
                st = os.stat(path)
            except OSError:
                continue
            entries.append((max(st.st_mtime, st.st_atime), st.st_size, path))
            total += st.st_size

    result = {"before_mb": round(total / 1048576, 1), "after_mb": None,
              "removed": 0, "cap_mb": cap // 1048576, "skipped": True}
    if total <= cap:
        result["after_mb"] = result["before_mb"]
        return result

    result["skipped"] = False
    entries.sort(key=lambda e: e[0])          # 最久未用在前
    floor = int(cap * target)
    for _ts, size, path in entries:
        if total <= floor:
            break
        try:
            os.unlink(path)
            total -= size
            result["removed"] += 1
        except OSError:
            pass

    # 清掉淘汰后留下的空目录
    for root, dirs, names in os.walk(CACHE_DIR, topdown=False):
        if root == CACHE_DIR or names:
            continue
        try:
            if not os.listdir(root):
                os.rmdir(root)
        except OSError:
            pass

    result["after_mb"] = round(total / 1048576, 1)
    return result


def maybe_prune_cache(max_mb=None, interval=None, background=True):
    """限频 + 后台线程执行淘汰，不阻塞出图。返回本次是否触发。"""
    now = time.time()
    gap = PRUNE_INTERVAL if interval is None else interval
    with _PRUNE_LOCK:
        if now - _PRUNE_STATE["last"] < gap:
            return None
        _PRUNE_STATE["last"] = now

    def run():
        try:
            _PRUNE_STATE["result"] = prune_cache(max_mb)
        except Exception:
            pass

    if background:
        threading.Thread(target=run, daemon=True).start()
        return True
    run()
    return True


def cache_info():
    """缓存现状，给运维和 /health 用。"""
    count, size = cache_usage()
    return {
        "dir": CACHE_DIR,
        "files": count,
        "size_mb": round(size / 1048576, 1),
        "max_mb": CACHE_MAX_MB,
        "last_prune": _PRUNE_STATE["result"],
    }
