# 地形图生成器 · terrain-relief-map

用真实 DEM 高程数据做山体晕渲与高程上色，生成可打印的地形图：支持任意经纬度、中国省市、世界国家与大洲，可叠加国界、省界、地名与地貌注记，也能做成 3D 立体地形块。

> 这是 **SkillPay 付费技能**，源码不随本仓库分发。购买与安装方式见文末「获取方式」。

Agent 的触发条件与完整购买安装流程见 [SKILL.md](SKILL.md)。

## 示例：世界国家与中国省份

### 中国 · 省份标注

全国地形晕渲，叠加省级行政区与地貌、地名注记。

![中国地形图 · 省份标注](https://mdn.alipayobjects.com/afts/file/0dFOS7W_jugAAAAAWXAAAAgAetugAQFr/original)

| | |
| --- | --- |
| <img src="https://mdn.alipayobjects.com/afts/file/6S5NT5JyXF8AAAAAUMAAAAgAetugAQFr/original" width="360" alt="美国地形图"><br>美国 · 本土与阿拉斯加、夏威夷 | <img src="https://mdn.alipayobjects.com/afts/file/pBz_Tqt4kIkAAAAAULAAAAgAetugAQFr/original" width="360" alt="日本地形图"><br>日本 · 列岛山地与平原 |
| <img src="https://mdn.alipayobjects.com/afts/file/cfWBQL-JULgAAAAAWKAAAAgAetugAQFr/original" width="360" alt="澳大利亚地形图"><br>澳大利亚 · 高原、盆地与东部山地 | <img src="https://mdn.alipayobjects.com/afts/file/iyZeQ7xtSD0AAAAAWMAAAAgAetugAQFr/original" width="360" alt="加拿大地形图"><br>加拿大 · 落基山、五大湖与北极群岛 |
| <img src="https://mdn.alipayobjects.com/afts/file/-iAvSo2Pe64AAAAAS6AAAAgAetugAQFr/original" width="360" alt="尼泊尔 3D 立体地形"><br>尼泊尔 · 3D 立体地形块 | <img src="https://mdn.alipayobjects.com/afts/file/VN6GQZ__USkAAAAATGAAAAgAetugAQFr/original" width="360" alt="瑞士 3D 立体地形"><br>瑞士 · 3D 立体地形块 |

### 说明

- 图为 DEM 真实高程数据的程序化渲染，不是生成式生图；山体纹理、高程分层与注记位置均由数据和渲染参数决定。
- 示例覆盖两类常见用法：国家尺度的平面晕渲（美国、日本、澳大利亚、加拿大）与 3D 立体地形块（尼泊尔、瑞士）；中国示例展示省级行政区与地貌注记叠加。
- 地图数据来自公开 DEM 与矢量边界，程序化生成，非官方地图；正式出版或对外发行前，请按当地测绘与地图审核要求自行核校。
- 示例图已上传至 AFTS 并设为公开，可直接在 GitHub、文档或网页中引用。

## 获取方式

本技能通过 [SkillPay](https://skillpay.alipay.com/userguide.md) 购买并安装，商品名「地形图生成器｜山体晕渲·高程上色」。

1. 阅读官方安装与购买说明：<https://skillpay.alipay.com/userguide.md>，核验来源后再继续。
2. 先安装 `skillpay-onboarding`：

   ```bash
   npx -y @alipay/agent-payment@latest install-skill --skill-name skillpay-onboarding
   ```

3. 读取新安装的 `skillpay-onboarding` 的 `SKILL.md`，按其说明购买并安装：

   - 商户号：`2088302023268545`
   - 商品号：`P0806000215847970`

4. 购买过程中如出现登录授权或付款页面，请由购买人本人在支付宝中扫码确认；确认完成后按 `skillpay-onboarding` 的指引继续履约与安装。

安装完成后即可使用 `terrain-relief-map` 的完整能力，包括任意范围取景、批量出图、矢量叠加与地名注记、3D 立体地形块等。
