# 数据链路：瓦片、schema、缓存

## 为什么不用 osmnx / Overpass

maptoposter 和 prettymaps 都靠 osmnx 从 Overpass 取数据。实测这台机器上：

| 端点 | 结果 |
| --- | --- |
| `overpass-api.de` | 502 / 超时 |
| `overpass.kumi.systems` | 超时 |
| `overpass.private.coffee` | 超时 |
| `overpass.osm.jp` / `z.overpass-api.de` / `maps.mail.ru` | 超时 |
| `overpass.osm.ch` | 通，但只覆盖瑞士（查中国返回 0 条） |
| `nominatim.openstreetmap.org` | 超时 |

所以地理编码改成内置离线城市库，数据改成公开矢量瓦片。附带的好处是快：
同样一张 A4 300DPI 的图，Overpass 路线要几十秒到几分钟，瓦片路线首次 6–15 秒、
有缓存后 1 秒内。

## 三个数据源

```python
# tiles.py
SOURCES = {
    "pmtiles": {
        "schema": "protomaps",
        "maxzoom": 15,
        "pmtiles_url": "https://ganos.oss-cn-hangzhou.aliyuncs.com/tmp/xianshu/v3.pmtiles",
    },
    "versatiles": {
        "schema": "shortbread",
        "maxzoom": 14,
        "template": "https://tiles.versatiles.org/tiles/osm/{z}/{x}/{y}",
    },
    "openfreemap": {
        "schema": "openmaptiles",
        "maxzoom": 14,
        "template": "https://tiles.openfreemap.org/planet/20261101_080013_pt/{z}/{x}/{y}.pbf",
    },
}
```

三者都免 key。`pmtiles` 是单文件归档（123GB，Protomaps Basemap，z0–15），
按 HTTP Range 只取需要的字节；另两个逐瓦片下载。

| | PMTiles（Protomaps） | VersaTiles（Shortbread） | OpenFreeMap（OpenMapTiles） |
| --- | --- | --- | --- |
| maxzoom | **15** | 14 | 14 |
| 传输 | 单文件 Range | 逐瓦片 | 逐瓦片 |
| z14 单瓦片建筑 | 上千栋 | 1885 栋 | 39 栋 |
| 杭州 z14 冷启动 | **6.6s** | 11.9s | — |
| 结论 | **默认用它** | 备选，两种风格都能画 | 只适合 `poster` 风格 |

OpenFreeMap 在 z14 对建筑做了激进简化（只保留大地块），所以 `block` 风格必须用
PMTiles 或 VersaTiles。

### PMTiles 读取要点

单文件归档的结构是 `[127B header][root dir][metadata][leaf dirs][tile data]`，
`pmtiles.py` 实现了 v3 协议，踩过的三个坑：

1. **leaf 指针的 offset 是相对 `leaf_directories` 段的**，要加 `leaf_off` 才是文件偏移；
   瓦片的 offset 同理要加 `data_off`。
2. **目录里 offset 字段为 0 表示「紧接上一项」**，要累加 `lengths[i-1]`，不是 `lengths[-1]`。
3. **缓存目录名必须用稳定哈希**。Python 内置 `hash()` 对字符串做了随机化，
   每次进程启动值都不同，会导致缓存目录每次新建、永远命中不了
   （表现为"第二次出图比第一次还慢"）。现在用 `sha1(url)[:16]`。

叶子目录也单独落盘缓存：一个 123GB 归档有几十万个 leaf，每次进程重启重拉一遍，
目录请求数会比瓦片请求还多。修好后杭州 z15 二次出图从 11.2s 降到 2.7s。

## 为什么 z14 / z15 够用

一张 z14 瓦片边长 2446m，量化到 4096 单位 → 每单位约 0.6m。
A4 300DPI 覆盖 10km 视野时每像素约 4m。也就是说**瓦片精度比输出精度高 6 倍**，
不存在"放大后看到锯齿"的问题。限制不在精度，而在建筑要素的简化程度。

PMTiles 还能到 z15（1223m/瓦片，约 0.3m/单位），`--radius` 3000 以下会自动选到，
街区肌理的建筑轮廓更完整。

## 图层映射

`source.py` 把两套 schema 归一化成同一个 `Scene`：

```
Scene.roads          [(kind, [(x, y), ...])]        道路中心线（米坐标）
Scene.water_polygons [(kind, [ring, ...])]          水面（含洞）
Scene.water_lines    [(kind, [(x, y), ...])]        河流运河
Scene.land           [(kind, [ring, ...])]          地块：green / urban
Scene.sites          [(kind, [ring, ...])]          学校医院停车场等
Scene.buildings      [[ring, ...]]                  建筑轮廓
Scene.places         [(name, kind, (x, y), pop)]    地名标注点
Scene.street_labels  [(name, kind, [(x, y), ...])]  路名（当前不画）
```

### Protomaps → Scene（默认源）

属性统一带 `pmap:` 前缀，这一点和另两套 schema 差别最大。

| Protomaps 层 | 进 Scene 的哪 | 说明 |
| --- | --- | --- |
| `roads` | `roads` + `street_labels` | `pmap:kind_detail`（trunk/primary/residential/…）正好落在 `ROAD_ALIAS` 上；带 `name` 的同时进路名 |
| `water` | `water_polygons` | 只取 polygon |
| `physical_line` | `water_lines` | 只取 river / stream / canal / ditch / drain |
| `landuse` / `natural` / `landcover` | `land` | 细分成 **7 类**，见下表 |
| `buildings` | `buildings` | z15 下建筑轮廓更完整；同时记录 `fid` 供哈希分色 |
| `places` | `places` | 优先 `name:zh` → `name` → `name:latin` |
| `transit` | `roads`（rail） | 地铁/轻轨按轨道线画 |
| `boundaries` `pois` `earth` `physical_point` | 丢弃 | 海报不需要 |

地块按 `pmap:kind` 细分成 **7 类**，每类一个底色。只有一个 `green` 时整片绿地糊成一色，
分层后林地、草地、农田、荒地才分得开（分类表对齐 dituhui-map-creator 的 `STREET_SETTINGS`）：

| Scene 里的 kind | 收录的 pmap:kind | 典型对象 |
| --- | --- | --- |
| `wood` | forest / wood / nature_reserve / national_park / tree_row / protected_area | 林地、保护区 |
| `green` | grass / grassland / meadow / scrub / heath / wetland / park / garden / zoo / playground / pitch / golf_course / cemetery … | 草地、公园、球场 |
| `farm` | farmland / farm / farmyard / plant_nursery | 农田 |
| `barren` | sand / beach / bare_rock / scree / desert / dune | 沙滩、裸岩 |
| `glacier` | glacier / ice / ice_shelf | 冰川 |
| `urban` | residential / commercial / industrial / school / hospital / university / stadium / railway / **pedestrian** … | 建成区、校园、广场 |
| `site` | 停车场、工地、学校医院等场地 | — |

按上表从上到下匹配，`forest` 同时属于林地与绿地时归 `wood`。

**`pedestrian` 必须归到 `urban`**：故宫三大殿广场、步行街都是这一类，丢掉的话整片广场是白底。

## 建筑颜色与街区填色

建筑可以统一一个颜色，也可以按主题的 `building_cmap` 取色。Mapiful 11 套没有配置
`building_cmap`，统一用单色 `building`；`blocks` 的调色板也复用这个字段。

`blocks` 默认不画建筑，走「路网围合街区」填色：`_street_fill_rgb()` 把
`street_fill_kinds` 里的道路用 PIL 栅格化成墙，`_label_free()` 用逐行游程 + 并查集
做四邻接连通域，得到一个个封闭街区，再按街区包围盒中心所在的
`street_fill_grid_m` 网格从 `building_cmap` 取色。填的是街区/园区/公园这一级围栏，
没有建筑轮廓的空地也会被填满；需要建筑纹理时再显式 `--buildings on` 叠加。

叠加建筑时仍可按空间网格聚类取色，相邻建筑共享同一颜色：

```python
# draw.py
def _building_colors(scene, theme):
    cmap = theme.get("building_cmap")
    ids = getattr(scene, "building_ids", None)
    if not cmap or not ids or len(ids) != len(scene.buildings):
        return _tone(theme["building"], theme, theme.get("tone_building", 0.26))
    grid = theme.get("building_grid_m")      # 1600 米，相邻建筑同色
    skip = float(theme.get("building_skip") or 0)
    ...
```

颜色按建筑展开到每个轮廓环，同一栋楼颜色固定（可复现）。`building_grid_m`
把建筑质心落到网格里取色，`building_grow_pt` 做同色外扩合并，`building_skip`
按比例把建筑填回纸色留白。这是 prettymaps / dituhui 的核心手法，也是单色和它的
最大观感差距。

为此 `Scene` 增加 `building_ids` 平行数组，三个 schema 的映射都会 `append(feat.fid)`。
两者长度不一致时自动退回单色，不会崩。

### Shortbread → Scene

| Shortbread 层 | 进 Scene 的哪 | 说明 |
| --- | --- | --- |
| `streets` | `roads` | 按 `kind` 归一化等级；`tunnel=1` 丢弃 |
| `water_polygons` | `water_polygons` | |
| `water_lines` | `water_lines` | |
| `land` | `land` | `kind` 分 green / urban |
| `sites` | `sites` | school / hospital / parking / construction |
| `buildings` | `buildings` | 平均 1 ring/要素，几何很干净 |
| `place_labels` | `places` | 优先取 `name_zh` |
| `street_labels` | `street_labels` | 备用 |
| `street_polygons` | 丢弃 | 广场/步行街面，画出来会脏 |
| `addresses` `pois` `public_transport` | 丢弃 | 海报不需要 |

### OpenMapTiles → Scene

| OpenMapTiles 层 | 进 Scene 的哪 | 说明 |
| --- | --- | --- |
| `transportation` | `roads` | 只取 `geom_type == line`；`brunnel == tunnel` 丢弃 |
| `water` | `water_polygons` | 只取 polygon |
| `waterway` | `water_lines` | 只取 line |
| `landcover` / `landuse` / `park` | `land` 或 `sites` | 按 class 分流 |
| `building` | `buildings` | z14 下数量很少 |
| `place` | `places` | 优先 `name:zh` → `name` → `name:nonlatin` |
| `transportation_name` | `street_labels` | 跳过 point 类型 |

注意 `transportation` 层里 `class=bridge` 是**桥面 polygon**，不是道路，
所以要按 `geom_type` 过滤，否则桥上会多出一块色斑。

## 道路等级归一化

两套 schema 的 class 值都映射到 9 个等级（`source.py` 的 `ROAD_ALIAS`）：

| 归一化 | 来源值 |
| --- | --- |
| `motorway` | motorway, motorway_link, expressway |
| `trunk` | trunk, trunk_link |
| `primary` | primary, primary_link |
| `secondary` | secondary, secondary_link |
| `tertiary` | tertiary, tertiary_link |
| `residential` | residential, living_street, unclassified, road, minor |
| `service` | service, track, busway |
| `path` | pedestrian, footway, path, cycleway, steps, bridleway, corridor |
| `rail` | rail, railway, subway, tram, light_rail, narrow_gauge, monorail, transit |

未知 class 直接丢弃——宁可少画，不要把所有东西都涂成一条线。

## 地块分类

```
GREEN_KINDS = grass park garden forest wood meadow grassland scrub heath pitch
              golf_course cemetery nature_reserve recreation_ground playground
              village_green dog_park orchard allotments farmland farmyard
              vineyard plant_nursery greenfield flowerbed common

URBAN_KINDS = residential neighbourhood commercial retail industrial railway
              construction quarry landfill brownfield garages military port harbour parking

SITE_KINDS  = school university college kindergarten hospital clinic parking
              construction cemetery stadium pitch
```

`parking` 同时在 URBAN 和 SITE 里，实际先命中 GREEN 再 URBAN，最后才 SITE——
顺序在 `_norm_land()` 里，改分类时注意别破坏优先级。

## 多环要素与洞

MVT 的面要素 `rings[0]` 是外环，`rings[1:]` 是洞（湖中岛、建筑内院）。
`draw.py` 的 `_ring_path()` 会把外环强制逆时针、洞强制顺时针，
拼成一个复合 `Path`，matplotlib 按 nonzero 规则填充 → 洞真的被挖空。

两处容易踩的坑：

1. **只判断第一个环**会把「外环在视野外、子面在视野内」的要素整块丢掉，
   表现是地图上缺一块水面。`source.py` 用 `_any_ring_hit()` 遍历所有环。
2. **每个环独立填充**（`PolyCollection`）会把洞一起涂掉，
   西湖里的岛、建筑内院都会消失。所以水面/绿地/场地走 `_poly_patches()`，
   只有建筑还用 `PolyCollection`（几千栋，逐个 PathPatch 太慢，且建筑很少有洞）。

## 瓦片缓存

```
~/.cache/map-poster/<source>/<z>/<x>/<y>.pbf
```

- 环境变量 `MAP_POSTER_CACHE` 可以改位置
- `--no-cache` 强制重下
- 清空：`python3 -c "import tiles; tiles.clear_cache()"`

换主题、换风格、换尺寸、换裁切都不碰缓存，只有 `--radius` / `--center` / `--city`
变了才会取新瓦片。

## zoom 怎么选

`poster.py` 的 `pick_zoom()`：从 14 往下试，取第一个让视野内瓦片数 ≤ 130 的级别。
半径 5000 + A4 竖版约 30 张，半径 8000 约 63 张，半径 20000 会降到 z12 左右。

`--zoom` 可以手动锁死，但超过 `maxzoom` 会被夹到 14。

## 抓取策略

- 8 线程并发（`--workers` 可调）
- 每张瓦片最多重试 2 次，指数退避
- 404 或空响应直接跳过（瓦片可能真的没数据）
- 单张失败不中断整体，最后统计"取到几张"

如果一张都没取到，`poster.py` 会直接报错退出，而不是输出一张空图。

## 已知限制

- **maxzoom 14**：想看单栋建筑的细节（比如某条街的院落）做不到，
  z14 已经是这两个免费源的极限。需要更高精度得换付费瓦片或本地 osm.pbf。
- **建筑不区分类型**：Shortbread 的 `buildings` 层只有几何没有用途标签，
  所以不能按住宅/商业分色。
- **地名只有街道级**：z14 的 `place_labels` 在城市里基本是「XX街道」「XX社区」，
  没有城市名。城市名靠底部标题写，地图内标注只到街道级。
- **水域跨瓦片被切开**：相邻瓦片各自闭合，拼起来看是连续的，
  但如果某一侧瓦片缺失，会看到一条直线边界。