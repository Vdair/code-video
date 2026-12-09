# 后续编程优化与引擎复用迭代建议

## 核心共识

你理解得完全正确：**每个导入的 Git 项目都自带一套经过打磨的专属渲染引擎**。
后续工程化的核心原则是 **“复用原生引擎 + 只替换剧本/角色调度数据”**，而不是让大模型每次从零手写简陋的 Canvas 几何图形。

| 来源项目 | 自带原生引擎 / 资产位置 | 复用方式 |
| :--- | :--- | :--- |
| **`lemo-opuscar`** | `.agents/skills/lemo-opuscar/styles/<slug>/demo/`（如 `gl.js`、`carve.js`、`stage.js`） | 拷贝 `demo/` 核心引擎 JS 到项目目录，AI 仅编写剧情、角色与分镜调度 |
| **`art-motion`** | `.agents/skills/art-motion/references/风格配方/` + `动画语法/` | 注入完整流场笔触与离屏合成规范，走 HyperFrames Canvas 渲染 |
| **`shotcraft-shots`** | `.agents/skills/shotcraft-shots/references/shots/*/*.md` | 直接读取选定 `shot_id` 的 React/Remotion 配方卡代码，跑在 `remotion-composer/` 上 |
| **`papercraft`** | `.agents/skills/papercraft/assets/lib/`（`paperkit-3d.js`、`paper-motion.js` 等） | 直接引入 Three.js 纸艺库，只替换场景与旁白脚本 |
| **`lemo-animi`** | `.agents/skills/lemo-animi/styles/<mat>/` | 必须先调用生图 API 生成透明 PNG 动作表，再走 Python 一拍二合成 |

---

## 后续编程优化迭代路线（按优先级）

### P0：打通 `lemo-opuscar/demo/` 原生引擎自动复用（最立竿见影）
- **改造目标**：[`studio/auto_produce.py`](../studio/auto_produce.py)
- **具体做法**：
  1. 在 `produce_video_with_llm()` 创建 `proj_dir` 时，检查 `.agents/skills/lemo-opuscar/styles/<slug>/demo/` 是否存在。
  2. 若存在，自动将该目录下的核心引擎 JS（如 `gl.js`、`carve.js`、`stage.js`、`scenery.js`）复制到 `proj_dir/`。
  3. 在传给模型 / Agent 的 Prompt 中明确列出这些本地 JS 文件及导出函数，要求**直接调用原生引擎渲染材质与光影**，严禁从零手写 `fillRect`/`ellipse` 替代。

### P1：按 `execution_mode` 分流多引擎路由
- **改造目标**：[`studio/auto_produce.py`](../studio/auto_produce.py) & [`studio/server.py`](../studio/server.py)
- **具体做法**：
  - `pure_code_canvas` → 走 `demo/` 原生引擎 + HyperFrames；
  - `remotion_shotcraft` → 根据脚本推荐的 `recommended_shots` 自动拼装 `remotion-composer/` Props 并调用 Remotion 渲染；
  - `image_plus_code` → 接入生图工具先出图，再合成。

### P2：渲染后自动抽帧质检闭环
- **具体做法**：在 `renders/final.mp4` 生成后，自动用 `ffmpeg` 抽取 4 个时间点截图（如 `10% / 35% / 65% / 90%`），校验画面是否随时间变化（防止卡死在首帧）并输出到项目 `snapshots/` 目录供快速预览。
