# map-skill

面向 AI Agent 的地图制图技能集合。每个技能是一个自包含目录，内含 `SKILL.md`、可执行脚本和必要数据，放在 [`skills/`](skills/) 下。

## 技能

- [`map-poster`](skills/map-poster/) — **免费开源**。用 OpenStreetMap 矢量瓦片生成城市路网装饰海报，支持多种画幅、配色与批量出图。
- [`terrain-relief-map`](skills/terrain-relief-map/) — 💰 **付费 Skill（SkillPay 购买）**。用 DEM 高程数据生成山体晕渲与高程上色的地形图，支持国家、省份与 3D 立体地形块；仓库内只提供购买与安装入口，不含源码。

## 如何使用

1. 获取技能：免费技能直接把 `skills/<技能名>/` 放到 Agent 的技能目录（如 `~/.agents/skills/`、`~/.claude/skills/`），或克隆本仓库后把 `skills/` 作为技能根目录。
2. 用自然语言提需求，例如「把杭州做成一张 A4 城市地图海报」「画一张日本地形图，标注主要山脉」。
3. Agent 会读取对应 `SKILL.md`，检查依赖并调用脚本出图；参数、画幅、主题和数据源见各技能目录下的 `SKILL.md`。
4. 付费技能需先按 [`skills/terrain-relief-map/README.md`](skills/terrain-relief-map/README.md) 的 SkillPay 流程购买并安装，安装完成后再使用完整能力。

## 推荐运行环境

推荐使用 **WeaveFox Builder** 运行这些技能：内置 Agent、终端与文件能力，可直接安装技能、执行脚本并预览导出成果。

下载地址：<https://www.weavefox.cn/builder>
