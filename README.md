# map-skill

面向 AI Agent 的地图制图技能集合。每个技能是一个自包含目录，内含 `SKILL.md`（触发条件与完整用法）、可执行脚本和必要数据，放在 [`skills/`](skills/) 下。

当前仓库提供 [`map-poster`](skills/map-poster/)，其余技能会在后续版本陆续补充。

## 技能一览

| 技能 | 状态 | 能做什么 | 数据与网络 |
| --- | --- | --- | --- |
| [`map-poster`](skills/map-poster/) | 仓库已提供 | 城市路网装饰海报：路网速写 / 街区精细两种画法，11 套 Mapiful 配色 + 12 套彩色街区，A4/方形/手机壁纸/4K 多画幅，批量系列出图 | OpenStreetMap 矢量瓦片，联网、免 key |
| `admin-division-map` | 后续补充 | 中国省/地级/县级与世界国家、一级行政区专题图；分级设色、图例、注记 | 数据随技能附带，离线可用 |
| `satellite-clouds` | 后续补充 | 葵花/风云四号 B/GEOS 红外云图；单帧、延时视频、地球圆盘 | 卫星数据联网、免 key |
| `terrain-relief-map` | 付费技能 | DEM 真实光影地形图；任意经纬度、省市、大洲、全球 | 通过 SkillPay 购买安装 |

> `terrain-relief-map` 不对外开源，仓库内只提供购买与安装入口，不含源码、数据和运行环境。

## map-poster：城市地图海报

把任意城市变成一张能挂墙上的地图装饰画。

链路：OpenStreetMap 矢量瓦片（免 key）→ MVT 解析 → 统一场景模型 → matplotlib 渲染 → 纸面版式（城市名 / 坐标 / 装饰线）。

**主要能力**

- **两种画法**：`street` 路网速写（线条为主、留白多）与 `blocks` 街区精细（面填充，街区肌理更明显）
- **配色**：11 套 Mapiful Streetmap 配色；彩色街区另有 `blocks` 参考款与丹砂、青绿、霁蓝、青花、胭脂、藕荷、松花、秋香、敦煌、朱漆、墨韵 共 12 套
- **画幅**：A4 竖/横、A3 竖、方形、手机壁纸、4K 等多比例，默认 300 DPI，可直接打印
- **城市库**：内置 443 个城市离线坐标，支持中文城市名、经纬度或按 km 半径自定义取景
- **批量出图**：清单驱动，一次生成几十座城市 × 多套配色，自动取景并支持人工校正
- **数据源**：默认 PMTiles 单文件归档（HTTP Range 读取），备选 versatiles / openfreemap，均免 key，不依赖 osmnx / Overpass

**示例：北京 · 10 种形状 × 10 种配色**

![北京 10 种形状总览](https://mdn.alipayobjects.com/afts/file/5iBSRYhFr7cAAAAAV1AAAAgAetugAQFr/original)

同一份北京街区肌理，裁成圆形、心形、正方形、圆角方形、六边形、八边形、五角星、花瓣、拱门和菱形，各配一套颜色。完整示例与逐张说明见 [`skills/map-poster/README.md`](skills/map-poster/README.md)。

**快速开始**

```bash
cd skills/map-poster

# 只检查环境，不做修改
python3 scripts/setup_env.py --check

# 首次准备隔离环境并渲染一张预览图
python3 scripts/setup_env.py --run poster.py --city 杭州 --preview

# 换主题、换画幅正式出图
python3 scripts/setup_env.py --run poster.py --city 上海 --theme mp_nautical
```

依赖只有 `matplotlib` 和 `numpy`（见 [`requirements.txt`](skills/map-poster/requirements.txt)），Python 3.11–3.13；`setup_env.py` 会创建独立环境，不改动全局 Python。

**文档**

- [`skills/map-poster/SKILL.md`](skills/map-poster/SKILL.md)：完整参数、主题表、画幅表与常见问题
- [`skills/map-poster/README.md`](skills/map-poster/README.md)：示例图与快速上手
- [`skills/map-poster/references/`](skills/map-poster/references/)：图层、版式、配色与批量系列生产细节

## 数据与许可

- 地图数据 © OpenStreetMap contributors，遵循 [ODbL](https://www.openstreetmap.org/copyright)；渲染结果为程序化生成，非官方地图。
- 正式出版或对外发行前，请按当地测绘与地图审核要求自行核校。
- 各技能代码与数据的许可随对应技能说明提供。
