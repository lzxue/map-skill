#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pmtiles.py — PMTiles v3 单文件瓦片归档的 HTTP Range 读取。

PMTiles 把整个星球的所有瓦片塞进一个文件，按目录索引 + HTTP Range 按需取字节，
省掉逐瓦片请求的连接开销，单个源也能命中 CDN 缓存，比逐瓦片 .pbf 快。

文件结构（v3）：
    [127B header][root directory][metadata][leaf directories][tile data]

对外接口：
    Archive(url)            -> 打开并读 header
    .metadata()             -> dict（含 vector_layers / attribution）
    .get_tile(z, x, y)      -> bytes（已解压的 MVT）或 None
    .info()                 -> header 摘要
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request

UA = "map-poster-skill/1.1 (+pmtiles)"
TIMEOUT = 30
RETRY = 2

HEADER_LEN = 127
MAGIC = b"PMTiles"

# internal_compression / tile_compression
COMP_NONE, COMP_GZIP, COMP_BROTLI, COMP_ZSTD = 1, 2, 3, 4


class MissingCompressionDependency(RuntimeError):
    """A dependency error, not an empty tile or transient network failure."""

# tile_type
TYPE_MVT, TYPE_PNG, TYPE_JPEG, TYPE_WEBP, TYPE_AVIF = 1, 2, 3, 4, 5


# ------------------------------------------------------------------ 变长整数
def _varint(buf, pos):
    """解一个 protobuf 风格 varint，返回 (值, 新位置)。"""
    result = shift = 0
    while True:
        b = buf[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            return result, pos
        shift += 7


# ------------------------------------------------------------------ Hilbert 索引
def zxy_to_tile_id(z, x, y):
    """(z,x,y) -> PMTiles tile_id（各层 4^z 累加 + 层内 Hilbert 距离）。"""
    if z == 0:
        return 0
    acc = 0
    for tz in range(z):
        acc += (1 << tz) * (1 << tz)
    n = 1 << z
    rx = ry = d = 0
    tx, ty = x, y
    s = n >> 1
    while s > 0:
        rx = 1 if (tx & s) else 0
        ry = 1 if (ty & s) else 0
        d += s * s * ((3 * rx) ^ ry)
        # 旋转
        if ry == 0:
            if rx == 1:
                tx = s - 1 - tx
                ty = s - 1 - ty
            tx, ty = ty, tx
        s >>= 1
    return acc + d


def tile_id_to_zxy(tile_id):
    """tile_id -> (z,x,y)，反解用于校验。"""
    acc = 0
    z = 0
    while True:
        num = (1 << z) * (1 << z)
        if tile_id < acc + num:
            break
        acc += num
        z += 1
    d = tile_id - acc
    n = 1 << z
    x = y = 0
    t = d
    s = 1
    while s < n:
        rx = 1 & (t >> 1)
        ry = 1 & (t ^ rx)
        # 旋转
        if ry == 0:
            if rx == 1:
                x = s - 1 - x
                y = s - 1 - y
            x, y = y, x
        x += s * rx
        y += s * ry
        t >>= 2
        s <<= 1
    return z, x, y


# ------------------------------------------------------------------ 目录解析
def _parse_directory(data):
    """解压后的目录 -> [(tile_id, run_length, length, offset)]。

    run_length == 0 表示这一项指向 leaf directory（length/offset 是子目录位置）。
    """
    num, pos = _varint(data, 0)
    ids, run_lengths, lengths, offsets = [], [], [], []
    last = 0
    for _ in range(num):
        v, pos = _varint(data, pos)
        last += v
        ids.append(last)
    for _ in range(num):
        v, pos = _varint(data, pos)
        run_lengths.append(v)
    for _ in range(num):
        v, pos = _varint(data, pos)
        lengths.append(v)
    for i in range(num):
        v, pos = _varint(data, pos)
        # 0 表示与上一项紧邻（上一项末尾即本项起点）
        offsets.append((offsets[-1] + lengths[i - 1]) if (v == 0 and i > 0) else v - 1)
    return list(zip(ids, run_lengths, lengths, offsets))


def _decompress(data, comp):
    if comp == COMP_NONE:
        return data
    if comp == COMP_GZIP:
        return gzip.decompress(data)
    if comp == COMP_BROTLI:
        try:
            import brotli
            return brotli.decompress(data)
        except ImportError:
            raise MissingCompressionDependency("该 PMTiles 使用 Brotli 压缩，当前运行环境缺少 brotli；请由 Agent 在同一隔离环境中安装 Brotli，或改用 gzip 数据源。") from None
    if comp == COMP_ZSTD:
        try:
            import zstandard
            return zstandard.ZstdDecompressor().decompress(data)
        except ImportError:
            raise MissingCompressionDependency("该 PMTiles 使用 Zstd 压缩，当前运行环境缺少 zstandard；请由 Agent 在同一隔离环境中安装 zstandard，或改用 gzip 数据源。") from None
    raise RuntimeError("未知压缩方式 %r" % comp)


def _atomic_write(path, data):
    """原子写缓存文件。

    临时文件名带 pid + 线程号：多进程/多线程同时抓同一块瓦片时，固定名 .tmp
    会互相覆盖，先 rename 的那个成功、后一个就 ENOENT。撞名时直接认输即可，
    因为目标文件已经由另一个写入者放好了。
    """
    tmp = "%s.%d.%d.tmp" % (path, os.getpid(), threading.get_ident())
    try:
        with open(tmp, "wb") as fh:
            fh.write(data)
        os.replace(tmp, path)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass


# ------------------------------------------------------------------ 归档
class Archive:
    def __init__(self, url, cache_dir=None, use_cache=True):
        self.url = url
        self.use_cache = use_cache
        self._lock = threading.Lock()
        self._hits = 0
        self._net = 0
        self._range_bytes = 0
        self._leaf_cache = {}
        # 用稳定哈希做缓存目录名：内置 hash() 对字符串是随机化的，
        # 每次进程启动值都不同，会导致缓存永远命中不了。
        key = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
        base = cache_dir or os.environ.get("MAP_POSTER_CACHE") \
            or os.path.expanduser("~/.cache/map-poster")
        self.tile_cache = os.path.join(base, "pmtiles", key)
        self._read_header()

    # -- HTTP Range -------------------------------------------------
    def _range(self, start, length):
        end = start + length - 1
        last = None
        for attempt in range(RETRY + 1):
            try:
                req = urllib.request.Request(
                    self.url, headers={"User-Agent": UA, "Range": "bytes=%d-%d" % (start, end)})
                with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                    if resp.status != 206:
                        raise RuntimeError("数据源不支持 HTTP Range（需要 206 响应），已停止读取以避免下载整个归档")
                    data = resp.read(length + 1)
                if len(data) != length:
                    raise RuntimeError("Range 返回长度不符 %d != %d" % (len(data), length))
                with self._lock:
                    self._net += 1
                    self._range_bytes += length
                return data
            except urllib.error.HTTPError as exc:
                if exc.code == 416:            # 越界
                    return b""
                last = exc
            except Exception as exc:           # noqa: BLE001
                last = exc
            time.sleep(0.5 * (attempt + 1))
        raise RuntimeError("PMTiles Range 读取失败 %s [%d+%d]: %s"
                           % (self.url, start, length, last))

    # -- header -----------------------------------------------------
    def _read_header(self):
        import struct
        d = self._range(0, HEADER_LEN)
        if d[:7] != MAGIC:
            raise RuntimeError("不是 PMTiles 文件：magic=%r" % d[:7])
        self.version = d[7]
        if self.version != 3:
            raise RuntimeError("只支持 PMTiles v3，当前 v%d" % self.version)
        (self.root_off, self.root_len, self.meta_off, self.meta_len,
         self.leaf_off, self.leaf_len, self.data_off, self.data_len) = struct.unpack("<8Q", d[8:72])
        (self.addressed_tiles, self.tile_entries,
         self.tile_contents) = struct.unpack("<3Q", d[72:96])
        self.clustered = d[96]
        self.internal_comp = d[97]
        self.tile_comp = d[98]
        self.tile_type = d[99]
        self.min_zoom, self.max_zoom = d[100], d[101]
        self.min_lon, self.min_lat, self.max_lon, self.max_lat = \
            [v / 1e7 for v in struct.unpack("<4i", d[102:118])]
        self.center_zoom = d[118]
        self.center_lon, self.center_lat = [v / 1e7 for v in struct.unpack("<2i", d[119:127])]
        self.root_dir = _parse_directory(
            _decompress(self._range(self.root_off, self.root_len), self.internal_comp))

    def info(self):
        return {
            "url": self.url, "version": self.version,
            "zoom": [self.min_zoom, self.max_zoom],
            "tile_type": self.tile_type, "tile_comp": self.tile_comp,
            "tiles": self.addressed_tiles, "contents": self.tile_contents,
            "bbox": [self.min_lon, self.min_lat, self.max_lon, self.max_lat],
            "root_entries": len(self.root_dir),
        }

    # -- metadata ---------------------------------------------------
    def metadata(self):
        if not self.meta_len:
            return {}
        raw = _decompress(self._range(self.meta_off, self.meta_len), self.internal_comp)
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:                      # noqa: BLE001
            return {}

    # -- 查找 -------------------------------------------------------
    @staticmethod
    def _lookup(entries, tile_id):
        """在有序目录里找覆盖 tile_id 的项。

        run_length > 0  -> 覆盖 [tid, tid+run) 的瓦片项
        run_length == 0 -> 叶子目录指针，覆盖到下一项的 tid 之前
        """
        lo, hi = 0, len(entries) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            tid, run = entries[mid][0], entries[mid][1]
            if run > 0:
                upper = tid + run
            else:
                upper = entries[mid + 1][0] if mid + 1 < len(entries) else float("inf")
            if tile_id < tid:
                hi = mid - 1
            elif tile_id >= upper:
                lo = mid + 1
            else:
                return entries[mid]
        return None

    def _leaf(self, offset, length):
        """叶子目录：内存 + 磁盘两级缓存。

        一个 123GB 的归档有几十万个 leaf 目录，每个进程重启都重新拉一遍
        会拖慢二次出图（目录请求比瓦片请求还多），所以落盘缓存。
        """
        k = (offset, length)
        with self._lock:
            hit = self._leaf_cache.get(k)
        if hit is not None:
            return hit

        path = os.path.join(self.tile_cache, "_leaf", "%d_%d.bin" % (offset, length))
        d = None
        if self.use_cache:
            try:
                with open(path, "rb") as fh:
                    d = _parse_directory(fh.read())
                try:
                    os.utime(path, None)         # 刷新 mtime，供 LRU 淘汰判断
                except OSError:
                    pass
            except OSError:
                d = None

        if d is None:
            raw = _decompress(self._range(offset, length), self.internal_comp)
            d = _parse_directory(raw)
            if self.use_cache:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                _atomic_write(path, raw)

        with self._lock:
            self._leaf_cache[k] = d
        return d

    def _cache_path(self, z, x, y):
        return os.path.join(self.tile_cache, str(z), str(x), "%d.pbf" % y)

    def get_tile(self, z, x, y):
        """取一张瓦片，返回解压后的 MVT bytes；不存在返回 None。"""
        path = self._cache_path(z, x, y)
        if self.use_cache:
            try:
                with open(path, "rb") as fh:
                    data = fh.read()
                if data:
                    with self._lock:
                        self._hits += 1
                    try:
                        os.utime(path, None)     # 刷新 mtime，供 LRU 淘汰判断
                    except OSError:
                        pass
                    return data
            except OSError:
                pass

        tile_id = zxy_to_tile_id(z, x, y)
        entries = self.root_dir
        entry = None
        for _ in range(8):                     # 最多下钻 8 层
            e = self._lookup(entries, tile_id)
            if e is None:
                return None
            if e[1] != 0:
                entry = e
                break
            # leaf 指针的 offset 是相对 leaf_directories 段的
            entries = self._leaf(self.leaf_off + e[3], e[2])
        if entry is None:
            return None

        tid, _run, length, offset = entry
        data = _decompress(self._range(self.data_off + offset, length), self.tile_comp)
        if self.use_cache and data:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            _atomic_write(path, data)
        return data or None

    def stats(self):
        return {"hit": self._hits, "net": self._net, "range_bytes": self._range_bytes}
