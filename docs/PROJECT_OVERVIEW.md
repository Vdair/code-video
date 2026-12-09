# 项目说明（Project Overview）

本项目（`Vdair/code-video`）是一个基于 **OpenMontage** 打造的 **AI 编排 + 纯代码渲染视频生产工作台**。

---

## 一、项目定位与核心能力

1. **核心理念：Instruction-Driven（指令驱动 / Agent-First）**
   - 架构与规范见 [`PROJECT_CONTEXT.md`](../PROJECT_CONTEXT.md) 与 [`AGENT_GUIDE.md`](../AGENT_GUIDE.md)。
   - Python 层仅负责工具封装与状态持久化（`tools/`、`lib/`），**不写死业务编排代码**；由外部 AI Agent（如 Claude Code、Cursor、Codex、Antigravity 等）读取流水线定义（`pipeline_defs/*.yaml`）、阶段导演技能（`skills/`）与视觉配方，自主调度工具完成从选题、脚本、分镜、配音到成片渲染的全流程。
   - **纯代码渲染（Zero Video AI）为主**：默认通过 **HyperFrames**（HTML / CSS / GSAP / Three.js）或 **Remotion**（React）纯代码渲染视频，保证确定性、可控性与低成本；同时也保留了对云端/本地生图、生视频、数字人及 3D 工具的兼容接入（`tools/`）。

2. **内置本地 Web 服务**
   - **OpenMontage Studio**（[`studio/server.py`](../studio/server.py)、[`studio/index.html`](../studio/index.html)）：4 步可视化创作工作台，整合 **103 套风格目录**（[`studio/catalog_scanner.py`](../studio/catalog_scanner.py)）、风格感知的分镜脚本润色（[`studio/style_context.py`](../studio/style_context.py)，默认接入 `deepseek-v4-pro` 并带模板兜底）、配音试听与任务下发（输出至 `projects/_inbox/`）。
   - **Backlot**（[`backlot/server.py`](../backlot/server.py)）：实时故事板与流水线状态看板，监听 `projects/` 下的 checkpoint 与产物流转。

---

## 二、引入的开源项目与 Skill 清单

根据仓库提交记录、`README.md` 与 `.agents/skills/` 中的出处标注，本项目集成情况如下：

### 1. 核心底座
- **`calesthio/OpenMontage`**（见 [`README.md`](../README.md) 及初始提交 `457e531`）
  - 提供底层工具注册表（`tools/tool_registry.py`）、Checkpoint 状态机（`lib/checkpoint.py`）、Artifact JSON Schema（`schemas/artifacts/`）、Remotion/HyperFrames 渲染封装与 Backlot 看板。

### 2. 扩展集成的画风、镜头与工作流 Skill（`.agents/skills/`）

| 模块目录 | 仓库内标注的来源 / 作者 | 核心能力 |
| :--- | :--- | :--- |
| [`.agents/skills/art-motion`](../.agents/skills/art-motion/SKILL.md) | `huashu-art-motion` | 36+ 算法艺术画风配方（梵高厚涂、莫奈、水墨、敦煌等）+ 9 种解说动画语法（Kurzgesagt、Vox、白板、3Blue1Brown 等）+ 镜头语言规范 |
| [`.agents/skills/shotcraft-shots`](../.agents/skills/shotcraft-shots/SKILL.md) | `video-shotcraft` | 124+ 张电影级纯代码镜头配方卡（10 大类别）与 Ink Press 编辑部产品宣传风格 |
| [`.agents/skills/hand-drawn-styles`](../.agents/skills/hand-drawn-styles/SKILL.md) | `hand-drawn` 22+1 套风格库 | 22 套编号手绘风格 + 3.1 稳定版 Prompt 生成与验收合约（蜡笔、吉卜力、淡彩速写、皮影等） |
| [`.agents/skills/simon-skills`](../.agents/skills/simon-skills) | `simon-skills`（含 `investigation-video` / `whiteboard-video` / `video-common`） | 调查长片拼贴（对应 `investigation-longform` 流水线）与 Excalidraw 边画边讲白板视频规范 |
| [`.agents/skills/papercraft`](../.agents/skills/papercraft/SKILL.md) | `xikhar`（MIT） | 基于 Three.js 的 3D 立体书/卡纸微距世界渲染与折纸动画套件 |
| [`.agents/skills/lemo-animi`](../.agents/skills/lemo-animi/SKILL.md) | `lemo-animi` | 8 大手工材质定格动画短片工作流（黏土、毛毡、剪纸灯箱等，一拍二合成 + 音效表） |

### 3. 底座内置的开源生态 Skill（`.agents/skills/`）
OpenMontage 底座还内置了配套技术生态技能文档供 Agent 检索使用，包括：
- **渲染与动效**：`hyperframes*`、`remotion` / `remotion-best-practices`、`threejs-*`、`gsap-*`、`framer-motion`、`lottie-bodymovin`
- **数学与数据可视化**：`manim-composer`、`manimce-best-practices`、`manimgl-best-practices`（3Blue1Brown Manim）、`d3-viz`、`beautiful-mermaid`
- **音视频处理与生成**：`ffmpeg`、`comfyui`、`acestep`、`elevenlabs`、`doubao-tts`、`fish-audio-tts`、`seedance-2-0` / `seedance-2-5` 等
