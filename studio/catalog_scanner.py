"""Full-catalog scanner for OpenMontage Studio: merges styles/*.yaml and all imported skills."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parent.parent
STYLES_DIR = ROOT / "styles"
PIPELINES_DIR = ROOT / "pipeline_defs"
SKILLS_DIR = ROOT / ".agents" / "skills"
PROJECTS_DIR = ROOT / "projects"

# Verified rendered previews & metadata for top-level styles
STYLE_MEDIA: dict[str, dict[str, Any]] = {
    "ink-press": {
        "cn_name": "Ink Press 纸墨产品风",
        "pipeline": "product-promo",
        "audio_preset": "editorial-vox",
        "caption_style": "vox-cutout",
        "backdrop": "ink-press",
        "preview_img": "/media/projects/shotcraft-showcase/snapshots/frame-00-at-1.5s.png",
        "preview_video": "/media/projects/shotcraft-showcase/out/shotcraft-showcase.mp4",
        "best_for": "SaaS 产品发布、App 功能拆解、高质感品牌宣传",
        "visual_style": "暖纸底 + 衬线大字 + Shotcraft 3D 遮罩与爆炸拆解镜头",
    },
    "flat-motion-graphics": {
        "cn_name": "高能扁平快闪风",
        "pipeline": "animation",
        "audio_preset": "tech-kinetic",
        "caption_style": "scifi-hud",
        "backdrop": "kinetic",
        "preview_img": "/media/projects/jensen-ceo-kinetic/snapshots/frame-04-at-12.5s.png",
        "preview_video": "/media/projects/jensen-ceo-kinetic/out/jensen-ceo-kinetic.mp4",
        "best_for": "热点快评、商业观点输出、短视频强钩子开场",
        "visual_style": "2 秒微节拍 + 连续推拉运镜 + 巨型动态字效",
    },
    "clean-professional": {
        "cn_name": "清爽商务科普风",
        "pipeline": "animated-explainer",
        "audio_preset": "tech-kinetic",
        "caption_style": "scifi-hud",
        "backdrop": "minimal-light",
        "preview_img": "/media/projects/jensen-ceo-scifi/my-video/snapshots/frame-01-at-18s.png",
        "preview_video": "/media/projects/jensen-ceo-scifi/my-video/out/jensen-ceo-scifi.mp4",
        "best_for": "企业介绍、科技简报、结构化数据科普",
        "visual_style": "结构化数据图表 + 环形仪表 + 稳健缓动排版",
    },
    "premium-minimalist": {
        "cn_name": "高级杂志极简风",
        "pipeline": "animated-explainer",
        "audio_preset": "art-warm",
        "caption_style": "editorial-negative",
        "backdrop": "ink-press",
        "preview_img": None,
        "preview_video": "/media/projects/demos/renders/code-to-screen.mp4",
        "best_for": "旗舰产品叙事、投资人路演、高端品牌故事",
        "visual_style": "非对称大留白网格 + 克制揭晓动效 + 杂志衬线字",
    },
    "vangogh-impasto": {
        "cn_name": "梵高厚涂星空风",
        "pipeline": "art-motion",
        "audio_preset": "art-warm",
        "caption_style": "museum-serif",
        "backdrop": "vangogh",
        "preview_img": "/media/projects/vangogh-art-motion/snapshots/frame-01-at-6s.png",
        "preview_video": "/media/projects/vangogh-art-motion/out/vangogh-art-motion.mp4",
        "best_for": "艺术科普、诗意哲理短片、人文人物传记",
        "visual_style": "Canvas 数学流场驱动数千道油画厚涂笔触 + 旋转星空光晕",
    },
    "vox-editorial": {
        "cn_name": "Vox 编辑部剪纸拼贴",
        "pipeline": "investigation-longform",
        "audio_preset": "history-pentatonic",
        "caption_style": "vox-cutout",
        "backdrop": "vox",
        "preview_img": "/media/projects/tang-vox-collage/snapshots/frame-02-at-7.5s.png",
        "preview_video": "/media/projects/tang-vox-collage/out/tang-vox-collage.mp4",
        "best_for": "历史文化拆解、深度商业调查、新闻视觉化",
        "visual_style": "半调网点 + 撕纸白边贴纸 + 牛皮胶带与荧光笔高亮",
    },
    "q-doodle-vertical": {
        "cn_name": "Q版竖屏手绘故事",
        "pipeline": "art-motion",
        "audio_preset": "editorial-vox",
        "caption_style": "vox-cutout",
        "backdrop": "whiteboard",
        "preview_img": "/media/projects/hand-drawn-emo/snapshots/frame-00-at-3s.png",
        "preview_video": "/media/projects/hand-drawn-emo/out/hand-drawn-emo.mp4",
        "best_for": "9:16 竖屏情感日常、职场共鸣、生活小故事",
        "visual_style": "手绘情绪分镜 + 视觉隐喻插画 + 温暖手写字幕",
    },
    "excalidraw-whiteboard": {
        "cn_name": "Excalidraw 边画边讲白板",
        "pipeline": "animation",
        "audio_preset": "editorial-vox",
        "caption_style": "vox-cutout",
        "backdrop": "whiteboard",
        "preview_img": "/media/projects/simon-whiteboard-demo/snapshots/frame-02-at-8.2s.png",
        "preview_video": "/media/projects/simon-whiteboard-demo/out/simon-whiteboard-demo.mp4",
        "best_for": "技术原理拆解、工作流演示、知识教学",
        "visual_style": "铅笔光标实时追踪笔尖逐笔画框、画圈与连线",
    },
    "minimalist-diagram": {
        "cn_name": "手绘长卷 & 极简图解",
        "pipeline": "animation",
        "audio_preset": "editorial-vox",
        "caption_style": "editorial-negative",
        "backdrop": "whiteboard",
        "preview_img": "/media/projects/hand-drawn-character-world/snapshots/frame-03-at-8.5s.png",
        "preview_video": "/media/projects/hand-drawn-character-world/out/hand-drawn-character-world.mp4",
        "best_for": "长卷小人冒险叙事、系统架构演进、多阶段流程",
        "visual_style": "4800px 横向手绘长卷 + 镜头跟随小人行进与图解展开",
    },
    "popup-papercraft": {
        "cn_name": "3D 立体折纸微距世界",
        "pipeline": "animation",
        "audio_preset": "art-warm",
        "caption_style": "museum-serif",
        "backdrop": "papercraft",
        "preview_img": "/media/projects/papercraft-lighthouse/snapshots/frame-02-at-7s.png",
        "preview_video": "/media/projects/papercraft-lighthouse/out/papercraft-lighthouse.mp4",
        "best_for": "奇幻世界观展示、城市/基地微缩漫游、童话科普",
        "visual_style": "Three.js 哑光卡纸 + 地面铰链立起动效 + 柔和彩色投影",
    },
    "stop-motion-clay": {
        "cn_name": "黏土定格动画（代表）",
        "pipeline": "stop-motion",
        "audio_preset": "art-warm",
        "caption_style": "museum-serif",
        "backdrop": "stopmotion",
        "preview_img": "/media/skills/lemo-animi/styles/clay/poster.jpg",
        "preview_video": "/media/skills/lemo-animi/styles/clay/preview.mp4",
        "best_for": "日常轻喜剧、角色寓言、亲子绘本短片",
        "visual_style": "油性黏土质感 + 一拍二定格帧率 + 夸张压扁拉长表演",
    },
    "anime-ghibli": {
        "cn_name": "吉卜力温情水彩风",
        "pipeline": "animated-explainer",
        "audio_preset": "art-warm",
        "caption_style": "museum-serif",
        "backdrop": "vangogh",
        "preview_img": None,
        "preview_video": None,
        "best_for": "治愈系叙事、自然生态科普、温情品牌故事",
        "visual_style": "柔和水彩洗染 + 赛璐璐月牙影 + 舒缓自然光影",
    },
}

DEFAULT_PALETTES: dict[str, list[str]] = {
    "vangogh": ["#0D1B2A", "#1B3B6F", "#F4C430", "#7EC8E3"],
    "ink": ["#1B1A17", "#2E2B26", "#C8402F", "#EAE4D7"],
    "pop": ["#FFD23F", "#14213D", "#FF3B30", "#00A8E8"],
    "pixel": ["#14182E", "#242B4D", "#FFCC00", "#4ADE80"],
    "vapor": ["#120428", "#2B1055", "#FF2A85", "#00F5D4"],
    "bauhaus": ["#EFE9DD", "#1D4E89", "#D62828", "#F4A261"],
    "whiteboard": ["#FBF8F2", "#E8E2D5", "#D97757", "#2F5D62"],
    "papercraft": ["#1F1A16", "#3D2B1F", "#E07A5F", "#81B29A"],
    "stopmotion": ["#2A221B", "#4A3B2C", "#E07A5F", "#F2CC8F"],
    "swiss": ["#F4F1EA", "#1A1A1A", "#E63946", "#457B9D"],
    "kinetic": ["#141413", "#262523", "#D97757", "#6A9BCC"],
}


def _safe_yaml(path: Path) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _palette_obj(colors: list[str]) -> dict[str, Any]:
    c = list(colors) + ["#0F172A", "#F8FAFC", "#D97757", "#6A9BCC"]
    return {
        "background": c[0],
        "text": c[1] if c[1].lower() != c[0].lower() else "#F8FAFC",
        "primary": [c[2]],
        "accent": [c[3]],
        "swatches": c[:4],
    }


def _infer_backdrop(sid: str, text: str = "") -> str:
    s = f"{sid} {text}".lower()
    if any(k in s for k in ("vangogh", "postimp", "impression", "monet", "seurat", "renoir", "pissarro", "sisley", "gauguin", "chagall", "ghibli", "shinkai", "rembrandt", "munch", "klimt", "dali", "picasso", "hopper")):
        return "vangogh"
    if any(k in s for k in ("ink", "press", "水墨", "ma_yuan", "dunhuang", "朱墨")):
        return "ink-press"
    if any(k in s for k in ("vox", "collage", "editorial", "剪纸", "matisse", "shadow")):
        return "vox"
    if any(k in s for k in ("whiteboard", "doodle", "excalidraw", "hand", "xkcd", "crayon", "涂鸦", "手绘", "绘本", "速写", "水彩", "童画")):
        return "whiteboard"
    if any(k in s for k in ("papercraft", "paper-folk", "纸雕", "折纸")):
        return "papercraft"
    if any(k in s for k in ("stopmotion", "stop-motion", "clay", "wood", "felt", "crochet", "cardboard", "fabric", "tin", "定格")):
        return "stopmotion"
    return "kinetic"


def _infer_palette(sid: str, text: str = "") -> list[str]:
    s = f"{sid} {text}".lower()
    for key, toks in (
        ("pixel", ("8bit", "pixel", "像素", "gameboy")),
        ("vapor", ("vapor", "neon", "raytrace", "蒸汽波", "赛博")),
        ("pop", ("pop", "kirby", "haring", "波普", "漫威")),
        ("bauhaus", ("bauhaus", "construct", "cubism", "包豪斯", "构成", "立体")),
        ("swiss", ("swiss", "brody", "saul-bass", "minimal", "investigation")),
        ("ink", ("ink", "水墨", "ma_yuan", "朱墨", "dunhuang", "press")),
        ("whiteboard", ("whiteboard", "doodle", "xkcd", "crayon", "涂鸦", "手绘", "绘本")),
        ("papercraft", ("papercraft", "paper", "纸雕", "vox")),
        ("stopmotion", ("clay", "wood", "felt", "crochet", "cardboard", "fabric", "tin", "定格")),
        ("vangogh", ("vangogh", "monet", "impression", "ghibli", "shinkai", "klimt")),
    ):
        if any(tok in s for tok in toks):
            return DEFAULT_PALETTES[key]
    return DEFAULT_PALETTES["kinetic"]


def _resolve_thumb(sid: str, raw_url: str | None) -> str:
    if raw_url:
        rel = raw_url.lstrip("/")
        if rel.startswith("media/projects/") and (PROJECTS_DIR / rel[len("media/projects/"):]).exists():
            return raw_url
        if rel.startswith("media/skills/") and (SKILLS_DIR / rel[len("media/skills/"):]).exists():
            return raw_url
    gen = ROOT / "studio" / "generated_thumbs" / f"{sid}.svg"
    if gen.exists():
        return f"/api/style-thumb/{sid}.svg?v={int(gen.stat().st_mtime)}"
    return f"/api/style-thumb/{sid}.svg?v=2"


def _resolve_video(raw_url: str | None) -> str | None:
    if not raw_url:
        return None
    if raw_url.startswith(("https://", "http://")):
        return raw_url
    rel = raw_url.lstrip("/")
    if rel.startswith("media/projects/") and (PROJECTS_DIR / rel[len("media/projects/"):]).exists():
        return raw_url
    if rel.startswith("media/skills/") and (SKILLS_DIR / rel[len("media/skills/"):]).exists():
        return raw_url
    return None


def _scan_yaml_styles() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    paths = sorted(STYLES_DIR.glob("*.yaml")) + sorted((STYLES_DIR / "custom").glob("*.yaml"))
    for p in paths:
        sid = p.stem
        data = _safe_yaml(p)
        identity = data.get("identity", {}) if isinstance(data.get("identity"), dict) else {}
        vis = data.get("visual_language", {}) if isinstance(data.get("visual_language"), dict) else {}
        cp = vis.get("color_palette", {}) if isinstance(vis.get("color_palette"), dict) else {}
        meta = STYLE_MEDIA.get(sid, {})
        is_custom = p.parent.name == "custom"

        name = meta.get("cn_name") or identity.get("name") or sid
        best_for = meta.get("best_for") or identity.get("best_for") or "通用科普、产品介绍、叙事短片"
        visual_style = meta.get("visual_style") or identity.get("mood") or "OpenMontage 标准代码渲染样式"
        swatches = [
            cp.get("background", "#0F172A"),
            cp.get("text", "#F8FAFC"),
            (cp.get("primary") or ["#3B82F6"])[0] if isinstance(cp.get("primary"), list) else "#3B82F6",
            (cp.get("accent") or ["#F59E0B"])[0] if isinstance(cp.get("accent"), list) else "#F59E0B",
        ]
        backdrop = meta.get("backdrop") or _infer_backdrop(sid, visual_style)

        items.append({
            "id": sid,
            "name": str(name),
            "short_label": str(name),
            "category": "自定义风格" if is_custom else "核心代表风格",
            "source_badge": "custom" if is_custom else "core",
            "source_skill": "openmontage",
            "pipeline": meta.get("pipeline", "animated-explainer"),
            "audio_preset": meta.get("audio_preset", "editorial-vox"),
            "caption_style": meta.get("caption_style", "vox-cutout"),
            "short_desc": f"擅长：{best_for}",
            "best_for": str(best_for),
            "visual_style": str(visual_style),
            "backdrop": backdrop,
            "motif": sid,
            "preview_img": _resolve_thumb(sid, meta.get("preview_img")),
            "preview_video": _resolve_video(meta.get("preview_video")),
            "palette": {
                "background": swatches[0],
                "text": swatches[1],
                "primary": cp.get("primary", [swatches[2]]) if isinstance(cp.get("primary"), list) else [swatches[2]],
                "accent": cp.get("accent", [swatches[3]]) if isinstance(cp.get("accent"), list) else [swatches[3]],
                "swatches": swatches,
            },
        })
    return items


def _scan_art_motion_styles() -> list[dict[str, Any]]:
    index_path = SKILLS_DIR / "art-motion" / "references" / "风格配方" / "INDEX.md"
    if not index_path.exists():
        return []
    text = index_path.read_text(encoding="utf-8")
    items: list[dict[str, Any]] = []
    section = "材料层（通用题材）"
    seen: set[str] = set()

    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("## 新增研究配方"):
            section = "研究配方（单场景原型）"
        elif line.startswith("## 材料层"):
            section = "材料层（通用题材）"
        elif line.startswith("## 时代标本"):
            section = "时代标本（速通/穿越/致敬）"

        if not line.startswith("|") or line.startswith("|---") or line.startswith("| id ") or line.startswith("| 卡片 "):
            continue

        cols = [c.strip() for c in line.strip("|").split("|")]
        if len(cols) >= 6:
            raw_id = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", cols[0]).strip()
            if not re.match(r"^\d+_", raw_id) or raw_id in seen:
                continue
            seen.add(raw_id)
            name = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", cols[1]).strip()
            renderer = cols[2]
            motion = cols[3]
            quality = cols[5]
            best_for = (
                "历史速通、文化致敬、年代穿越故事"
                if "时代标本" in section
                else "任何题材（科普、产品故事、人文叙事）"
            )
            sid = f"art-{raw_id}"
            swatches = _infer_palette(raw_id, f"{name} {renderer}")
            showcase_mp4 = SKILLS_DIR / "art-motion" / "showcase" / f"{raw_id}.mp4"
            items.append({
                "id": sid,
                "name": name,
                "short_label": name,
                "category": "艺术史画风 (art-motion)",
                "source_badge": f"art · {quality}",
                "source_skill": "art-motion",
                "pipeline": "art-motion",
                "audio_preset": "art-warm",
                "caption_style": "museum-serif",
                "short_desc": f"擅长：{best_for}",
                "best_for": best_for,
                "visual_style": f"画法：{renderer}；动态：{motion}",
                "backdrop": _infer_backdrop(raw_id, f"{name} {renderer}"),
                "motif": raw_id,
                "preview_img": _resolve_thumb(sid, None),
                "preview_video": _resolve_video(f"/media/skills/art-motion/showcase/{raw_id}.mp4") if showcase_mp4.exists() else None,
                "palette": _palette_obj(swatches),
            })
        elif len(cols) == 3:
            m = re.search(r"(\d+_[a-z0-9_]+)", cols[0])
            if not m:
                continue
            raw_id = m.group(1)
            if raw_id in seen:
                continue
            seen.add(raw_id)
            parts = cols[1].split("：", 1)
            name = parts[0].strip()
            focus = parts[1].strip() if len(parts) > 1 else cols[1]
            sid = f"art-{raw_id}"
            swatches = _infer_palette(raw_id, name)
            items.append({
                "id": sid,
                "name": f"{name}（研究）",
                "short_label": name,
                "category": "艺术史画风 (art-motion)",
                "source_badge": "art · 研究",
                "source_skill": "art-motion",
                "pipeline": "art-motion",
                "audio_preset": "art-warm",
                "caption_style": "museum-serif",
                "short_desc": "擅长：艺术风格实验、人物/空间叙事短片",
                "best_for": "艺术风格实验、人物/空间叙事短片",
                "visual_style": f"核心质感：{focus}（单场景原型）",
                "backdrop": _infer_backdrop(raw_id, name),
                "motif": raw_id,
                "preview_img": _resolve_thumb(sid, None),
                "preview_video": None,
                "palette": _palette_obj(swatches),
            })
    return items


def _scan_hand_drawn_styles() -> list[dict[str, Any]]:
    styles_md = SKILLS_DIR / "hand-drawn-styles" / "STYLES.md"
    guidance_json = SKILLS_DIR / "hand-drawn-styles" / "catalog" / "style-guidance.json"
    if not styles_md.exists():
        return []

    guidance: dict[str, Any] = {}
    if guidance_json.exists():
        try:
            guidance = json.loads(guidance_json.read_text(encoding="utf-8")).get("styles", {})
        except Exception:
            guidance = {}

    items: list[dict[str, Any]] = []
    for raw in styles_md.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^##\s+(\d+(?:\.\d+)?)\s*[\.\s]\s*(.+)$", raw.strip())
        if not m:
            continue
        num, title = m.group(1).strip(), m.group(2).strip()
        g = guidance.get(num, {})
        suitable = [s.get("task", "") for s in g.get("suitable_for", []) if isinstance(s, dict) and s.get("task")]
        cues = [
            (c.get("description", "") if isinstance(c, dict) else str(c))
            for c in (g.get("selection_cues") or [])
        ]
        cues = [c for c in cues if c]
        best_for = "、".join(suitable[:3]) if suitable else "手绘故事、情绪表达、轻量科普图文"
        visual_style = "；".join(cues[:2]) if cues else f"{title}手绘插画质感"
        sid = f"hd-{num.replace('.', '_')}"
        swatches = _infer_palette(sid, title)
        items.append({
            "id": sid,
            "name": f"#{num} {title}",
            "short_label": title,
            "category": "手绘涂鸦 (hand-drawn)",
            "source_badge": f"hand #{num}",
            "source_skill": "hand-drawn-styles",
            "pipeline": "animated-explainer",
            "audio_preset": "editorial-vox",
            "caption_style": "vox-cutout",
            "short_desc": f"擅长：{best_for}",
            "best_for": best_for,
            "visual_style": visual_style,
            "backdrop": "whiteboard",
            "motif": f"hand-{title}",
            "preview_img": _resolve_thumb(sid, None),
            "preview_video": None,
            "palette": _palette_obj(swatches),
        })
    return items


def _scan_lemo_animi_styles() -> list[dict[str, Any]]:
    lemo_dir = SKILLS_DIR / "lemo-animi" / "styles"
    if not lemo_dir.exists():
        return []
    items: list[dict[str, Any]] = []
    for sj in sorted(lemo_dir.glob("*/style.json")):
        folder = sj.parent
        if folder.name.startswith("_"):
            continue
        try:
            data = json.loads(sj.read_text(encoding="utf-8"))
        except Exception:
            continue
        mat_id = str(data.get("id") or folder.name)
        name = str(data.get("name") or mat_id)
        line = str(data.get("line") or data.get("line_en") or "").strip()
        best = data.get("best") or {}
        best_subject = str(best.get("subject") or "定格角色短剧、寓言、日常喜剧").strip()
        best_light = str(best.get("light") or "实拍棚光").strip()

        thumb = ""
        if (folder / "poster.jpg").exists():
            thumb = f"/media/skills/lemo-animi/styles/{folder.name}/poster.jpg"
        elif (folder / "ref" / "character.png").exists():
            thumb = f"/media/skills/lemo-animi/styles/{folder.name}/ref/character.png"

        sid = f"lemo-{mat_id}"
        swatches = _infer_palette(mat_id, name)
        preview_vid = f"/media/skills/lemo-animi/styles/{folder.name}/preview.mp4" if (folder / "preview.mp4").exists() else None
        items.append({
            "id": sid,
            "name": name,
            "short_label": name,
            "category": "定格材质 (lemo-animi)",
            "source_badge": f"lemo · {mat_id}",
            "source_skill": "lemo-animi",
            "pipeline": "stop-motion",
            "audio_preset": "art-warm",
            "caption_style": "museum-serif",
            "short_desc": f"擅长：{best_subject}",
            "best_for": best_subject,
            "visual_style": f"{line}（材质：{mat_id}；布光：{best_light}）",
            "backdrop": "stopmotion",
            "motif": f"stopmotion-{mat_id}",
            "preview_img": _resolve_thumb(sid, thumb),
            "preview_video": _resolve_video(preview_vid),
            "palette": _palette_obj(swatches),
        })
    return items


def _scan_visual_style_gallery() -> list[dict[str, Any]]:
    gal_dir = SKILLS_DIR / "visual-style" / "references" / "gallery"
    if not gal_dir.exists():
        return []
    presets = {
        "game-boy-color": ("Game Boy 掌机像素", "复古游戏评测、8-bit 怀旧科普", "4阶像素点阵 + 掌机边框 + 复古像素字体", "pixel"),
        "mueller-brockmann-swiss": ("瑞士国际主义网格", "设计系统、架构拆解、数据报告", "严格数学网格 + 非对称排版 + 高对比纯色块", "swiss"),
        "neville-brody-industrial": ("工业实验排版", "先锋科技发布、硬核品牌片", "粗重无衬线字体 + 工业标尺线 + 反差构图", "bauhaus"),
        "saul-bass-cinematic": ("索尔·巴斯电影片头风", "悬疑叙事、商业人物传记、高张力开场", "几何剪纸轮廓 + 红黑高反差 + 动态切分片头", "vox"),
        "heygen-ai-video": ("现代数字人演播室", "口播讲解、课程导学、商业汇报", "清晰演播室构图 + 信息卡片分屏 + 现代字幕条", "kinetic"),
    }
    items: list[dict[str, Any]] = []
    for p in sorted(gal_dir.glob("*.visual-style.md")):
        key = p.name.replace(".visual-style.md", "")
        name, best_for, visual_style, motif = presets.get(
            key, (key, "品牌设计系统展示", "结构化视觉设计规范", "kinetic")
        )
        sid = f"vs-{key}"
        swatches = _infer_palette(key, motif)
        items.append({
            "id": sid,
            "name": name,
            "short_label": name,
            "category": "设计系统 (visual-style)",
            "source_badge": "visual-style",
            "source_skill": "visual-style",
            "pipeline": "animated-explainer",
            "audio_preset": "tech-kinetic",
            "caption_style": "scifi-hud",
            "short_desc": f"擅长：{best_for}",
            "best_for": best_for,
            "visual_style": visual_style,
            "backdrop": _infer_backdrop(key, motif),
            "motif": motif,
            "preview_img": _resolve_thumb(sid, None),
            "preview_video": None,
            "palette": _palette_obj(swatches),
        })
    return items


def _scan_extra_skill_styles() -> list[dict[str, Any]]:
    inv_pipe = PIPELINES_DIR / "investigation-longform.yaml"
    if not inv_pipe.exists():
        return []
    swatches = ["#101216", "#F8FAFC", "#E63946", "#F4A261"]
    return [{
        "id": "simon-investigation",
        "name": "调查长片暗调档案风",
        "short_label": "调查长片档案",
        "category": "核心代表风格",
        "source_badge": "simon-skills",
        "source_skill": "simon-skills",
        "pipeline": "investigation-longform",
        "audio_preset": "editorial-vox",
        "caption_style": "vox-cutout",
        "short_desc": "擅长：深度调查、商业内幕、事件复盘长片",
        "best_for": "深度调查、商业内幕、悬案/事件复盘长片",
        "visual_style": "暗调档案底色 + 证据链条高亮 + 多阶段时间轴推进",
        "backdrop": "ink-press",
        "motif": "swiss",
        "preview_img": _resolve_thumb("simon-investigation", None),
        "preview_video": None,
        "palette": _palette_obj(swatches),
    }]


def _scan_lemo_opuscar_styles() -> list[dict[str, Any]]:
    opus_dir = SKILLS_DIR / "lemo-opuscar" / "styles"
    if not opus_dir.exists():
        return []
    uses_cn: dict[str, str] = {}
    i18n_path = SKILLS_DIR / "lemo-opuscar" / "i18n.json"
    if i18n_path.exists():
        try:
            uses_cn = json.loads(i18n_path.read_text(encoding="utf-8")).get("uses_cn", {})
        except Exception:
            pass
    items: list[dict[str, Any]] = []
    for sj in sorted(opus_dir.glob("*/style.json")):
        folder = sj.parent
        if folder.name.startswith("_"):
            continue
        try:
            data = json.loads(sj.read_text(encoding="utf-8"))
        except Exception:
            continue
        slug = str(data.get("slug") or folder.name)
        num = str(data.get("num") or "").strip()
        name = str(data.get("cn") or data.get("en") or slug).strip()
        cat_cn = str(data.get("category_cn") or "电影风格").strip()
        line_cn = str(data.get("line_cn") or data.get("line") or "").strip()
        uses = data.get("uses") or []
        cn_uses = [uses_cn.get(str(u), str(u)) for u in uses[:3]] if isinstance(uses, list) else []
        best_for = "、".join(cn_uses) if cn_uses else cat_cn

        sid = f"opuscar-{slug}"
        swatches = _infer_palette(slug, f"{name} {cat_cn}")
        preview_vid = f"https://github.com/lemomo-ai/lemo-opuscar/releases/download/films/{slug}.mp4"
        items.append({
            "id": sid,
            "name": name,
            "short_label": name,
            "category": f"Opuscar · {cat_cn}",
            "source_badge": f"opuscar · #{num}" if num else "opuscar",
            "source_skill": "lemo-opuscar",
            "pipeline": "lemo-opuscar",
            "audio_preset": "art-warm",
            "caption_style": "museum-serif",
            "short_desc": f"擅长：{best_for}",
            "best_for": best_for,
            "visual_style": line_cn or f"{name}（{cat_cn}）",
            "backdrop": _infer_backdrop(slug, f"{name} {cat_cn}"),
            "motif": f"opuscar-{slug}",
            "preview_img": _resolve_thumb(sid, None),
            "preview_video": _resolve_video(preview_vid),
            "palette": _palette_obj(swatches),
        })
    return items


def _infer_execution_mode(sid: str, source_skill: str) -> str:
    if sid.startswith(("opuscar-", "art-")) or sid in {"vangogh-impasto", "popup-papercraft"}:
        return "pure_code_canvas"
    if sid.startswith(("lemo-", "hd-")) or sid in {"stop-motion-clay", "q-doodle-vertical", "anime-ghibli"}:
        return "image_plus_code"
    return "remotion_shotcraft"


def scan_all_styles() -> list[dict[str, Any]]:
    """Aggregate all top-level styles and sub-styles from all imported skills."""
    all_items: list[dict[str, Any]] = []
    all_items.extend(_scan_yaml_styles())
    all_items.extend(_scan_lemo_animi_styles())
    all_items.extend(_scan_lemo_opuscar_styles())
    all_items.extend(_scan_art_motion_styles())
    all_items.extend(_scan_hand_drawn_styles())
    all_items.extend(_scan_visual_style_gallery())
    all_items.extend(_scan_extra_skill_styles())
    for item in all_items:
        item.setdefault("execution_mode", _infer_execution_mode(item["id"], item.get("source_skill", "")))
    return all_items
