# 城市地图海报 · map-poster

把任意城市变成一张能挂墙上的地图装饰画：OpenStreetMap 矢量瓦片 → MVT 解析 → matplotlib 渲染 → 纸面版式。免 API key，支持 A4、方形、手机壁纸、4K 和批量系列出图。

完整的安装、参数、主题和排查说明见 [SKILL.md](SKILL.md)。

## 示例：北京 · 10 种形状 × 10 种配色

同一份北京街区肌理，做成圆形、心形、正方形、六边形、八边形、五角星、花瓣、拱门和菱形，每种形状配一套颜色。全部为 1080×1440（3:4）。

![北京 10 种形状总览](https://mdn.alipayobjects.com/afts/file/5iBSRYhFr7cAAAAAV1AAAAgAetugAQFr/original)

| | |
| --- | --- |
| <img src="https://mdn.alipayobjects.com/afts/file/uJ67SY8LWIYAAAAAbOAAAAgAetugAQFr/original" width="360" alt="圆形 · 丹砂"><br>01 圆形 · 丹砂 | <img src="https://mdn.alipayobjects.com/afts/file/9LX1Tbgt4zcAAAAAX7AAAAgAetugAQFr/original" width="360" alt="心形 · 胭脂"><br>02 心形 · 胭脂 |
| <img src="https://mdn.alipayobjects.com/afts/file/n_VcTqMj8ksAAAAAb0AAAAgAetugAQFr/original" width="360" alt="正方形 · 青绿"><br>03 正方形 · 青绿 | <img src="https://mdn.alipayobjects.com/afts/file/wkDNRoBbyhgAAAAAa0AAAAgAetugAQFr/original" width="360" alt="圆角方形 · 松花"><br>04 圆角方形 · 松花 |
| <img src="https://mdn.alipayobjects.com/afts/file/U83dSpOACXMAAAAAX3AAAAgAetugAQFr/original" width="360" alt="六边形 · 霁蓝"><br>05 六边形 · 霁蓝 | <img src="https://mdn.alipayobjects.com/afts/file/FbupR4osuJwAAAAAZXAAAAgAetugAQFr/original" width="360" alt="八边形 · 青花"><br>06 八边形 · 青花 |
| <img src="https://mdn.alipayobjects.com/afts/file/hpwYTqCMbGcAAAAAVNAAAAgAetugAQFr/original" width="360" alt="五角星 · 敦煌"><br>07 五角星 · 敦煌 | <img src="https://mdn.alipayobjects.com/afts/file/gzh7RIv6lrUAAAAAXGAAAAgAetugAQFr/original" width="360" alt="花瓣形 · 藕荷"><br>08 花瓣形 · 藕荷 |
| <img src="https://mdn.alipayobjects.com/afts/file/MK-8SJ6Y-fsAAAAAaeAAAAgAetugAQFr/original" width="360" alt="拱门形 · 朱漆"><br>09 拱门形 · 朱漆 | <img src="https://mdn.alipayobjects.com/afts/file/-pJ7R48oS0YAAAAAVPAAAAgAetugAQFr/original" width="360" alt="菱形 · 墨韵"><br>10 菱形 · 墨韵 |

### 原图直链

```text
01 圆形 · 丹砂      https://mdn.alipayobjects.com/afts/file/uJ67SY8LWIYAAAAAbOAAAAgAetugAQFr/original
02 心形 · 胭脂      https://mdn.alipayobjects.com/afts/file/9LX1Tbgt4zcAAAAAX7AAAAgAetugAQFr/original
03 正方形 · 青绿    https://mdn.alipayobjects.com/afts/file/n_VcTqMj8ksAAAAAb0AAAAgAetugAQFr/original
04 圆角方形 · 松花  https://mdn.alipayobjects.com/afts/file/wkDNRoBbyhgAAAAAa0AAAAgAetugAQFr/original
05 六边形 · 霁蓝    https://mdn.alipayobjects.com/afts/file/U83dSpOACXMAAAAAX3AAAAgAetugAQFr/original
06 八边形 · 青花    https://mdn.alipayobjects.com/afts/file/FbupR4osuJwAAAAAZXAAAAgAetugAQFr/original
07 五角星 · 敦煌    https://mdn.alipayobjects.com/afts/file/hpwYTqCMbGcAAAAAVNAAAAgAetugAQFr/original
08 花瓣形 · 藕荷    https://mdn.alipayobjects.com/afts/file/gzh7RIv6lrUAAAAAXGAAAAgAetugAQFr/original
09 拱门形 · 朱漆    https://mdn.alipayobjects.com/afts/file/MK-8SJ6Y-fsAAAAAaeAAAAgAetugAQFr/original
10 菱形 · 墨韵      https://mdn.alipayobjects.com/afts/file/-pJ7R48oS0YAAAAAVPAAAAgAetugAQFr/original
总览               https://mdn.alipayobjects.com/afts/file/5iBSRYhFr7cAAAAAV1AAAAgAetugAQFr/original
```

### 说明

- 示例由 map-poster 的街区 blocks 渲染结果做形状蒙版裁切和统一版式，不是生成式生图；形状外的街区会被裁掉，属于艺术处理，不代表完整地图范围。
- 地图数据 © OpenStreetMap contributors（ODbL），程序化渲染，非官方地图；正式出版或对外发行前请按当地测绘与地图审核要求核校。
- 图片已上传至 AFTS 并设为公开；上面的链接可直接在 GitHub、文档或网页中引用。

## 环境与快速开始

```bash
# 检查环境（不修改全局 Python）
python3 scripts/setup_env.py --check

# 首次准备隔离环境并渲染一张预览
python3 scripts/setup_env.py --run poster.py --city 杭州 --preview
```

核心依赖只有 `matplotlib` 和 `numpy`，版本见 [requirements.txt](requirements.txt)。Python 3.11–3.13；不需要 osmnx、Overpass 或 API key。更多画幅、主题、坐标和批量系列用法见 [SKILL.md](SKILL.md) 和 [references/](references/)。
