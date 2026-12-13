---
name: map-poster
description: 用 OpenStreetMap 矢量瓦片把任意城市做成装饰地图海报（路网速写 / 街区精细两种画法，Mapiful Streetmap 11 套配色，另有可选彩色街区 blocks 及 11 套中国传统色变体，A4/方形/手机壁纸/4K 多比例，300DPI 可直接打印）。数据默认走 PMTiles 单文件归档（HTTP Range，比逐瓦片快约 44%），备选 versatiles / openfreemap，均免 key，不依赖 osmnx/Overpass，内置 443 个城市离线坐标。当用户要做城市地图海报、路网装饰画、街区肌理图、把某个城市/地点做成挂画或壁纸、生成带城市名和坐标的极简地图、批量出多个城市的地图、给地图换配色主题，或提到 city map poster / maptoposter / 艺术地图 / 地图装饰画 / 城市肌理 / 路网图时使用。
---

# 城市地图海报

把任意城市变成一张能挂墙上的地图装饰画。

链路：OpenStreetMap 矢量瓦片（免 key）→ MVT 解析 → 统一场景模型
→ matplotlib 渲染 → 纸面版式（城市名 / 坐标 / 装饰线）。

设计上吸收了 [maptoposter](https://github.com/originalankur/maptoposter) 的
版式与 [prettymaps](https://github.com/marceloprates/prettymaps) 的图层编排与
圆形裁切，但**数据链路自己走**：这两个项目依赖 osmnx/Overpass，
而 Overpass 公共实例经常连不上（实测 `overpass-api.de` 502、kumi/private.coffee
超时、`overpass.osm.ch` 只覆盖瑞士）。这里改用公开矢量瓦片，稳定且快一个量级。

## 环境

核心直接依赖仅 `matplotlib` `numpy`（Matplotlib 自带传递依赖），版本见 `requirements.txt`。
Python 3.11–3.13；不需要 osmnx、Overpass 或 API key。Brotli/Zstd 压缩归档才需要可选解压包，
缺失会明确停止，不默认增加安装负担。

```bash
# 从 Skill 根目录调用；Agent 优先复用宿主准备好的兼容环境
python3 scripts/setup_env.py --check
# 首次准备隔离环境，后续复用，不修改全局 Python
python3 scripts/setup_env.py --run poster.py --city 杭州 --preview
```

Windows 可用 `py -3.13` 代替 `python3`。可配置可信包源、离线 wheel 和环境缓存；
仅安装二进制 wheel。初始化返回 ready 后才运行。完整流程及数据源地址配置见
[references/environment.md](references/environment.md)。目前只在 macOS CPython 3.13 验证，
不将跨平台代码支持等同于 Windows/Linux 已实测。下面裸脚本命令使用已准备好的解释器运行。

## 快速开始

```bash
cd <skill>/scripts

# 默认 A4 竖版 + mp_modern 主题
python3 poster.py --city 杭州

# 街区精细（建筑填色描边）
python3 poster.py --city 上海 --style block --theme mp_nautical --radius 3000

# 深色 + 圆形裁切，做装饰画
python3 poster.py --city 苏州 --theme mp_asphalt --shape circle --size square

# 直接给坐标（不在内置城市库里时）
python3 poster.py --center 120.1551,30.2741 --radius 4000 --theme mp_ocean

# 手机壁纸
python3 poster.py --city 东京 --theme mp_playroom --size phone

# 一个城市出全部主题
python3 poster.py --city 北京 --all-themes

# 先试版定构图，再出大图
python3 poster.py --city 成都 --theme mp_humble --preview
```

`--radius` 是地图覆盖半径（米），决定"拍多远"：

| 半径 | 适合 |
| --- | --- |
| 2000–3500 | 老城核心、街区肌理、建筑看得清 |
| 4000–6000 | 市中心全景（默认 5000） |
| 8000–15000 | 整个城区、大城市 |
| 20000+ | 都市圈、地形尺度 |

## 两种画法

| | `--style poster`（默认） | `--style block` |
| --- | --- | --- |
| 主角 | 路网 | 建筑轮廓 |
| 地块 | 只留极淡的绿地 | 绿地/居住/商业/场地分色 |
| 道路 | 按等级分粗细，压在建筑上 | 压细、颜色向纸面靠 |
| 观感 | 城市肌理速写，极简 | 街区插画，细节多 |
| 建议半径 | 4000–15000 | 1500–4000 |

两种画法共用同一套主题，换 `--style` 不用换配色。

## 常用参数

| 参数 | 作用 |
| --- | --- |
| `--city` / `-c` | 城市名，中英文均可，内置 443 个城市离线坐标 |
| `--center` | 直接给 `经度,纬度`，优先于 `--city` |
| `--coord` | `--center` 的坐标系：`wgs84`（默认）/ `gcj02`（高德腾讯）/ `bd09`（百度） |
| `--cities` | 批量：逗号分隔多个城市 |
| `--radius` / `-r` | 覆盖半径（米），默认 5000 |
| `--style` | `poster`（默认）/ `block` |
| `--theme` / `-t` | 配色主题，默认 `mp_modern` |
| `--size` | `a4p`（默认）/`a4l`/`a3p`/`a2p`/`square`/`phone`/`phone19`/`phone20`/`4k`/`hd`/`ig`/`wechat`，也可写 `8x10`（英寸）。`phone19` = 1179×2556（iPhone 19.5:9），`phone20` = 1440×3200（Android 20:9），均按 300DPI 出图 |
| `--width` `--height` | 自定义英寸尺寸，覆盖 `--size` |
| `--dpi` | 默认 300（打印级），屏幕看可给 150 |
| `--shape` | `rect`（默认）/ `circle` |
| `--title` `--subtitle` `--note` | 覆盖主标题 / 副标题 / 第三行小字 |
| `--no-text` | 只要地图，不要文字版式 |
| `--text-ratio` | 底部文字区占比，默认 0.14；`0` 为满幅 |
| `--text-lift` | 文字块整体上移的页面高度比例（0–0.3），手机壁纸用来避开底部 Dock；默认 0 |
| `--labels` | 地名标注 `off`（默认，画面只有路网）/`on` |
| `--buildings` | 建筑层 `auto`（默认，随风格）/`on`/`off` |
| `--fade` | 上下渐变淡出 `on`（默认）/`off` |
| `--bleed` | 地图满幅铺到纸边、文字压在透明渐变上 `on`（默认）/`off`（切出独立纯色文字区） |
| `--paper` `--ink` `--accent` `--road` `--water` | 单独覆盖某个颜色 |
| `--road-boost` `--text-scale` | 线宽 / 字号整体系数；线宽默认 `poster` 1.0、`block` 0.6 |
| `--min-lw` | 最细路网线宽（pt），默认 `poster` 0.22、`block` 0.14；大幅面打印可提到 0.34 |
| `--source` | 数据源 `pmtiles`（默认）/ `versatiles` / `openfreemap` |
| `--zoom` | 强制缩放级别（默认自动，≤15） |
| `--out` / `--outdir` | 输出路径 / 目录（默认 `posters/`） |
| `--format` | `jpg`（默认）/`png`/`pdf`/`svg` |
| `--preview` | 快速试版：降到 110 DPI、半径 3000 |
| `--list-themes` `--list-cities` | 看主题 / 城市清单 |
| `--json` | 打印生成信息（瓦片数、要素数、耗时） |

## 配色主题

内置 11 套 Mapiful Streetmap（按官网缩略图取色近似），系列生产默认用这 11 套；
另有彩色街区 `blocks` 与 11 套中国传统色变体（共 12 套街区配色）。

`mp_modern` 现代（白底黑线）· `mp_asphalt` 沥青（深色底浅灰路网）·
`mp_nautical` 海图（奶油陆地 + 青绿水面）· `mp_pantone` 潘通（纯白细灰线）·
`mp_ocean` 海洋（浅蓝水面 + 蓝路网）· `mp_abstract` 抽象（灰阶地块 + 粗黑主干）·
`mp_nara` 奈拉（暖白极细线）· `mp_gaia` 盖亚（锈红陆地）·
`mp_playroom` 游戏室（薄荷绿 + 粉色）· `mp_sky` 天空（浅天蓝）·
`mp_humble` 质朴（暖沙 + 锈橙）

浅色主题适合 `poster` 路网速写；`mp_asphalt` 这类深色底配路网更有画册感；
`mp_nautical` `mp_gaia` `mp_humble` 暖色调偏装饰画，`block` 风格也好看。
圆形裁切最像成品装饰画：

```bash
python3 poster.py --city 澳门 --theme mp_nara --style block --shape circle --radius 1100
python3 poster.py --city 巴塞罗那 --theme mp_humble --style block --radius 2500
```

### 可选：彩色街区 blocks

`blocks` 是另一种玩法：白色纸面 + 街区整块填色 + 白色路网，接近 Mapiful Blocks
一类的彩色街区海报。用 `--style block`，城市尺度建议 z15：

```bash
python3 poster.py --city 北京 --theme blocks --style block \
  --dist 50000 --zoom 15
```

`--style block` 默认已经是壁纸向的画法：细路网（`--road-boost 0.6 --min-lw 0.14`）
+ 满幅地图、底部透明渐变压字（`--bleed on`）。街区色块是主体，路网只做分隔。
想要更粗的路网或独立纯色文字区，显式传 `--road-boost 1.0 --min-lw 0.22 --bleed off`。

### 手机壁纸

`phone` 是通用 9:16；真机建议用 `phone19`（1179×2556）或 `phone20`（1440×3200），
否则系统按屏幕铺满时会裁掉左右约一成。手机上图标和 Dock 会压住画面底部，
底部文字默认位置太靠下，用 `--text-lift` 上移；想要最干净的桌面壁纸直接 `--no-text`：

```bash
# 文字上移，城市名避开 Dock（锁屏观感最好）
python3 poster.py --city 北京 --theme blk_moyun --style block \
  --size phone19 --dist 24000 --text-lift 0.09

# 纯净版：不要文字，地图铺满整屏
python3 poster.py --city 北京 --theme blk_moyun --style block \
  --size phone19 --dist 24000 --no-text
```

`--dist 24000` 是手机 19.5:9 的取景基准（长边 24 km），大致等于原 `phone`
竖版 `--dist 18000` 的细节密度；换更窄/更宽的比例时按高度比例换算即可。

渲染时先把道路栅格化成墙，把地图切成封闭街区，再按 `street_fill_grid_m`
网格给每个街区取色（同一网格内的街区共享颜色），每个路网围合的街区整块
单色，机场、大公园、成片农田也保持一整块。所以填的是街区/园区/公园这一级围栏，建筑层默认关闭，
没有建筑轮廓的空地也会被填满。

### 彩色街区 11 套变体

同一套「街区整块填色 + 纸色路网」的规格，换 11 种中国传统色系，用来出同系列
不同颜色版本：

| key | 名称 | 色系 |
| --- | --- | --- |
| `blocks` | Blocks | 橙 / 深青 / 砖红 / 藏蓝（参考款） |
| `blk_dansha` | 丹砂 | 朱砂、赭石、泥金，宣纸底 |
| `blk_qinglv` | 青绿 | 石青、石绿、赭石，青绿山水 |
| `blk_jilan` | 霁蓝 | 宝蓝、深靛、月白，雨后天青 |
| `blk_qinghua` | 青花 | 钴蓝、靛青、冰白，青花瓷 |
| `blk_yanzhi` | 胭脂 | 胭脂、绛紫、藕荷，浓淡相叠 |
| `blk_ouhe` | 藕荷 | 藕荷、青莲、月白，柔紫 |
| `blk_songhua` | 松花 | 松花、竹青、苔绿，草木 |
| `blk_qiuxiang` | 秋香 | 琥珀、秋香、缃色，秋收 |
| `blk_dunhuang` | 敦煌 | 土红、石青、石绿，壁画 |
| `blk_zhulacquer` | 朱漆 | 朱红、漆黑、描金 |
| `blk_moyun` | 墨韵 | 焦浓重淡清，水墨五色 |

```bash
python3 poster.py --city 北京 --theme blk_qinglv --style block \
  --dist 34000 --zoom 15
```

主题字段、加新主题的方法见 [references/themes.md](references/themes.md)。

## 数据源

| | `pmtiles`（默认） | `versatiles` | `openfreemap` |
| --- | --- | --- | --- |
| schema | Protomaps | Shortbread | OpenMapTiles |
| maxzoom | **15** | 14 | 14 |
| 传输 | 单文件 HTTP Range | 逐瓦片 | 逐瓦片 |
| 建筑 | 全量 | 上千栋/瓦片 | 几十栋（大幅简化） |
| 适合 | 默认首选 | 备选 | 只要路网的 `poster` 风格 |

`pmtiles` 是单文件归档（Protomaps Basemap，123GB，z0–15），按 HTTP Range 只取需要的字节，
省掉逐瓦片的连接开销。同参数冷启动实测 **6.6s vs versatiles 11.9s**，快约 44%；
命中缓存后 2.7s。

maxzoom 15 让街区尺度的建筑更完整：`--radius` 3000 以下会自动选到 z15，
5000 以上落到 z14（`pick_zoom` 把视野瓦片数控制在 130 张以内）。

瓦片缓存在 `~/.cache/map-poster/`，`pmtiles` 的叶子目录也单独落盘缓存，
所以同一个城市第二次出图基本是秒级（换主题不重下）。

图层映射、MVT 解析、缓存管理见 [references/layers.md](references/layers.md)。

## 版式

底部文字区依次是：城市名（中文不拉字距、拉丁文拉宽字距）→ 装饰线 →
国家/省份 → 经纬度 → 右下角版权小字。

尺寸与 DPI 对照（300DPI）：

| 名称 | 英寸 | 像素 |
| --- | --- | --- |
| `a4p` | 8.27 × 11.69 | 2480 × 3508 |
| `a4l` | 11.69 × 8.27 | 3508 × 2480 |
| `a3p` | 11.69 × 16.54 | 3508 × 4962 |
| `square` | 8 × 8 | 2400 × 2400 |
| `phone` | 3.6 × 6.4 | 1080 × 1920 |
| `4k` | 12.8 × 7.2 | 3840 × 2160 |
| `ig` | 3.6 × 3.6 | 1080 × 1080 |

字号、留白、圆形裁切、渐变的具体算法见 [references/layout.md](references/layout.md)。

## 二次调整（省时间的关键）

瓦片有磁盘缓存，所以这些操作都是秒级：

```bash
# 换主题：不重下瓦片
python3 poster.py --city 杭州 --theme mp_sky --out hz_sky.jpg
python3 poster.py --city 杭州 --theme mp_gaia --out hz_gaia.jpg

# 换风格/裁切/尺寸：同样不重下
python3 poster.py --city 杭州 --style block --shape circle --size square
```

只有改 `--radius` / `--center` / `--city` 才会碰到新的瓦片范围。

## 系列生产（多城市 × 多主题）

一次出几十座城市、每城 11 套配色时，不要手写命令，用清单驱动：

```bash
cd <skill>
MANIFEST=/path/to/world/cities_manifest.json

# 1. 自动评估取景（可选；已有清单可直接跳过）
python3 scripts/series_analyze.py "$MANIFEST" --debug

# 2. 100 DPI 试版，校正海湾/半岛/水城
python3 scripts/build_series.py "$MANIFEST" --preview --only tokyo venice

# 3. 正式出图；已存在自动跳过，可断点续跑
python3 scripts/build_series.py "$MANIFEST"

# 4. 每城 N 套总览 + 系列总览 + 样式对照
python3 scripts/make_series_sheets.py "$MANIFEST"

# 5. 每城 README + 系列索引
python3 scripts/make_series_readmes.py "$MANIFEST"
```

`cities_manifest.json` 每行至少要有 `key` `en` `lng` `lat` `focus_lng`
`focus_lat` `orientation` `radius_km`；系列级可写 `coord` `dpi`
`width_cm` `height_cm` `themes` 和 `params`。完整字段、自动取景算法、
人工校正手册、验收清单和常见坑见
[references/series-production.md](references/series-production.md)。

`build_series.py` 的常用参数：

| 参数 | 作用 |
| --- | --- |
| `--out` | 输出根目录，默认清单目录或清单里的 `out` / `root` |
| `--themes` | 主题 key，空格或逗号分隔；默认清单 `themes` 或 Mapiful 11 套 |
| `--only` | 只渲染指定城市 key |
| `--dpi` / `--preview` | 覆盖 DPI / 100 DPI 试版（取景不变）；默认 508 |
| `--force` / `--skip-existing` | 覆盖已有文件 / 跳过（默认跳过） |
| `--dry-run` | 只打印命令 |
| `--coord` | 覆盖清单坐标系 |
| `--font` | 字体路径，等价于 `MAP_POSTER_FONT` |
| `--python` | 指定已装好 matplotlib 的解释器 |

成品命名：`<out>/<key>/<key>_<radius>km_<size>_<theme>.jpg`，
竖版 `50x70cm`、横版 `70x50cm`。打印系列的实测参数：

| 项目 | 值 |
| --- | --- |
| 画幅 | 竖版 19.685 × 27.559 in；横版 27.559 × 19.685 in |
| DPI | 508（竖版 10000 × 14000，横版 14000 × 10000） |
| 图层 | `--buildings off --zoom 13` |
| 版式 | `--text-ratio 0.18 --text-scale 1.15` |
| 线宽 | `--road-boost 1.15 --min-lw 0.34` |
| 主题 | `mp_modern` … `mp_humble`（11 套） |

国内城市清单用 `"coord": "gcj02"`，副标题 `CHINA`，渲染前自动转 WGS-84；
国外用 `"coord": "wgs84"`，副标题写国家名，不做偏移。
负经度在脚本内部统一用 `--center=<lng>,<lat>` 的等号写法，不会被 argparse 误判。

## 排查

出图不对时先对照下面几条：

- **地图整体偏移、目标不在画面中心**：多半是坐标系用错了。数据是 WGS-84，
  而高德/腾讯坐标是 GCJ-02（北京一带偏东约 530m，南方各省偏移量不同）。
  用 `--coord gcj02` 让它自动转；百度坐标用 `--coord bd09`。
- **城市定位偏了**（拍到郊区）：内置库里省会/直辖市是人工校准的城区中心，
  其余地级市用行政区质心，可能偏。用 `--center 经度,纬度` 精确指定。
- **画面太空/太密**：调 `--radius`，不是调线宽。
- **路网太粗**：`--road-boost 0.8`；太细则 `1.2`。`block` 街区画法默认已是
  0.6，觉得还粗可降到 `0.5`，但环路和主干路在小屏上会偏弱。
- **中文字变方框**：设 `MAP_POSTER_FONT=/path/to/font.ttf`。

## 产物

默认输出到 `posters/{城市}_{主题}_{风格}.jpg`，可用 `--out` 指定。
`--json` 会打印瓦片数、道路数、建筑数、耗时，便于批量任务记录。

系列生产输出到清单里的 `out` / `root` 目录（默认清单所在目录），
每城一个子目录，另生成 `00-contact-sheet.jpg`、`00-cities-overview.jpg`、
`00-themes-overview.jpg` 和 README。完整流程见
[references/series-production.md](references/series-production.md)。
