---
name: shotcraft-shots
description: >
  Cinematic Remotion shot-recipe dictionary (124+ cards across 10 categories: opening, camera, transitions,
  typography, ui-entrance, interaction, data, effects, rhythm, outro) plus Ink Press editorial product
  promo style. Use when designing high-craft code-rendered product promos, UI/3D perspective reveals,
  kinetic typography tunnels, or dramatic data-viz shots without any video-generation AI models.
---

# Shotcraft Shots — 电影级纯代码镜头配方库

本 Skill 收录了来自 `video-shotcraft` 的 **124+ 张镜头配方卡**（纯代码生成，不调用视频大模型），按 10 大类别组织在 `references/shots/` 中，统一运行在平台唯一的 `remotion-composer/` 渲染底座上（或参考其动效配方在 `HyperFrames` 中实现）。

## 10 大镜头类别（`references/shots/`）

| 类别 | 目录 | 代表镜头 |
| :--- | :--- | :--- |
| 开场与品牌 | `opening/` | `text-as-mask`、`brand-ink-open`、`spotlight-hero-card`、`orbit-ring-title-open` |
| 相机运镜 | `camera/` | `exploded-view`、`crash-zoom-punch`、`terminal-3d`、`graze-face-tour`、`steep-tilt-glide` |
| 转场 | `transitions/` | `card-flock-tumble`、`flash-cut`、`curtain-split` |
| 动态排版 | `typography/` | `flying-words`、`paper-title-card`、`document-typewriter-reveal` |
| UI 入场 | `ui-entrance/` | `deck-deal-flyin`、`card-stack`、`row-embed`、`list-stack-press` |
| 交互反馈 | `interaction/` | `palette-theme-ripple`、`type-and-filter` |
| 数据可视化 | `data/` | `axis-rescale-shock`、`chart-live-moves`、`gauge-readout-moves` |
| 光影与强调 | `effects/` | `spotlight-sweep`、`fui-hud-moves`、`scanline-annotate-focus`、`impact-feedback` |
| 节奏控制 | `rhythm/` | `paparazzi-flash`、`scroll-brake-moves` |
| 片尾收束 | `outro/` | `input-morph-assemble`、`outro-group-photo-launch` |

## 使用规范（单一底座原则）

1. **只抽镜头配方与组件实现**，不引入外部编辑器或独立管道：所有渲染统一走 `remotion-composer/`（或 `hyperframes`）与平台统一的 `tools/` 音频/字幕/校验链路。
2. **选卡方法**：根据分镜节奏，从 `references/shots/<category>/<card>.md` 读取镜头规格（时长、入场缓动、相机关键帧、光影参数），在场景组件中组合使用。
3. **配合风格**：可搭配 `styles/ink-press.yaml`（纸墨晨读风）或 `styles/flat-motion-graphics.yaml` / 赛博科技风使用。
