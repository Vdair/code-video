---
name: art-motion
description: >
  Algorithmic art styles (36+ implemented styles + 16 research recipes, including Van Gogh impasto,
  Monet impressionism, Chinese ink, pop art, 8-bit pixel, Matisse cutout, Dunhuang) and 9 narration
  grammars (Kurzgesagt, Vox, Whiteboard, 3Blue1Brown, Storytime, Kinetic Type, Keynote UI, Finance Chart).
  Pure-code visual rendering routed through OpenMontage's unified HyperFrames/Remotion + Audio/FFmpeg pipeline.
---

# Art Motion — 算法艺术画风与解说语法库

本 Skill 收录来自 `huashu-art-motion` 的 **艺术画风配方（`references/风格配方/`）**、**9 种解说动画语法（`references/动画语法/`）** 以及 **镜头与防 AI 味规范（`references/镜头语言.md`、`references/色板.md`）**。

## 统一平台接入原则（单一逻辑）

- **不引入独立渲染器或外部脚本**：所有画面均由平台统一的 **HyperFrames（Canvas 2D / SVG / GSAP）** 或 **Remotion** 渲染；所有配音、字幕与成品校验均走平台统一的 `edge-tts / piper-tts + ffmpeg + snapshot` 链路。
- **反 AI 味与反 PPT 导演红线**：
  1. **前 3 秒必须用具体小场景或视觉动作开场**，不要直接放纯标题字卡；
  2. **禁止默认蓝紫渐变星空底**，全片锁死一套画风与色板（`references/色板.md`）；
  3. **消除空画面与静态卡片**：每一镜必须有具体的物与持续的笔触/镜头运动，文字主导镜头 ≤ 30%。

## 快速路由

| 需求类型 | 参考路径 | 配套风格 / 流水线 |
| :--- | :--- | :--- |
| 艺术画风动画（梵高/莫奈/水墨/像素/波普/剪纸） | `references/风格配方/INDEX.md` | `styles/vangogh-impasto.yaml` + `pipeline_defs/art-motion.yaml` |
| 解说语法（Kurzgesagt / Vox / 白板 / 3b1b / 财经） | `references/动画语法/` | `styles/vox-editorial.yaml` + `pipeline_defs/art-motion.yaml` |
