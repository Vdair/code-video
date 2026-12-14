"""OpenMontage Local Video Studio Server.

Scans styles/*.yaml, pipeline_defs/*.yaml, .agents/skills/, and rendered projects/
to power a clean two-pane visual Studio with live style backdrops and prompt dispatch.
"""

from __future__ import annotations

import datetime as dt
import glob
import json
import pathlib
import re
import subprocess
from typing import Any

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from studio.auto_produce import produce_video_with_llm
from studio.catalog_scanner import scan_all_styles
from studio.style_context import build_style_aware_script, load_style_recipe_context, recommend_styles_for_topic
from studio.thumb_svg import render_style_svg

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
STUDIO_DIR = pathlib.Path(__file__).resolve().parent

app = FastAPI(title="OpenMontage Code-to-Video Studio")

# Serve rendered project previews & MP4s safely
PROJECTS_DIR = ROOT_DIR / "projects"
if PROJECTS_DIR.exists():
    app.mount("/media/projects", StaticFiles(directory=str(PROJECTS_DIR)), name="projects-media")

SKILLS_DIR = ROOT_DIR / ".agents" / "skills"
if SKILLS_DIR.exists():
    app.mount("/media/skills", StaticFiles(directory=str(SKILLS_DIR)), name="skills-media")

# Map style IDs to curated real rendered previews & category metadata
STYLE_META_MAP: dict[str, dict[str, Any]] = {
    "ink-press": {
        "category": "产品/动效",
        "backdrop": "ink-press",
        "pipeline": "product-promo",
        "audio_preset": "editorial-vox",
        "caption_style": "vox-cutout",
        "preview_img": "/media/projects/shotcraft-showcase/snapshots/frame-00-at-1.5s.png",
        "preview_video": "/media/projects/shotcraft-showcase/out/shotcraft-showcase.mp4",
        "cn_name": "Ink Press 纸墨产品风",
        "short_desc": "暖纸底 + 衬线大字 + Shotcraft 3D 遮罩与爆炸拆解镜头，适合 SaaS 与产品发布。",
    },
    "flat-motion-graphics": {
        "category": "产品/动效",
        "backdrop": "kinetic",
        "pipeline": "animation",
        "audio_preset": "tech-kinetic",
        "caption_style": "scifi-hud",
        "preview_img": "/media/projects/jensen-ceo-kinetic/snapshots/frame-04-at-12.5s.png",
        "preview_video": "/media/projects/jensen-ceo-kinetic/out/jensen-ceo-kinetic.mp4",
        "cn_name": "高能扁平快闪风",
        "short_desc": "2 秒微节拍、连续推拉运镜与巨型动态字效，适合热点快评与短视频强钩子。",
    },
    "clean-professional": {
        "category": "白板/调查",
        "backdrop": "minimal-light",
        "pipeline": "animated-explainer",
        "audio_preset": "tech-kinetic",
        "caption_style": "scifi-hud",
        "preview_img": "/media/projects/jensen-ceo-scifi/my-video/snapshots/frame-01-at-18s.png",
        "preview_video": "/media/projects/jensen-ceo-scifi/my-video/out/jensen-ceo-scifi.mp4",
        "cn_name": "清爽商务科普风",
        "short_desc": "结构化数据图表、环形仪表与稳健缓动，适合企业介绍与科技简报。",
    },
    "premium-minimalist": {
        "category": "产品/动效",
        "backdrop": "ink-press",
        "pipeline": "animated-explainer",
        "audio_preset": "art-warm",
        "caption_style": "editorial-negative",
        "preview_img": None,
        "preview_video": "/media/projects/demos/renders/code-to-screen.mp4",
        "cn_name": "高级杂志极简风",
        "short_desc": "非对称大留白网格与克制揭晓动效，适合旗舰叙事与投资人路演。",
    },
    "vangogh-impasto": {
        "category": "艺术画风",
        "backdrop": "vangogh",
        "pipeline": "art-motion",
        "audio_preset": "art-warm",
        "caption_style": "museum-serif",
        "preview_img": "/media/projects/vangogh-art-motion/snapshots/frame-01-at-6s.png",
        "preview_video": "/media/projects/vangogh-art-motion/out/vangogh-art-motion.mp4",
        "cn_name": "梵高厚涂星空风",
        "short_desc": "Canvas 数学流场驱动数千道油画厚涂笔触与旋转光晕，零 PPT 感诗意表达。",
    },
    "vox-editorial": {
        "category": "白板/调查",
        "backdrop": "vox",
        "pipeline": "investigation-longform",
        "audio_preset": "history-pentatonic",
        "caption_style": "vox-cutout",
        "preview_img": "/media/projects/tang-vox-collage/snapshots/frame-02-at-7.5s.png",
        "preview_video": "/media/projects/tang-vox-collage/out/tang-vox-collage.mp4",
        "cn_name": "Vox 编辑部剪纸拼贴",
        "short_desc": "半调网点、撕纸白边贴纸、牛皮胶带与荧光笔高亮，适合历史/商业深度拆解。",
    },
    "q-doodle-vertical": {
        "category": "手绘/涂鸦",
        "backdrop": "vox",
        "pipeline": "art-motion",
        "audio_preset": "editorial-vox",
        "caption_style": "vox-cutout",
        "preview_img": "/media/projects/hand-drawn-emo/snapshots/frame-00-at-3s.png",
        "preview_video": "/media/projects/hand-drawn-emo/out/hand-drawn-emo.mp4",
        "cn_name": "手绘涂鸦 & 视觉隐喻",
        "short_desc": "包含 23 套手绘配方（淡彩速写/小豆人/蜡笔童涂），将抽象文案转为具象故事画面。",
    },
    "excalidraw-whiteboard": {
        "category": "白板/调查",
        "backdrop": "whiteboard",
        "pipeline": "animation",
        "audio_preset": "editorial-vox",
        "caption_style": "vox-cutout",
        "preview_img": "/media/projects/simon-whiteboard-demo/snapshots/frame-02-at-8.2s.png",
        "preview_video": "/media/projects/simon-whiteboard-demo/out/simon-whiteboard-demo.mp4",
        "cn_name": "Excalidraw 边画边讲白板",
        "short_desc": "铅笔光标实时追踪笔尖逐笔画框、画圈与连线，适合原理与机制讲解。",
    },
    "minimalist-diagram": {
        "category": "白板/调查",
        "backdrop": "whiteboard",
        "pipeline": "animation",
        "audio_preset": "editorial-vox",
        "caption_style": "editorial-negative",
        "preview_img": "/media/projects/hand-drawn-character-world/snapshots/frame-03-at-8.5s.png",
        "preview_video": "/media/projects/hand-drawn-character-world/out/hand-drawn-character-world.mp4",
        "cn_name": "手绘长卷 & 极简图解",
        "short_desc": "支持 4800px 手绘长卷小人冒险或技术架构白板演进，彻底打破静态翻页。",
    },
    "popup-papercraft": {
        "category": "立体纸艺",
        "backdrop": "papercraft",
        "pipeline": "animation",
        "audio_preset": "art-warm",
        "caption_style": "museum-serif",
        "preview_img": "/media/projects/papercraft-lighthouse/snapshots/frame-02-at-7s.png",
        "preview_video": "/media/projects/papercraft-lighthouse/out/papercraft-lighthouse.mp4",
        "cn_name": "3D 立体折纸微距世界",
        "short_desc": "Three.js 哑光卡纸、地面铰链立起动效、柔和彩色投影与微距环绕运镜。",
    },
    "stop-motion-clay": {
        "category": "定格材质",
        "backdrop": "stopmotion",
        "pipeline": "stop-motion",
        "audio_preset": "art-warm",
        "caption_style": "museum-serif",
        "preview_img": None,
        "preview_video": None,
        "cn_name": "定格手工材质 (8 大材质)",
        "short_desc": "黏土/剪纸灯箱/铁皮/毛毡/纸箱/木偶/钩针/拼布，生图出动作表 + 代码一拍二定格驱动。",
    },
    "anime-ghibli": {
        "category": "艺术画风",
        "backdrop": "vangogh",
        "pipeline": "animated-explainer",
        "audio_preset": "art-warm",
        "caption_style": "museum-serif",
        "preview_img": None,
        "preview_video": None,
        "cn_name": "吉卜力温情水彩风",
        "short_desc": "柔和水彩洗染、舒缓叙事节奏与自然光影，适合情感与自然科普短片。",
    },
}


def load_styles() -> list[dict[str, Any]]:
    return scan_all_styles()


def load_pipelines() -> list[dict[str, Any]]:
    items = []
    for p in sorted((ROOT_DIR / "pipeline_defs").glob("*.yaml")):
        if p.stem == "framework-smoke":
            continue
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        stages = []
        raw_stages = data.get("stages", [])
        if isinstance(raw_stages, list):
            stages = [s.get("name") or s.get("id") for s in raw_stages if isinstance(s, dict)]
        elif isinstance(raw_stages, dict):
            stages = list(raw_stages.keys())
        items.append(
            {
                "id": p.stem,
                "name": data.get("name", p.stem),
                "description": (data.get("description") or "").strip(),
                "stages": stages,
            }
        )
    return items


def load_shotcraft_cards() -> list[dict[str, str]]:
    cards = []
    base = ROOT_DIR / ".agents" / "skills" / "shotcraft-shots" / "references" / "shots"
    if not base.exists():
        return cards
    for p in sorted(base.glob("*/*.md")):
        txt = p.read_text(encoding="utf-8")
        m = re.match(r"^---\s*\n(.*?)\n---", txt, re.S)
        meta: dict[str, str] = {}
        if m:
            for line in m.group(1).splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip()
        cards.append(
            {
                "category": p.parent.name,
                "id": p.stem,
                "name": meta.get("name", p.stem),
                "summary": meta.get("一句话", ""),
                "use": meta.get("适用", ""),
                "duration": meta.get("时长", ""),
            }
        )
    return cards


def load_sub_catalogs() -> dict[str, Any]:
    art_styles = [
        p.stem
        for p in sorted((ROOT_DIR / ".agents" / "skills" / "art-motion" / "references" / "风格配方").glob("*.md"))
        if p.stem not in {"INDEX", "_重做进度"}
    ]
    grammars = [
        p.stem for p in sorted((ROOT_DIR / ".agents" / "skills" / "art-motion" / "references" / "动画语法").glob("*.md"))
    ]
    lemo_materials = [
        p.name
        for p in sorted((ROOT_DIR / ".agents" / "skills" / "lemo-animi" / "styles").iterdir())
        if p.is_dir() and not p.name.startswith("_")
    ]
    return {
        "art_motion_styles_count": len(art_styles),
        "art_motion_grammars": grammars,
        "lemo_materials": lemo_materials,
    }


@app.get("/", response_class=HTMLResponse)
def index() -> FileResponse:
    return FileResponse(STUDIO_DIR / "index.html")


@app.get("/api/style-thumb/{style_id}.svg")
def get_style_thumb(style_id: str) -> Response:
    gen_svg = STUDIO_DIR / "generated_thumbs" / f"{style_id}.svg"
    if gen_svg.exists():
        return Response(
            content=gen_svg.read_text(encoding="utf-8"),
            media_type="image/svg+xml",
            headers={"Cache-Control": "no-cache"},
        )
    styles = {s["id"]: s for s in load_styles()}
    style = styles.get(style_id)
    if not style:
        raise HTTPException(status_code=404, detail=f"Style not found: {style_id}")
    svg = render_style_svg(style)
    return Response(content=svg, media_type="image/svg+xml", headers={"Cache-Control": "no-cache"})


FAVORITES_PATH = STUDIO_DIR / "favorites.json"


class FavoritesRequest(BaseModel):
    ids: list[str]


@app.get("/api/favorites")
def get_favorites() -> dict[str, Any]:
    if not FAVORITES_PATH.exists():
        return {"ids": []}
    try:
        data = json.loads(FAVORITES_PATH.read_text(encoding="utf-8"))
        return {"ids": data if isinstance(data, list) else []}
    except Exception:
        return {"ids": []}


@app.post("/api/favorites")
def save_favorites(req: FavoritesRequest) -> dict[str, Any]:
    FAVORITES_PATH.write_text(json.dumps(req.ids, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"status": "ok", "ids": req.ids}


@app.get("/api/catalog")
def get_catalog() -> dict[str, Any]:
    styles = load_styles()
    pipelines = load_pipelines()
    shots = load_shotcraft_cards()
    extra = load_sub_catalogs()
    return {
        "styles": styles,
        "pipelines": pipelines,
        "shots": shots,
        "extra": extra,
    }


class RecommendStylesRequest(BaseModel):
    prompt: str


@app.post("/api/recommend-styles")
def recommend_styles(req: RecommendStylesRequest) -> dict[str, Any]:
    if not req.prompt.strip():
        raise HTTPException(status_code=400, detail="请先输入一句话需求或主题")
    styles = load_styles()
    return recommend_styles_for_topic(req.prompt.strip(), styles)


class RefineScriptRequest(BaseModel):
    style_id: str
    prompt: str
    duration_sec: int | None = None


@app.post("/api/refine-script")
def refine_script(req: RefineScriptRequest) -> dict[str, Any]:
    if not req.prompt.strip():
        raise HTTPException(status_code=400, detail="请先输入一句话需求或主题")

    styles = {s["id"]: s for s in load_styles()}
    style = styles.get(req.style_id)
    if not style:
        raise HTTPException(status_code=404, detail=f"未找到风格: {req.style_id}")

    return build_style_aware_script(style, req.prompt.strip(), req.duration_sec)


@app.get("/api/voice-preview")
def voice_preview(voice: str = "zh-CN-YunxiNeural") -> FileResponse:
    allowed = {
        "zh-CN-YunxiNeural": "你好，这是云希的配音试听，节奏明快，适合科技与深度解说。",
        "zh-CN-XiaoxiaoNeural": "你好，这是晓晓的配音试听，温暖自然，适合故事与艺术科普。",
        "zh-CN-YunjianNeural": "你好，这是云健的配音试听，沉稳有力，适合商业与历史长片。",
        "zh-CN-XiaoyiNeural": "你好，这是晓伊的配音试听，活泼亲切，适合手绘日常与定格短剧。",
    }
    if voice not in allowed:
        raise HTTPException(status_code=400, detail=f"不支持的音色: {voice}")

    cache_dir = PROJECTS_DIR / "_cache" / "voice_previews"
    cache_dir.mkdir(parents=True, exist_ok=True)
    mp3_path = cache_dir / f"{voice}.mp3"
    if not mp3_path.exists():
        edge_bin = ROOT_DIR / ".venv" / "bin" / "edge-tts"
        if not edge_bin.exists():
            raise HTTPException(status_code=500, detail="未找到 .venv/bin/edge-tts")
        subprocess.run(
            [str(edge_bin), "--voice", voice, "--text", allowed[voice], "--write-media", str(mp3_path)],
            check=True,
            timeout=20,
        )
    return FileResponse(mp3_path, media_type="audio/mpeg")


class ProduceVideoRequest(BaseModel):
    brief_path: str


@app.post("/api/produce-video")
def produce_video(req: ProduceVideoRequest) -> dict[str, Any]:
    try:
        return produce_video_with_llm(req.brief_path)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


class DispatchRequest(BaseModel):
    style_id: str
    prompt: str
    aspect_ratio: str = "16:9"
    duration_sec: int | None = None
    refined_script: str | None = None
    caption_style: str | None = None
    caption_motion: str = "karaoke"
    audio_preset: str | None = None
    voice: str = "zh-CN-YunxiNeural"


@app.post("/api/dispatch")
def dispatch_task(req: DispatchRequest) -> dict[str, Any]:
    if not req.prompt.strip():
        raise HTTPException(status_code=400, detail="请输入想制作的主题或一句话需求")

    styles = {s["id"]: s for s in load_styles()}
    style = styles.get(req.style_id)
    if not style:
        raise HTTPException(status_code=404, detail=f"未找到风格: {req.style_id}")

    style_ctx = load_style_recipe_context(style)
    caption_style = req.caption_style or style["caption_style"]
    audio_preset = req.audio_preset or style["audio_preset"]

    inbox_dir = PROJECTS_DIR / "_inbox"
    inbox_dir.mkdir(parents=True, exist_ok=True)
    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    brief_path = inbox_dir / f"brief_{ts}_{req.style_id}.json"

    dur_label = f"{req.duration_sec}s" if (req.duration_sec and req.duration_sec > 0) else "按脚本与配音自动定长"
    brief = {
        "created_at": dt.datetime.now().isoformat(),
        "user_prompt": req.prompt.strip(),
        "refined_script": (req.refined_script or "").strip() or None,
        "style_id": req.style_id,
        "style_name": style["name"],
        "pipeline": style["pipeline"],
        "audio_preset": audio_preset,
        "voice": req.voice,
        "caption_style": caption_style,
        "caption_motion": req.caption_motion,
        "aspect_ratio": req.aspect_ratio,
        "duration_sec": req.duration_sec,
        "duration_mode": "fixed" if (req.duration_sec and req.duration_sec > 0) else "auto_by_script_and_tts",
        "style_context": style_ctx,
        "render_engine": "HyperFrames / Remotion (Pure Code, Zero Video AI)",
    }
    brief_path.write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")

    agent_command = (
        f"请读取 {brief_path.relative_to(ROOT_DIR)}（已附带风格配方、参考图 {style_ctx.get('reference_image')} 与确认脚本），"
        f"按 `{style['pipeline']}` 流水线 + `{req.style_id}`，配音 `{req.voice}`（{audio_preset}），"
        f"字幕 `{caption_style}`（{req.caption_motion}），制作一条 {dur_label}（{req.aspect_ratio}）的纯代码视频：{req.prompt.strip()}"
    )
    return {
        "status": "queued",
        "brief_path": str(brief_path),
        "brief": brief,
        "agent_command": agent_command,
    }
