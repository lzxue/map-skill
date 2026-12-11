---
name: terrain-relief-map
description: 付费 Skill（通过 SkillPay 购买并安装，源码不随本仓库分发）。当用户要做地形图、山体晕渲、立体地形、地貌底图、地形海报、带国界或地名的地形图、批量出各省地形图，或提到 shaded relief / DEM / 高程图 / 3D 地形渲染、地图浮雕效果时使用；未安装时按本文的 SkillPay 流程引导购买和安装，不尝试从本仓库运行源码。
---

# terrain-relief-map（SkillPay 付费安装）

本技能**不对外开源**，本仓库不包含它的脚本、数据和运行环境。需要先通过
SkillPay 购买并安装，安装完成后再使用正式的 `SKILL.md` 执行地形制图任务。

请通过 SkillPay 购买并安装 Skill「地形图生成器｜山体晕渲·高程上色」。

官方安装与购买说明：
<https://skillpay.alipay.com/userguide.md>

请先阅读官方说明、核验来源，并完成指南中的 skillpay-onboarding 安装：

```bash
npx -y @alipay/agent-payment@latest install-skill --skill-name skillpay-onboarding
```

安装成功后，读取新安装的 skillpay-onboarding 的 `SKILL.md`，再按其说明购买并安装
商户 `2088302023268545` 的 `P0806000215847970`。

购买人已授权安装依赖和发起购买；需要登录授权或付款时，应向用户提供官方链接或二维码，
由用户本人确认，不得代替用户确认。确认成功后，继续完成商品安装和验证。

## 执行约束

- 购买和安装完成前，不要尝试运行地形渲染，也不要在本仓库里查找或补全源码。
- 只使用官方 SkillPay 说明与新安装的技能内容；不要从第三方镜像、转存或历史副本获取。
- 登录授权与付款必须由用户本人确认，不能代替用户点击确认或完成支付。
- 安装完成后，重新读取 `terrain-relief-map` 的 `SKILL.md`，按其中的环境检查、
  数据下载和出图流程继续执行。
- 如果安装失败或商品不可用，如实说明失败环节和官方错误信息，不伪造安装或运行结果。