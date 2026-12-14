# OpenMontage Studio — 极速低 Token 生产快车道（FAST_TRACK）

适用于**已锁定单一主模板**的批量短视频生产（如「人类行为档案」60 秒标准结构），跳过全量文档扫描与双引擎询问，直接出片。

## 1. 固定参数
- **渲染引擎**：`HyperFrames`（`1920x1080` 或 `1080x1920`，`24fps`）
- **配音工具**：`edge-tts`（`zh-CN-YunjianNeural` / `zh-CN-XiaoxiaoNeural`）
- **字幕规范**：`museum-serif`（说书人木牌，底居中）
- **原生引擎复用**：优先复制 `.agents/skills/lemo-opuscar/styles/<slug>/demo/` 下的核心 JS 到项目目录，严禁从零手写简陋几何图形。

## 2. 60 秒标准结构
1. `0–3s` **强钩子**：直接抛反常识事实或极端结果。
2. `3–45s` **强节奏拆解**：背景 → 实验过程 → 意外结果（配合数据/比例/对比动效）。
3. `45–60s` **轻破局**：落回现实生活，给一个释然的认知视角。

## 3. 跨端新机器极速启动
```bash
git clone --depth 1 https://github.com/Vdair/code-video.git
cd code-video
make setup
.venv/bin/uvicorn studio.server:app --host 127.0.0.1 --port 8000 --reload
```
