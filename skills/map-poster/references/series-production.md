# 系列生产：多城市 × 多主题

单张海报用 `poster.py`；**成系列**（几十座城市 × 多套配色）用本页的清单驱动流程。
一次配置，后续换城市、改取景、重出全部主题都走同一条链路，避免手写几十条命令。

系列脚本都在 `scripts/`：

| 脚本 | 作用 |
|---|---|
| `series_analyze.py` | 按路网密度自动评估每城半径、横竖版与取景中心 |
| `build_series.py` | 按清单批量渲染，默认 11 套 Mapiful，支持断点续跑 |
| `make_series_sheets.py` | 每城 N 套总览、系列总览、样式对照图 |
| `make_series_readmes.py` | 每城 README + 系列索引 README |
| `series_common.py` | 上述脚本共用的清单、主题、画幅与字体工具 |

核心链：

```
cities_manifest.json
   ├─ series_analyze.py  → analysis.json（自动半径 / 方向 / 中心）
   ├─ build_series.py    → <out>/<city>/<city>_<r>km_<size>_<theme>.jpg
   ├─ make_series_sheets.py → 00-contact-sheet.jpg / 00-cities-overview.jpg
   └─ make_series_readmes.py → 每城 README.md / 系列 README.md
```

## 1. 目录与清单

建议一个系列一个目录，并把清单放在系列根目录：

```
world/
├── cities_manifest.json
├── 00-cities-overview.jpg
├── 00-themes-overview.jpg
├── README.md
└── tokyo/
    ├── tokyo_24km_50x70cm_mp_modern.jpg
    ├── ...（11 套）
    ├── 00-contact-sheet.jpg
    └── README.md
```

清单支持两种写法。推荐对象写法，系列级参数只写一次：

```json
{
  "title": "国外 20 城",
  "coord": "wgs84",
  "dpi": 508,
  "width_cm": 50,
  "height_cm": 70,
  "themes": [
    "mp_modern", "mp_asphalt", "mp_nautical", "mp_pantone", "mp_ocean",
    "mp_abstract", "mp_nara", "mp_gaia", "mp_playroom", "mp_sky", "mp_humble"
  ],
  "params": {
    "style": "poster",
    "zoom": 13,
    "buildings": "off",
    "text_ratio": 0.18,
    "text_scale": 1.15,
    "road_boost": 1.15,
    "min_lw": 0.34
  },
  "cities": [
    {
      "key": "tokyo",
      "cn": "东京",
      "en": "TOKYO",
      "country": "JAPAN",
      "lng": 139.6917,
      "lat": 35.6895,
      "focus_lng": 139.7000,
      "focus_lat": 35.6800,
      "orientation": "portrait",
      "radius_km": 24,
      "urban_w": 48.0,
      "urban_h": 48.5,
      "note": "东京 23 区接近方形；半径收到 24 km，让东京湾落在画面下方。"
    }
  ]
}
```

也可以只给纯数组 `[{...}, {...}]`，此时系列参数全部用命令行或默认值。
数组键也接受 `rows` / `items`；单条也接受 `radius_m`、`center_lng` / `center_lat`。

### 字段

| 字段 | 必填 | 说明 |
|---|---|---|
| `key` | 是 | 目录名与文件名前缀，建议小写英文 |
| `en` | 是 | 主标题，通常英文城市名 |
| `cn` | 否 | 中文名，用于总览和 README |
| `country` / `subtitle` | 否 | 副标题；缺省用系列 `subtitle` |
| `lng` / `lat` | 是 | 行政中心，用于计算偏移；缺省取 `focus_*` |
| `focus_lng` / `focus_lat` | 是 | 实际取景中心 |
| `orientation` | 是 | `portrait`（50×70）或 `landscape`（70×50） |
| `radius_km` | 是 | 取景半径，渲染时换算成米 |
| `coord` | 否 | 单城坐标系，覆盖系列 `coord` |
| `urban_w` / `urban_h` | 否 | 自动评估的路网轮廓，写入 README |
| `note` | 否 | 人工校正理由；会写入清单、城市 README 和系列索引 |
| `why` / `description` | 否 | 城市形态的一句话描述 |
| `center_source` | 否 | 覆盖 README 里的“人工校正 / 路网密度质心” |
| `params` | 否 | 单城覆盖系列 `params` |
| `width_cm` / `height_cm` | 否 | 单城覆盖页面尺寸 |

系列级字段：

| 字段 | 说明 |
|---|---|
| `title` / `subtitle` / `intro` | 总览图与索引 README 文案 |
| `coord` | 默认坐标系：`wgs84` / `gcj02` / `bd09` |
| `dpi` | 默认 DPI；缺省 508（打印级） |
| `width_cm` / `height_cm` | 竖版页面尺寸，横版自动交换；默认 50×70 |
| `themes` | 主题 key 数组；缺省 Mapiful 11 套 |
| `theme_info` | 按 key 覆盖 `label` / `cn` / `note` |
| `params` | 系列默认渲染参数 |
| `out` / `root` | 输出目录，相对清单所在目录；默认就是清单目录 |
| `cover_theme` | 系列总览用的封面主题，默认第一个主题 |
| `sample` | 样式对照图用的城市 key，默认第一个集齐主题的城市 |
| `framing_rules` | 字符串或数组，替换索引 README 的取景规则段落 |

## 2. 自动取景

```bash
# 评估整份清单；--debug 额外输出密度与取景框调试图
python3 scripts/series_analyze.py cities_manifest.json --debug

# 只评估部分城市
python3 scripts/series_analyze.py cities_manifest.json --keys tokyo newyork

# 调整分析范围与半径限幅
python3 scripts/series_analyze.py cities_manifest.json --half 26 --r-min 18 --r-max 32
```

输出 `analysis/analysis.json`（或 `--out` 指定目录），每城包含：

- `urban_w_km` / `urban_h_km` / `aspect`：建成区外接框
- `core_w_km` / `core_h_km` / `core_aspect`：15 km 核心区
- `orientation` / `radius_km`：建议画幅与半径
- `focus_lng` / `focus_lat` / `offset_e_km` / `offset_n_km`
- `view_w_km` / `view_h_km` / `fill` / `saturated`

输入会先按清单 `coord` 转成 WGS-84 再分析；输出的 `focus_lng/lat` 会转回
清单坐标系，可直接写回 manifest。`offset_e_km` / `offset_n_km` 是 WGS-84
下的近似偏移，用于判断中心移动方向。

算法固定参数（`series_analyze.py` 顶部）：

| 参数 | 默认 | 含义 |
|---|---|---|
| `ANALYSIS_HALF` | 26 km | 分析方形半宽，即 52 km 范围 |
| `ZOOM` | 13 | 分析用瓦片级别 |
| `GRID` | 104 | 104 × 104 网格，单格 500 m |
| `MASK_PCT` | 0.50 | 掩膜阈值 = p92 密度 × 0.50 |
| `CLOSE_ITERS` | 2 | 闭运算次数，跨江不断开 |
| `TRIM` | 0.03 | 两侧各裁 3% 稀疏尾巴 |
| `FILL` | 0.86 | 建成区占可视范围比例 |
| `R_MIN` / `R_MAX` | 18 / 32 km | 自动半径限幅 |
| `LANDSCAPE_AT` | 1.15 | 宽高比达到该值用横版 |
| `CENTER_BLEND` | 0.7 | 中心向路网质心移动 70%（回拉 30%） |

`H_FACTOR` 按 `text-ratio 0.18` 固定为竖版 2.296、横版 1.172；如果系列改用
别的文字区比例，半径需要相应调整，或同步修改脚本里的这两个系数。
`saturated=True` 表示建议半径超出 52 km 分析窗，应加大 `--half` 复算或人工确认。

自动结果只是起点。把 `radius_km`、`focus_lng/lat`、`orientation`、`urban_w/h`
合并回清单后再人工校验；不要直接拿 `analysis.json` 渲染。

## 3. 人工校正

海湾、半岛、潟湖、跨行政边界的大都市，密度质心经常不可靠。按下面流程试版：

```bash
# 100 DPI 试版，取景与正式版一致，只降分辨率
python3 scripts/build_series.py cities_manifest.json --preview --only tokyo

# 或直接单张试版
python3 scripts/poster.py --center="-73.975,40.765" --coord wgs84 \
  --radius 18000 --theme mp_modern --buildings off --zoom 13 \
  --title "NEW YORK" --subtitle "USA" \
  --width 19.685 --height 27.559 --dpi 100 \
  --text-ratio 0.18 --text-scale 1.15 --road-boost 1.15 --min-lw 0.34 \
  --out preview_nyc.jpg
```

对照时只看四件事：

1. **主角是否在画面中心 2/3 内**：地标、老城、CBD 或城市主轮廓。
2. **水岸关系是否完整**：海湾、河口、湖岸、潟湖不要被裁掉一半。
3. **留白是否合理**：避免整块水面或大片农田占据画面。
4. **路网是否满幅**：城市边缘可以留一点空，但不要出现明显断裂的空洞。

常见处理：

- **海湾/半岛**（纽约、旧金山、芝加哥、伊斯坦布尔、悉尼）：中心向陆地一侧回拉，
  半径适当收紧，让对岸只作为边界而不是主体。
- **潟湖/水城**（威尼斯、阿姆斯特丹）：半径收到 10–12 km，宁可只画本岛与近岸。
- **跨市都市圈**（东京、洛杉矶、大阪）：保留 20–26 km，让连续建成区完整。
- **条带状海岸城市**（釜山、迪拜、大阪）：横版，中心沿海岸线长轴放置。

确定后把实际值写回清单，并在 `note` 里记一句理由。例如：

```json
{
  "key": "venice",
  "orientation": "landscape",
  "radius_km": 10,
  "focus_lng": 12.325,
  "focus_lat": 45.435,
  "note": "自动质心落到潟湖西侧陆地；改为 10 km 横版，以本岛、潟湖与 Mestre 为中心。"
}
```

如果改了半径或方向，**文件名会变**。旧半径的图不会自动删除，需手动清理后重跑总览。

## 4. 批量渲染

```bash
# 先看命令，不写文件
python3 scripts/build_series.py cities_manifest.json --dry-run

# 正式出图；已存在的文件自动跳过，可断点续跑
python3 scripts/build_series.py cities_manifest.json

# 100 DPI 全套试版
python3 scripts/build_series.py cities_manifest.json --preview

# 只重出某几城 / 某几套
python3 scripts/build_series.py cities_manifest.json --only tokyo venice
python3 scripts/build_series.py cities_manifest.json --themes mp_modern mp_asphalt

# 强制覆盖
python3 scripts/build_series.py cities_manifest.json --only tokyo --force
```

输出命名固定：

```
<out>/<key>/<key>_<radius>km_<size>_<theme>.<format>
例：world/tokyo/tokyo_24km_50x70cm_mp_modern.jpg
```

- `size` 由方向决定：竖版 `50x70cm`，横版 `70x50cm`。
- `--dpi` 覆盖清单；`--preview` 未显式给 DPI 时用 100。
- `--themes` 接受空格或逗号分隔。
- `--center` 内部始终用 `--center=<lng>,<lat>` 的等号写法，负经度不会被 argparse 误判。
- 渲染用 `sys.executable`；可用 `--python` 指定已装好 matplotlib 的解释器。
- `--font` 等价于设置 `MAP_POSTER_FONT`。

打印用参数（本系列实测）：

| 参数 | 值 |
|---|---|
| 画幅 | 竖版 19.685 × 27.559 in；横版 27.559 × 19.685 in |
| DPI | 508 |
| 标称像素 | 10000 × 14000 / 14000 × 10000（实际导出常见 9999 × 13999） |
| 主题 | Mapiful 11 套 `mp_*` |
| 图层 | `--buildings off --zoom 13` |
| 版式 | `--text-ratio 0.18 --text-scale 1.15` |
| 线宽 | `--road-boost 1.15 --min-lw 0.34` |

单张 508 DPI 约 14–30 秒；220 张约 50–60 分钟；JPEG 单张 4.8–26.9 MB，
220 张约 2.7 GB。100 DPI 试版通常 1–3 秒。

## 5. 总览与 README

```bash
# 每城 N 套总览 + 00-cities-overview.jpg + 00-themes-overview.jpg
python3 scripts/make_series_sheets.py cities_manifest.json

# 只重建某城总览，不重建系列总览
python3 scripts/make_series_sheets.py cities_manifest.json --only tokyo --no-overview

# 指定样式对照城市
python3 scripts/make_series_sheets.py cities_manifest.json --sample venice

# 每城 README + 系列索引
python3 scripts/make_series_readmes.py cities_manifest.json
```

总览图默认输出：

| 文件 | 内容 |
|---|---|
| `<out>/<key>/00-contact-sheet.jpg` | 该城全部主题，4 列网格 |
| `<out>/00-cities-overview.jpg` | 按横竖版分组的系列总览，封面主题 `cover_theme` |
| `<out>/00-themes-overview.jpg` | 同一城市、同一取景的 N 套配色对照 |

README 会写入：取景表（方向、半径、中心、偏移、分辨率、图层、线宽）、
自动评估轮廓、人工校正说明、坐标系说明、主题表、目录结构、单张复现命令。

`make_series_readmes.py` 会覆盖同目录已有的 `README.md`。如果手写过导读，
把内容迁移到清单的 `intro` / `framing_rules` / `note` 字段，再重新生成。

## 6. 验收

批量出图后至少核对以下项：

```bash
# 数量、尺寸、缺失
python3 - <<'PY'
import json, os
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
root = "world"
rows = json.load(open(os.path.join(root, "cities_manifest.json")))
themes = ["mp_modern", "mp_asphalt", "mp_nautical", "mp_pantone", "mp_ocean",
          "mp_abstract", "mp_nara", "mp_gaia", "mp_playroom", "mp_sky", "mp_humble"]
bad, total = [], 0
for r in rows:
    land = r["orientation"] == "landscape"
    size = "70x50cm" if land else "50x70cm"
    want = (14000, 10000) if land else (10000, 14000)
    for t in themes:
        p = os.path.join(root, r["key"], "%s_%dkm_%s_%s.jpg"
                         % (r["key"], r["radius_km"], size, t))
        if not os.path.exists(p):
            bad.append(("missing", p)); continue
        with Image.open(p) as im:
            if im.size != want:
                # 实际导出可能少 1 px
                if abs(im.width - want[0]) > 1 or abs(im.height - want[1]) > 1:
                    bad.append(("size", p, im.size, want))
        total += 1
print("posters", total, "problems", len(bad))
PY
```

检查清单：

- [ ] 每城主题数量一致，`fail=0`
- [ ] 竖版 10000×14000、横版 14000×10000（允许 1 px 误差）
- [ ] 每城有 `00-contact-sheet.jpg` 和 `README.md`
- [ ] 系列总览与样式对照图不是空白、不是重复城市
- [ ] 海湾/半岛/水城已按 100 DPI 试版校正
- [ ] 清单里的半径与实际文件名一致
- [ ] 国内系列用 `gcj02`，国外系列用 `wgs84`，没有混用
- [ ] 总览缩略图逐城扫一遍，确认没有裁掉主角或大片空洞

## 7. 国内 / 国外系列的差异

| 项目 | 国内 | 国外 |
|---|---|---|
| 坐标系 | `gcj02`（高德/腾讯） | `wgs84` |
| 标题 | 英文城市名 | 英文城市名 |
| 副标题 | `CHINA` | 国家名，如 `JAPAN` / `USA` |
| 目录 | 可独立放 `wallart/` | 独立目录，如 `world/` |
| 渲染 | 渲染前自动转 WGS-84 | 直接使用，不偏移 |

国内清单示例：

```json
{
  "title": "中国 30 城",
  "coord": "gcj02",
  "dpi": 508,
  "subtitle": "CHINA",
  "cities": [
    {
      "key": "shanghai", "cn": "上海", "en": "SHANGHAI",
      "lng": 121.4737, "lat": 31.2304,
      "focus_lng": 121.47585, "focus_lat": 31.21963,
      "orientation": "landscape", "radius_km": 32
    }
  ]
}
```

## 8. 常见坑

- **负经度被当成参数**：`--center -73.975,40.765` 会报缺少参数；必须写
  `--center="-73.975,40.765"` 或 `--center=-73.975,40.765`。
  `build_series.py` 已统一用等号写法。
- **坐标系用错**：国内 POI 常是 GCJ-02，直接当 WGS-84 会整体偏几百米。
  国外数据不要加 `gcj02`。
- **忘了关建筑**：系列要纯路网，清单 `params.buildings` 设 `off`。
- **线太细**：50×70 cm、508 DPI 下默认 0.22 pt 会发灰；系列用
  `--min-lw 0.34 --road-boost 1.15`。
- **文字区比例不一致**：`poster.py` 默认 `0.14`，系列用 `0.18`；
  不显式写会导致取景换算和 README 对不上。
- **改半径不清理旧图**：文件名带半径，旧图会和新图并存；删掉旧半径文件再重建总览。
- **总览脚本缺图**：某城没有集齐全部主题时，`city_sheet` 会跳过该城，
  样式对照会改用下一个完整城市，先补图再重跑。
- **中文字体**：总览和 README 里的中文需要字体；设置
  `MAP_POSTER_FONT="/System/Library/Fonts/STHeiti Medium.ttc"`，
  脚本会回退到 PingFang / Noto / DejaVu。
- **主题**：内置 11 套 Mapiful，族名 `mpf`；`--themes` 默认全出。
- **总览与 README 默认按 jpg 命名**：`build_series.py --format png` 只改成品格式，
  总览脚本仍按 `.jpg` 查找；png/svg 系列需同步改脚本或先出 jpg 版。
- **Pillow**：总览脚本需要 Pillow；通常随 matplotlib 安装，缺失会明确提示。

## 9. 一键复现（以国外 20 城为例）

```bash
cd <skill>/scripts

# 1. 评估（可选，已有清单可跳过）
python3 series_analyze.py /path/to/world/cities_manifest.json --debug

# 2. 试版与校正
python3 build_series.py /path/to/world/cities_manifest.json --preview --only tokyo

# 3. 正式出图
python3 build_series.py /path/to/world/cities_manifest.json

# 4. 总览与文档
python3 make_series_sheets.py /path/to/world/cities_manifest.json
python3 make_series_readmes.py /path/to/world/cities_manifest.json
```