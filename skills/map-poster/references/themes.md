# 主题系统

主题是一个扁平 dict，定义在 `scripts/themes.py` 的 `THEMES` 里。
一套主题同时服务 `poster` 和 `block` 两种画法，不用各写一份。

## 字段

| 字段 | 用途 |
| --- | --- |
| `label` | 显示名，`--list-themes` 用 |
| `family` | 主题族，11 套 Mapiful 是 `mpf`，彩色街区是 `block`；只用于分组显示 |
| `bg` | 纸面底色 |
| `text` / `text_dim` | 主文字 / 次要文字 |
| `accent` | 装饰线、圆形边框、强调 |
| `water` / `water_line` | 水面填充 / 河流运河线 |
| `green` | 绿地（公园、林地、草地、农田） |
| `urban` | 城市地块（居住、商业、工业） |
| `site` | 场地（学校、医院、停车场、工地） |
| `building` / `building_edge` | 建筑填充 / 描边 |
| `road_motorway` … `road_rail` | 9 个等级的道路颜色 |
| `road_scale` | 线宽整体系数（深色主题通常 0.9–1.0，浅色 0.75–0.95） |
| `fade` | 上下渐变淡出的颜色；`None` 表示不做渐变 |
| `hatch_water` | 水面 hatch 图案（matplotlib 语法，如 `"."`），`None` 表示不加 |
| `hatch_green` | 绿地 hatch 图案，`None` 表示不加 |
| `wood` / `farm` / `barren` / `glacier` | 林地 / 农田 / 荒地 / 冰川底色，缺省回落到 `green`、`site`、`bg` |
| `building_cmap` | 建筑多色数组，按要素 id 哈希取色；不给则用单色 `building` |
| `building_grid_m` | 彩块主题按建筑质心所在网格取色，单位米；相邻建筑共享颜色 |
| `building_grow_pt` | 建筑同色外扩线宽（pt），把院落和相邻楼栋合并成街区色块 |
| `building_skip` | 彩块主题留白比例 0–1；被跳过的建筑填纸色 |
| `street_fill` | 按路网围合的街区整块填色；`blocks` 开启，不再逐栋建筑上色 |
| `street_fill_kinds` | 充当街区边界的道路类型，默认高速到服务路 |
| `street_fill_grid_m` | 街区块取色网格大小（米），同一网格内的街区共享颜色 |
| `min_lw` | 细路网最小线宽；`blocks` 用 0.12，让支路比主干细 |
| `tone_building` | 建筑向墨色混合量，默认 0.26；`0` 表示保持原色 |
| `building_edge_lw` | 建筑描边线宽基数，默认 1.2（越大轮廓越硬） |
| `block_road_tone` | block 风格下道路向纸色混合量，默认 0.22；调小则路网更清晰 |
| `block_road_scale` | block 风格下线宽系数，默认 0.52；调大则路网更粗 |

hatch 颜色不用单独配：渲染时取 `water_line`（水面）和 `green` 压暗 22%（绿地），
并且 `linewidth` 置 0，只留纹理不画边框。**图案别写太密**——`"ooo..."` 这种
在 150 DPI 下会糊成噪点，`"."` 或 `"o"` 就够。

道路字段一共 9 个：`road_motorway` `road_trunk` `road_primary` `road_secondary`
`road_tertiary` `road_residential` `road_service` `road_path` `road_rail`。

## 颜色是怎么被"再加工"的

主题里的 `building` / `green` / `urban` / `site` 是按 **poster 风格几乎不显示**
调的（都很淡）。`block` 风格要它们真正看得见，但不想给 12 套主题各写一份深色值，
所以渲染时按比例向墨色混合：

```python
# draw.py
_tone(theme["building"], theme, 0.26)   # 建筑
_tone(theme["green"],    theme, 0.16)   # 绿地
_tone(theme["urban"],    theme, 0.10)   # 城市地块
_tone(theme["site"],     theme, 0.14)   # 场地
```

`_tone` 会判断底色明暗：浅底主题往 `text`（墨色）方向压深，深底主题往 `bg` 方向
提亮。所以同一份色值在 `mp_nautical`（奶油纸）和 `mp_asphalt`（深蓝黑）下都不会糊成一片。

`block` 风格的道路也会 `_tone(color, theme, 0.22)` 变淡，让建筑当主角。

**加新主题时不用管 block 的深色值**，只要保证 `building` 比 `bg` 略深一档即可。

## 怎么选主题

| 场景 | 推荐 |
| --- | --- |
| 挂墙装饰画、深色系 | `mp_asphalt` `mp_abstract` |
| 明亮极简、系列生产 | `mp_modern` `mp_pantone` `mp_nara` |
| 街区建筑细节（block） | `mp_nautical` `mp_humble` `mp_nara` |
| 高对比现代感 | `mp_abstract` `mp_modern` |
| 暖色装饰画 | `mp_gaia` `mp_humble` `mp_nautical` |
| 手机壁纸、活泼配色 | `mp_playroom` `mp_sky` |
| 海滨、水岸城市 | `mp_ocean` `mp_nautical` |
| 彩色街区海报 | `blocks`（配 `--style block`） |

经验：**深色底配细路网最好看**，因为亮线在黑底上天然发光；
浅色底要把 `road_scale` 压到 0.85–0.9，否则路网糊成一片。

## 覆盖单个颜色

不用改代码，命令行直接覆盖：

```bash
python3 poster.py --city 杭州 --theme mp_nautical --paper "#FBF8F0" --ink "#1A2024"
python3 poster.py --city 杭州 --theme mp_humble --road "#8B5A3C" --accent "#C0392B"
```

- `--paper` 同时改 `bg` / `building_edge` / `fade`
- `--ink` 同时改 `text` / `road_motorway`
- `--road` 把所有 9 个道路等级压成同一个颜色（做单线路网效果）
- `--water` 只改水面

## 彩色街区主题 blocks

`blocks` 不属于 Mapiful 11 套，是可选的多色街区主题：白色纸面、白色路网，
把道路栅格化成墙、把地图切成一个个封闭街区，再给每个街区整块填色
（橙、深青、砖红、藏蓝，暖灰和浅橙过渡）。填的是「街区/园区/公园」这一级
围栏，不是逐栋建筑，所以没有建筑轮廓的地方也会被填满。
默认配 `--style block`（建筑层默认关闭），城市尺度建议 z15：

```bash
python3 poster.py --city 北京 --theme blocks --style block \
  --dist 50000 --zoom 15 --bleed off --text-ratio 0.16
```

关键参数：

| 字段 | 默认 | 作用 |
| --- | --- | --- |
| `street_fill` | True | 按路网围合街区填色 |
| `street_fill_kinds` | motorway…service | 参与围合的道路；少一类街区就更大 |
| `street_fill_grid_m` | 500 | 街区块取色网格（米），越大同色成片越大 |
| `min_lw` | 0.14 | 细路网最小线宽；默认配合 `--road-boost 0.6`，路网只做街区分隔 |
| `block_road_scale` | 1.0 | 街区模式下道路线宽系数 |

## 彩色街区 11 套变体

`blocks` 之外还有 11 套同规格变体（`family` 都是 `block`），字段完全继承
`blocks`，只换纸色、墨色、水系和街区调色板，所以取景、线宽、DPI 都不用改：

| key | 名称 | 纸色 | 主色 |
| --- | --- | --- | --- |
| `blk_dansha` | 丹砂 | 宣纸 `#F8F2E6` | 朱砂 `#C33B2C`、赭石 `#9C4A2F`、泥金 `#C9A227` |
| `blk_qinglv` | 青绿 | 宣纸 | 石青 `#2F6E8F`、石绿 `#4E8A6B`、头青 `#1E4A63` |
| `blk_jilan` | 霁蓝 | 白 | 宝蓝 `#2C5F9E`、深靛 `#1B3A63`、月白 `#E3ECF2` |
| `blk_qinghua` | 青花 | 瓷白 `#F3F7FA` | 钴蓝 `#1F4E9C`、靛 `#2F6AAE`、冰白 `#EEF3F7` |
| `blk_yanzhi` | 胭脂 | 宣纸 | 胭脂 `#B23A5B`、绛紫 `#6E3B55`、藕荷 `#C08AA0` |
| `blk_ouhe` | 藕荷 | 白 | 藕荷 `#C9A7BC`、青莲 `#7B5E86`、藕粉 `#DDBBC4` |
| `blk_songhua` | 松花 | 宣纸 | 松花 `#B9C86A`、竹青 `#4E6E52`、苔绿 `#6E8B4E` |
| `blk_qiuxiang` | 秋香 | 宣纸 | 琥珀 `#C9821F`、秋香 `#BFA054`、缃色 `#E8C25A` |
| `blk_dunhuang` | 敦煌 | 宣纸 | 土红 `#B5563A`、石青 `#2F6E8F`、石绿 `#4E8A6B` |
| `blk_zhulacquer` | 朱漆 | 宣纸 | 朱红 `#B33A2B`、漆黑 `#241C1A`、描金 `#C9A227` |
| `blk_moyun` | 墨韵 | 宣纸 | 焦 `#1A1A1A`、浓 `#3F3F3F`、淡 `#B8B4AC` |

配色的两条经验：

- 权重按「主色 6 / 次色 4–5 / 过渡 3 / 点睛 1–2」共 32 份分配，和 `blocks`
  的 32 色板一致，缩略图下才不会被某个颜色吃掉。
- 每套都要有深色锚点（明度 < 0.42 的颜色占 12% 以上）。缺少深色时整张会
  发灰发粉，像低对比滤镜——丹砂、胭脂、松花都是补了深色才立住。
- 纸色不是纯白时，`road_*` 一定要设成纸色而不是 `#FFFFFF`，否则路网会
  在暖纸上泛白边。

## 加一套新主题

在 `themes.py` 的 `THEMES` 里加一项即可，最少需要这些字段：

```python
"mytheme": {
    "label": "我的主题", "family": "custom",
    "bg": "#F5F1E8", "text": "#2A2A2A", "text_dim": "#77776E", "accent": "#A0522D",
    "water": "#B9CDD4", "water_line": "#93B0B8",
    "green": "#CBD8BE", "urban": "#E9E4D6", "site": "#DCD4C2",
    "building": "#CFC6B2", "building_edge": "#F5F1E8",
    "road_motorway": "#3A3A34", "road_trunk": "#4C4C44", "road_primary": "#62625A",
    "road_secondary": "#7E7E74", "road_tertiary": "#9A9A8E",
    "road_residential": "#B4B4A8", "road_service": "#CCCCC0",
    "road_path": "#E0E0D4", "road_rail": "#8A7A5A",
    "road_scale": 0.9, "fade": None,
},
```

校验：`python3 -c "import themes; themes.get('mytheme')"`，
再用 `--list-themes` 确认出现在列表里。

配色套路（三条够用）：

1. **单色相递进**：`road_*` 从 `text` 到 `bg` 之间等距取 9 个色阶，
   等级越高越深/越亮。最省事，也不会翻车。
2. **互补双色**：底色冷、路网暖（`mp_ocean` 是浅蓝底 + 深蓝路网），
   或底色暖、水面冷（`mp_nautical`）。
3. **`fade` 只在深色主题开**：浅色主题开渐变会让上下边缘发灰，看着像印刷不匀。

## 已知的坑

- `fade` 设成 `None` 比设成和 `bg` 一样更省一次 imshow，深色主题才需要。
- `road_scale` 是全局系数，实际线宽还受 `--road-boost` 和视野半径影响，
  两个系数会相乘。调细优先动 `--road-boost`，不要改主题。
- `blocks` 街区块来自路网围合，必须用 z15 拿到足够细的路网；降到 z14 后
  支路大量缺失，街区会变成大片同色块，失去参考图的马赛克感。
- 每个路网围合的街区整块单色，包括机场、大公园、成片农田这类巨型街区。
  不要为了「打散大色块」再做网格细分：细分会让矩形色块沿着网格对齐，
  在远郊排出明显的棋盘或拼布纹理，反而比几块有机形状的大色块更像假图。