#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mvt.py — 标准 Mapbox Vector Tile 解析器，纯标准库实现。

OpenFreeMap 的 `.pbf` 是标准 MVT（protobuf，可能 gzip 也可能裸流），
一个 tile 里有多层（transportation / building / water / landcover / park ...），
每层 extent 通常 4096。本模块只做「读」，不做写。

对外接口：
  parse(data)                  -> {layer_name: Layer}
  Layer.extent                 -> int，该层量化范围（4096）
  Layer.features               -> [Feature]
  Feature.props                -> dict
  Feature.geom_type            -> 'point' | 'line' | 'polygon'
  Feature.rings                -> [[(x, y), ...]]   tile 局部整数坐标
"""

import gzip

MOVETO, LINETO, CLOSEPATH = 1, 2, 7
GZIP_MAGIC = b"\x1f\x8b"

GEOM_POINT, GEOM_LINE, GEOM_POLYGON = 1, 2, 3
_TYPE_NAME = {GEOM_POINT: "point", GEOM_LINE: "line", GEOM_POLYGON: "polygon"}


# ------------------------------------------------------------------ protobuf
def _varint(buf, pos):
    result = shift = 0
    while True:
        b = buf[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, pos
        shift += 7


def _zigzag(v):
    return (v >> 1) ^ -(v & 1)


def _fields(buf):
    """逐字段产出 (field_id, wire_type, value)。"""
    pos, end = 0, len(buf)
    while pos < end:
        key, pos = _varint(buf, pos)
        fid, wt = key >> 3, key & 7
        if wt == 0:
            val, pos = _varint(buf, pos)
        elif wt == 1:
            val = buf[pos:pos + 8]
            pos += 8
        elif wt == 2:
            ln, pos = _varint(buf, pos)
            val = buf[pos:pos + ln]
            pos += ln
        elif wt == 5:
            val = buf[pos:pos + 4]
            pos += 4
        else:
            raise ValueError("unsupported wire type %d" % wt)
        yield fid, wt, val


def _packed(buf):
    out, pos, end = [], 0, len(buf)
    while pos < end:
        v, pos = _varint(buf, pos)
        out.append(v)
    return out


def _value(buf):
    import struct
    for fid, _wt, val in _fields(buf):
        if fid == 1:
            return val.decode("utf-8", "replace")
        if fid == 2:
            return struct.unpack("<f", val)[0]
        if fid == 3:
            return struct.unpack("<d", val)[0]
        if fid == 4:
            return val - (1 << 64) if val >> 63 else val
        if fid == 5:
            return val
        if fid == 6:
            return _zigzag(val)
        if fid == 7:
            return bool(val)
    return None


# ------------------------------------------------------------------ geometry
def _geometry(cmds):
    """MVT 几何命令流 -> [[(x, y), ...]]（tile 局部整数坐标）。"""
    rings, cur = [], None
    i, x, y = 0, 0, 0
    n = len(cmds)
    while i < n:
        c = cmds[i]
        i += 1
        cid, cnt = c & 0x7, c >> 3
        if cid == MOVETO:
            for _ in range(cnt):
                x += _zigzag(cmds[i])
                y += _zigzag(cmds[i + 1])
                i += 2
                cur = [(x, y)]
                rings.append(cur)
        elif cid == LINETO:
            for _ in range(cnt):
                x += _zigzag(cmds[i])
                y += _zigzag(cmds[i + 1])
                i += 2
                if cur is None:
                    cur = [(x, y)]
                    rings.append(cur)
                else:
                    cur.append((x, y))
        elif cid == CLOSEPATH:
            if cur:
                cur.append(cur[0])
            cur = None
        else:
            raise ValueError("unsupported geometry command %d" % cid)
    return rings


# ------------------------------------------------------------------ 对外
class Feature:
    __slots__ = ("props", "rings", "geom_type", "fid")

    def __init__(self, fid, geom_type, props, rings):
        self.fid = fid
        self.geom_type = geom_type
        self.props = props
        self.rings = rings

    def get(self, key, default=None):
        return self.props.get(key, default)

    def __repr__(self):
        return "<Feature %s %s %r>" % (self.geom_type, self.fid, self.props)


class Layer:
    __slots__ = ("name", "extent", "features")

    def __init__(self, name, extent, features):
        self.name = name
        self.extent = extent
        self.features = features

    def __len__(self):
        return len(self.features)

    def __iter__(self):
        return iter(self.features)


def parse(data):
    """解析一个 MVT 瓦片，返回 {层名: Layer}。"""
    if data[:2] == GZIP_MAGIC:
        data = gzip.decompress(data)
    layers = {}
    for fid, _wt, val in _fields(data):
        if fid != 3:                       # 3 = Tile.layers
            continue
        name, extent = None, 4096
        keys, values, raw_features = [], [], []
        for lf, _lwt, lv in _fields(val):
            if lf == 1:
                name = lv.decode("utf-8", "replace")
            elif lf == 2:
                raw_features.append(lv)
            elif lf == 3:
                keys.append(lv.decode("utf-8", "replace"))
            elif lf == 4:
                values.append(_value(lv))
            elif lf == 5:
                extent = lv
        if not name:
            continue
        feats = []
        for fb in raw_features:
            gfid = gtype = None
            tags, geom = [], []
            for ff, _fwt, fv in _fields(fb):
                if ff == 1:
                    gfid = fv
                elif ff == 2:
                    tags = _packed(fv)
                elif ff == 3:
                    gtype = fv
                elif ff == 4:
                    geom = _packed(fv)
            props = {}
            for i in range(0, len(tags) - 1, 2):
                k = keys[tags[i]] if tags[i] < len(keys) else str(tags[i])
                v = values[tags[i + 1]] if tags[i + 1] < len(values) else None
                props[k] = v
            rings = _geometry(geom) if geom else []
            if not rings:
                continue
            feats.append(Feature(gfid, _TYPE_NAME.get(gtype, "line"), props, rings))
        layers[name] = Layer(name, extent, feats)
    return layers


def load_file(path):
    with open(path, "rb") as fh:
        return parse(fh.read())