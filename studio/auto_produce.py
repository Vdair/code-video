"""End-to-end automated video production powered by DeepSeek V4 + edge-tts + HyperFrames."""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import subprocess
import time
import urllib.request
from typing import Any


def _trace(msg: str) -> None:
    ts = dt.datetime.now().strftime("%H:%M:%S")
    print(f"[STUDIO-TRACE {ts}] {msg}", flush=True)

from studio.style_context import _load_env_vars

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
PROJECTS_DIR = ROOT_DIR / "projects"


def _extract_narrations(refined_script: str | None, fallback_topic: str) -> list[str]:
    if refined_script:
        lines = re.findall(r"旁白[：:]\s*(.+)", refined_script)
        cleaned = [l.strip() for l in lines if l.strip()]
        if cleaned:
            return cleaned
    return [
        f"关于{fallback_topic}，很多人只看到了表面。",
        f"其实它的底层逻辑非常简单，只需要三步就能看懂。",
        f"掌握了核心规律，{fallback_topic}就不再神秘。",
    ]


def _stage_demo_engine(style_id: str, proj_dir: pathlib.Path) -> str:
    """Copy demo/*.js locally (0 tokens) and return a compact API signature summary."""
    if not style_id.startswith("opuscar-"):
        return ""
    slug = style_id[8:]
    demo_dir = ROOT_DIR / ".agents" / "skills" / "lemo-opuscar" / "styles" / slug / "demo"
    if not demo_dir.exists():
        return ""
    engine_dir = proj_dir / "engine"
    engine_dir.mkdir(parents=True, exist_ok=True)
    api_lines: list[str] = []
    for js_file in sorted(demo_dir.glob("*.js")):
        dst = engine_dir / js_file.name
        txt = js_file.read_text(encoding="utf-8", errors="ignore")
        dst.write_text(txt, encoding="utf-8")
        sigs = re.findall(r"(?:export\s+)?function\s+([a-zA-Z0-9_]+\s*\([^)]{0,80}\))", txt)
        if sigs:
            api_lines.append(f"- engine/{js_file.name}: " + ", ".join(sigs[:10]))
    if not api_lines:
        return ""
    _trace(f"已挂载原生引擎 {len(api_lines)} 个模块 -> {engine_dir}")
    return "\n".join(api_lines)[:900]


def _call_deepseek_html(
    project_id: str,
    brief: dict[str, Any],
    timings: list[dict[str, Any]],
    total_dur: float,
    engine_api_summary: str = "",
) -> str:
    env = _load_env_vars()
    base_url = env.get("STUDIO_LLM_BASE_URL", "").rstrip("/")
    api_key = env.get("STUDIO_LLM_API_KEY", "")
    model = env.get("STUDIO_LLM_MODEL", "deepseek-v4-pro")
    if not base_url or not api_key:
        raise RuntimeError("Missing STUDIO_LLM_BASE_URL or STUDIO_LLM_API_KEY in .env")

    style_ctx = brief.get("style_context") or {}
    segments_json = json.dumps(
        [{"start": t["start"], "end": t["end"], "text": t["text"]} for t in timings],
        ensure_ascii=False,
    )

    sys_prompt = (
        "你是顶级纯代码视频前端工程师（HyperFrames + HTML5 Canvas 2D）。\n"
        "请根据给定的分镜时间轴、风格配方与旁白字幕，生成一个**完全自包含的单文件 `index.html`**。\n"
        "硬性技术规范（违反任何一条都会导致渲染失败）：\n"
        "1. 根节点必须为：<div id=\"stage\" data-composition-id=\"" + project_id + f"\" data-duration=\"{total_dur:.2f}\" data-width=\"1920\" data-height=\"1080\" data-fps=\"30\">。\n"
        "2. 严禁引用任何外部 CDN（如 cdn.jsdelivr.net / unpkg / 外部图片）或在线字体（如 Noto Serif SC / Google Fonts），CSS 字体统一使用 `font-family: Georgia, serif;`，所有图形全部用 Canvas 2D + 原生 JS 绘制。\n"
        "3. 必须注册 HyperFrames 确定性时间轴：\n"
        f"   let _curT = 0; window.__timelines = window.__timelines || {{}}; window.__timelines[\"{project_id}\"] = {{ duration: () => {total_dur:.2f}, totalDuration: () => {total_dur:.2f}, time: (t) => {{ if (t !== undefined) {{ _curT = t; renderScene(t); }} return _curT; }}, seek: (t) => {{ _curT = t; renderScene(t); }}, pause: () => {{}}, paused: () => true }}; window.render = renderScene; window.DUR = {total_dur:.2f}; window.READY = true; renderScene(0);\n"
        "4. 画面必须严格体现所选风格的真实视觉技法与色板（严禁做成白底黑字 PPT 卡片堆砌），并在底部居中渲染 `museum-serif` 逐字高亮字幕。\n"
        "5. 只输出完整合法的 `<!DOCTYPE html>...</html>` 代码，不要输出任何解释。"
    )

    engine_section = f"\n【本地已挂载的原生引擎模块（可直接 <script src=\"engine/...\"> 调用，严禁重写底层）】\n{engine_api_summary}\n" if engine_api_summary else ""
    user_prompt = (
        f"【项目ID】{project_id}\n"
        f"【主题】{brief.get('user_prompt')}\n"
        f"【风格】{brief.get('style_name')}（{brief.get('style_id')}）\n"
        f"【风格技法】{style_ctx.get('scene_craft_rules', '')}\n"
        f"【完整风格配方（请严格按此渲染模型与材质技法实现）】\n{style_ctx.get('recipe_excerpt', '')[:6000]}\n"
        f"{engine_section}"
        f"【分镜与配音时间轴（总时长 {total_dur:.2f}s）】\n{segments_json}\n\n"
        f"【确认脚本参考】\n{(brief.get('refined_script') or '')[:2000]}\n\n"
        "请直接输出完整的 index.html 代码："
    )

    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.4,
        "max_tokens": 16000,
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    usage = body.get("usage") or {}
    if usage:
        _trace(f"DeepSeek V4 响应完成 | prompt_tokens={usage.get('prompt_tokens')} completion_tokens={usage.get('completion_tokens')} total={usage.get('total_tokens')}")
    raw = body["choices"][0]["message"]["content"]
    m = re.search(r"<!DOCTYPE html[\s\S]*?</html>", raw, flags=re.I)
    if not m:
        raise RuntimeError("DeepSeek V4 did not return valid HTML")
    return m.group(0)


def produce_video_with_llm(brief_path_str: str) -> dict[str, Any]:
    t0 = time.time()
    brief_path = pathlib.Path(brief_path_str)
    if not brief_path.exists():
        raise FileNotFoundError(f"Brief not found: {brief_path_str}")
    brief = json.loads(brief_path.read_text(encoding="utf-8"))

    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    style_slug = re.sub(r"[^a-z0-9-]+", "-", str(brief.get("style_id", "video")).lower()).strip("-")
    project_id = f"ds-{style_slug}-{ts}"
    _trace(f"[1/4] 开始生产 | project={project_id} | style={brief.get('style_id')} | voice={brief.get('voice')}")
    proj_dir = PROJECTS_DIR / project_id
    audio_dir = proj_dir / "assets" / "audio"
    renders_dir = proj_dir / "renders"
    audio_dir.mkdir(parents=True, exist_ok=True)
    renders_dir.mkdir(parents=True, exist_ok=True)

    voice = str(brief.get("voice") or "zh-CN-XiaoxiaoNeural")
    edge_bin = str(ROOT_DIR / ".venv" / "bin" / "edge-tts")
    narrations = _extract_narrations(brief.get("refined_script"), str(brief.get("user_prompt", "")))

    timings: list[dict[str, Any]] = []
    cur = 0.0
    seg_files: list[str] = []
    for idx, text in enumerate(narrations, 1):
        mp3 = audio_dir / f"seg_{idx}.mp3"
        subprocess.run([edge_bin, "--voice", voice, "--text", text, "--write-media", str(mp3)], check=True, timeout=30)
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)]
        ).decode().strip()
        dur = float(out)
        timings.append({"index": idx, "text": text, "start": round(cur, 3), "duration": round(dur, 3), "end": round(cur + dur, 3)})
        seg_files.append(str(mp3))
        cur += dur

    total_dur = round(cur + 0.1, 2)
    narration_mp3 = audio_dir / "narration.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-i", f"concat:{'|'.join(seg_files)}", "-c:a", "libmp3lame", "-q:a", "2", str(narration_mp3)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    _trace(f"[2/4] 配音完成 | {len(narrations)} 段 | 总时长={total_dur}s")

    engine_api_summary = _stage_demo_engine(str(brief.get("style_id") or ""), proj_dir)
    _trace("[3/4] 正在调用 DeepSeek V4 生成 HyperFrames HTML 代码...")
    html = _call_deepseek_html(project_id, brief, timings, total_dur, engine_api_summary)
    (proj_dir / "index.html").write_text(html, encoding="utf-8")

    video_only = renders_dir / "video_only.mp4"
    final_mp4 = renders_dir / "final.mp4"
    _trace("[4/4] 启动 HyperFrames 逐帧渲染...")
    subprocess.run(
        ["npx", "--yes", "hyperframes", "render", ".", "--output", str(video_only)],
        cwd=str(proj_dir), check=True, timeout=600,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(video_only), "-i", str(narration_mp3), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(final_mp4)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    _trace(f"🎉 生产完成 | {final_mp4} | 总耗时={time.time() - t0:.1f}s")

    return {
        "status": "ok",
        "project_id": project_id,
        "duration_sec": total_dur,
        "video_url": f"/media/projects/{project_id}/renders/final.mp4",
    }
