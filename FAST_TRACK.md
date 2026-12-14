# OpenMontage Studio — 极速低 Token 生产快车道（FAST_TRACK）

适用于**已锁定单一主模板**的批量视频生产（如「人类行为档案」1.5–2.5 分钟深度叙事），跳过全量文档扫描与双引擎询问，直接出片。

## 1. 固定参数
- **渲染引擎**：`HyperFrames`（`1920x1080` 或 `1080x1920`，`24fps`）
- **配音工具**：`edge-tts`（`zh-CN-YunjianNeural` / `zh-CN-XiaoxiaoNeural`）
- **字幕规范**：`museum-serif`（说书人木牌，底居中）
- **原生引擎复用**：优先复制 `.agents/skills/lemo-opuscar/styles/<slug>/demo/` 下的核心 JS 到项目目录，严禁从零手写简陋几何图形。

## 2. 弹性叙事结构建议（推荐 90–150 秒 / 1.5–2.5 分钟）
> 以下仅作为叙事节奏参考，**不写死时长与镜头数**，由大模型根据选题深度自由发挥展开：
1. **开场强钩子（前 3–5 秒）**：直接抛反常识事实或极端结果，拉高停留率。
2. **中段深度拆解（约 60–110 秒）**：背景 → 实验/事件过程 → 意外反转与数据/逻辑拆解，随内容自然分段。
3. **结尾轻破局（约 15–25 秒）**：落回普通人现实生活，给一个释然的认知视角并完成归档。

## 3. 跨端新机器极速启动
```bash
git clone --depth 1 https://github.com/Vdair/code-video.git
cd code-video
make setup
.venv/bin/uvicorn studio.server:app --host 127.0.0.1 --port 8000 --reload
```
