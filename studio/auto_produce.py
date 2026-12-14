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


def _stage_demo_project(style_id: str, proj_dir: pathlib.Path) -> tuple[bool, str]:
    """Copy full demo/ engineering base (engine.js, kit.js, places.js, main.js, index.html) if present.

    Returns (has_full_demo, film_js_reference).
    """
    if not style_id.startswith("opuscar-"):
        return False, ""
    slug = style_id[8:]
    demo_dir = ROOT_DIR / ".agents" / "skills" / "lemo-opuscar" / "styles" / slug / "demo"
    if not demo_dir.exists():
        return False, ""

    copied: list[str] = []
    for item in sorted(demo_dir.iterdir()):
        if item.is_file():
            dst = proj_dir / item.name
            dst.write_bytes(item.read_bytes())
            copied.append(item.name)

    film_ref = ""
    film_path = demo_dir / "film.js"
    if film_path.exists():
        film_ref = film_path.read_text(encoding="utf-8", errors="ignore")[:6000]

    has_full = (proj_dir / "index.html").exists() and len(copied) >= 2
    if has_full:
        _trace(f"已挂载完整 demo/ 协同工程 ({len(copied)} 个文件) -> {proj_dir}")
    return has_full, film_ref


def _parse_vtt_ts(ts_str: str) -> float:
    parts = ts_str.strip().replace(",", ".").split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    return float(parts[0])


def _parse_vtt_cues(vtt_path: pathlib.Path, offset: float = 0.0) -> list[dict[str, Any]]:
    if not vtt_path.exists():
        return []
    cues: list[dict[str, Any]] = []
    lines = vtt_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if "-->" in line:
            left, right = [p.strip().split()[0] for p in line.split("-->", 1)]
            start = round(_parse_vtt_ts(left) + offset, 3)
            end = round(_parse_vtt_ts(right) + offset, 3)
            i += 1
            text_lines: list[str] = []
            while i < len(lines) and lines[i].strip():
                text_lines.append(lines[i].strip())
                i += 1
            txt = " ".join(text_lines).strip()
            if txt:
                cues.append({"start": start, "end": end, "text": txt})
        i += 1
    return cues


def _find_bgm_file(audio_preset: str) -> pathlib.Path | None:
    search_dirs = [
        ROOT_DIR / "assets" / "audio",
        ROOT_DIR / "assets" / "bgm",
    ]
    for d in search_dirs:
        if not d.exists():
            continue
        for ext in ("*.mp3", "*.wav", "*.m4a"):
            for f in sorted(d.glob(ext)):
                if audio_preset and audio_preset in f.stem:
                    return f
        for ext in ("*.mp3", "*.wav", "*.m4a"):
            files = sorted(d.glob(ext))
            if files:
                return files[0]
    return None


def _qc_check_video(video_path: pathlib.Path, total_dur: float) -> None:
    """Extract frames at 25% and 65% and verify they are neither blank nor collapsed to center."""
    from PIL import Image, ImageStat

    check_points = [max(0.2, total_dur * 0.25), max(0.5, total_dur * 0.65)]
    for idx, ts in enumerate(check_points, 1):
        frame_png = video_path.parent / f"_qc_frame_{idx}.png"
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", str(video_path), "-vframes", "1", str(frame_png)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        img = Image.open(frame_png).convert("RGB")
        stat = ImageStat.Stat(img)
        avg_std = sum(stat.stddev) / 3.0
        if avg_std < 5.0:
            raise RuntimeError(f"QC 失败：第 {idx} 帧 ({ts:.1f}s) 画面为空白或纯色 (stddev={avg_std:.2f})")

        w, h = img.size
        outer = img.crop((0, 0, w, int(h * 0.2)))
        outer_std = sum(ImageStat.Stat(outer).stddev) / 3.0
        if outer_std < 1.0 and avg_std < 12.0:
            raise RuntimeError(f"QC 失败：第 {idx} 帧 ({ts:.1f}s) 画面疑似缩在中心一团")
        frame_png.unlink(missing_ok=True)
    _trace("质检通过：抽帧 (25%, 65%) 画面正常，非空白且非中心缩团")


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


def _call_deepseek_film_js(
    project_id: str,
    brief: dict[str, Any],
    timings: list[dict[str, Any]],
    total_dur: float,
    film_ref: str,
) -> str:
    env = _load_env_vars()
    base_url = env.get("STUDIO_LLM_BASE_URL", "").rstrip("/")
    api_key = env.get("STUDIO_LLM_API_KEY", "")
    model = env.get("STUDIO_LLM_MODEL", "deepseek-v4-pro")
    if not base_url or not api_key:
        raise RuntimeError("Missing STUDIO_LLM_BASE_URL or STUDIO_LLM_API_KEY in .env")

    segments_json = json.dumps(
        [{"start": t["start"], "end": t["end"], "text": t["text"]} for t in timings],
        ensure_ascii=False,
    )
    sys_prompt = (
        "你是顶级纯代码视频导演。当前项目已完整挂载原生 demo/ 协同工程（engine.js + kit.js + places.js + main.js + index.html）。\n"
        "严禁重写底层引擎！你只需输出替换用的 `film.js` 完整代码，重写其中的剧情、人物队列、地面大字与分镜时间轴。\n"
        "只输出纯 JavaScript 代码，不要 markdown 代码块包裹，不要解释。"
    )
    user_prompt = (
        f"【项目ID】{project_id}\n"
        f"【主题】{brief.get('user_prompt')}\n"
        f"【总时长】{total_dur:.2f}s\n"
        f"【真实字幕时间轴（.vtt）】\n{segments_json}\n\n"
        f"【原版 film.js 结构参考】\n{film_ref}\n\n"
        "请输出完整的 film.js 代码："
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
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    raw = body["choices"][0]["message"]["content"].strip()
    raw = re.sub(r"^```(?:javascript|js)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    return raw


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
    vtt_cues: list[dict[str, Any]] = []
    cur = 0.0
    seg_files: list[str] = []
    for idx, text in enumerate(narrations, 1):
        mp3 = audio_dir / f"seg_{idx}.mp3"
        vtt = audio_dir / f"seg_{idx}.vtt"
        subprocess.run(
            [edge_bin, "--voice", voice, "--text", text, "--write-media", str(mp3), "--write-subtitles", str(vtt)],
            check=True, timeout=30,
        )
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)]
        ).decode().strip()
        dur = float(out)
        timings.append({"index": idx, "text": text, "start": round(cur, 3), "duration": round(dur, 3), "end": round(cur + dur, 3)})
        vtt_cues.extend(_parse_vtt_cues(vtt, offset=cur))
        seg_files.append(str(mp3))
        cur += dur

    total_dur = round(cur + 0.1, 2)
    narration_mp3 = audio_dir / "narration.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-i", f"concat:{'|'.join(seg_files)}", "-c:a", "libmp3lame", "-q:a", "2", str(narration_mp3)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    _trace(f"[2/4] 配音完成 | {len(narrations)} 段 | .vtt 字幕条数={len(vtt_cues)} | 总时长={total_dur}s")

    subtitle_timings = vtt_cues if vtt_cues else timings
    has_full_demo, film_ref = _stage_demo_project(str(brief.get("style_id") or ""), proj_dir)
    if has_full_demo:
        _trace("[3/4] 正在调用 DeepSeek V4 生成替换版 film.js（完整复用 demo/ 底座）...")
        film_js = _call_deepseek_film_js(project_id, brief, subtitle_timings, total_dur, film_ref)
        (proj_dir / "film.js").write_text(film_js, encoding="utf-8")
    else:
        _trace("[3/4] 正在调用 DeepSeek V4 生成 HyperFrames HTML 代码...")
        html = _call_deepseek_html(project_id, brief, subtitle_timings, total_dur)
        (proj_dir / "index.html").write_text(html, encoding="utf-8")

    video_only = renders_dir / "video_only.mp4"
    final_mp4 = renders_dir / "final.mp4"
    _trace("[4/4] 启动 HyperFrames 逐帧渲染...")
    subprocess.run(
        ["npx", "--yes", "hyperframes", "render", ".", "--output", str(video_only)],
        cwd=str(proj_dir), check=True, timeout=600,
    )
    _qc_check_video(video_only, total_dur)

    bgm_file = _find_bgm_file(str(brief.get("audio_preset") or ""))
    if bgm_file:
        _trace(f"混入 BGM ({bgm_file.name}) 并启用 FFmpeg Ducking 压低...")
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(video_only),
                "-i", str(narration_mp3),
                "-stream_loop", "-1", "-i", str(bgm_file),
                "-filter_complex",
                "[2:a]volume=0.22[bgm];[bgm][1:a]sidechaincompress=threshold=0.02:ratio=6:attack=50:release=300[ducked];[1:a][ducked]amix=inputs=2:duration=first[aout]",
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(final_mp4),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    else:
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
