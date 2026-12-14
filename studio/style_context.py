"""Style recipe & reference-image context loader + style-aware script builder."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT_DIR / ".agents" / "skills"
STYLES_DIR = ROOT_DIR / "styles"


def _load_env_vars() -> dict[str, str]:
    env = dict(os.environ)
    env_path = ROOT_DIR / ".env"
    if env_path.exists():
        for raw in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and v and k not in env:
                env[k] = v
    return env


def _read_excerpt(path: Path, max_chars: int = 700) -> str:
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8", errors="ignore").strip()
    # Strip YAML frontmatter if present
    text = re.sub(r"^---\s*\n.*?\n---\s*\n", "", text, flags=re.S)
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    joined = "\n".join(lines)
    return joined[:max_chars] + ("..." if len(joined) > max_chars else "")


def load_style_recipe_context(style: dict[str, Any]) -> dict[str, Any]:
    """Load concrete recipe excerpts, constraints, and reference image for the selected style."""
    sid = str(style.get("id", ""))
    src = str(style.get("source_skill", ""))
    backdrop = str(style.get("backdrop", "kinetic"))

    recipe_path: Path | None = None
    excerpt = ""

    if sid.startswith("art-"):
        raw_id = sid[4:]
        p = SKILLS_DIR / "art-motion" / "references" / "风格配方" / f"{raw_id}.md"
        if p.exists():
            recipe_path = p
            excerpt = _read_excerpt(p, 750)
    elif sid.startswith("lemo-"):
        mat = sid[5:]
        p = SKILLS_DIR / "lemo-animi" / "styles" / mat / "STYLE.md"
        if p.exists():
            recipe_path = p
            excerpt = _read_excerpt(p, 750)
    elif sid.startswith("opuscar-"):
        slug = sid[8:]
        p = SKILLS_DIR / "lemo-opuscar" / "styles" / slug / "STYLE.md"
        if p.exists():
            recipe_path = p
            excerpt = _read_excerpt(p, 8000)
        demo_md = SKILLS_DIR / "lemo-opuscar" / "styles" / slug / "DEMO.md"
        if demo_md.exists():
            headings = [
                line.strip()
                for line in demo_md.read_text(encoding="utf-8", errors="ignore").splitlines()
                if line.lstrip().startswith("#")
            ][:10]
            if headings:
                excerpt = excerpt + "\n\n【官方分镜结构参考（仅借鉴节奏，勿照搬案例内容）】\n" + "\n".join(headings)
    elif sid.startswith("hd-"):
        num = sid[3:].replace("_", ".")
        st_md = SKILLS_DIR / "hand-drawn-styles" / "STYLES.md"
        if st_md.exists():
            recipe_path = st_md
            txt = st_md.read_text(encoding="utf-8", errors="ignore")
            m = re.search(rf"(##\s+{re.escape(num)}[\.\s].*?)(?=\n##\s+|\Z)", txt, flags=re.S)
            if m:
                excerpt = m.group(1).strip()[:750]
    elif sid.startswith("vs-"):
        key = sid[3:]
        p = SKILLS_DIR / "visual-style" / "references" / "gallery" / f"{key}.visual-style.md"
        if p.exists():
            recipe_path = p
            excerpt = _read_excerpt(p, 750)
    else:
        for cand in (STYLES_DIR / f"{sid}.yaml", STYLES_DIR / "custom" / f"{sid}.yaml"):
            if cand.exists():
                recipe_path = cand
                excerpt = _read_excerpt(cand, 750)
                break

    rules_map = {
        "vangogh": "用流场笔触/媒介材质直接讲故事；禁止白底黑字 PPT 标题卡；文字帧 ≤30%，靠签名转场推进情绪。",
        "ink-press": "暖纸底 + 衬线大字 + Shotcraft 3D 遮罩/爆炸拆解；每 2–4 秒一次干脆视觉转场。",
        "vox": "半调网点底纸 + 撕纸白边贴纸飞入 + 牛皮胶带固定 + 荧光笔实时划重点，适合证据链推进。",
        "whiteboard": "铅笔光标逐笔绘制图框与连线，或让手绘小人随镜头横向行进，边画边讲。",
        "papercraft": "Three.js 哑光卡纸世界：所有建筑/地形从地面铰链立起，搭配柔和彩色投影与微距环绕运镜。",
        "stopmotion": "一拍二（12fps）定格律动 + 手工材质道具微距特写 + ‘尝试-受阻-反转’轻喜剧结构。",
        "kinetic": "2 秒微节拍快切 + 连续推拉运镜 + 巨型动态字效与数据可视化冲击。",
    }

    craft_rule = (
        "严格遵循该风格的真实物理媒介与渲染管线，严禁做成白底黑字 PPT 卡片堆砌或通用扁平贴纸。"
        if sid.startswith("opuscar-")
        else rules_map.get(backdrop, rules_map["kinetic"])
    )

    return {
        "style_id": sid,
        "style_name": style.get("name", sid),
        "source_skill": src,
        "best_for": style.get("best_for", ""),
        "visual_style": style.get("visual_style", ""),
        "reference_image": style.get("preview_img"),
        "recipe_source": str(recipe_path.relative_to(ROOT_DIR)) if recipe_path else None,
        "recipe_excerpt": excerpt or style.get("visual_style", ""),
        "scene_craft_rules": craft_rule,
    }


def _load_shot_catalog_summary(max_per_cat: int = 5) -> str:
    """Summarize available Shotcraft shot cards by category for scriptwriter reference."""
    base = SKILLS_DIR / "shotcraft-shots" / "references" / "shots"
    if not base.exists():
        return ""
    by_cat: dict[str, list[str]] = {}
    for p in sorted(base.glob("*/*.md")):
        cat = p.parent.name
        if len(by_cat.get(cat, [])) >= max_per_cat:
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        m = re.match(r"^---\s*\n(.*?)\n---", txt, re.S)
        name = p.stem
        if m:
            for line in m.group(1).splitlines():
                if line.startswith("name:"):
                    name = line.split(":", 1)[1].strip()
                    break
        by_cat.setdefault(cat, []).append(f"{p.stem}({name})")
    return "\n".join(f"- {cat}: {', '.join(items)}" for cat, items in by_cat.items())


def _call_studio_llm(ctx: dict[str, Any], topic: str, duration_sec: int | None) -> dict[str, Any] | None:
    env = _load_env_vars()
    base_url = env.get("STUDIO_LLM_BASE_URL", "").rstrip("/")
    api_key = env.get("STUDIO_LLM_API_KEY", "")
    model = env.get("STUDIO_LLM_MODEL", "deepseek-v4-pro")
    if not base_url or not api_key:
        return None

    dur_hint = (
        f"总时长必须严格等于 {duration_sec} 秒：请把分镜各镜头的 duration_sec 精确分配，所有镜头 duration_sec 之和必须正好等于 {duration_sec} 秒（不可多不可少）。"
        if (duration_sec and duration_sec > 0)
        else "按故事结构自然安排分镜，总时长控制在 60 到 180 秒之间（最低 60 秒、最高不超过 180 秒），镜头数量按内容需要自行决定，每句旁白语速约 4 字/秒。"
    )
    sid = ctx.get("style_id", "")
    shot_catalog = "" if sid.startswith(("opuscar-", "lemo-", "hd-")) else _load_shot_catalog_summary()

    system_prompt = (
        "你是 OpenMontage 纯代码视频平台的顶级编剧、分镜导演兼镜头语言架构师。\n"
        "你的任务是根据用户选定的【视觉风格配方】、【视频命题】以及【底座镜头配方库】，写出真正有知识深度、有反转张力、且画面描写完全贴合该风格媒介的分镜脚本，并明确指出该脚本适配哪些底座镜头风格。\n"
        "铁律：\n"
        "1. 黄金前 3 秒必须用具体视觉动作/反直觉事实开场，严禁出现“大家好”“今天我们来学习”“欢迎来到”等废话，严禁纯白/黑底标题卡。\n"
        "2. 叙事遵循戏剧弧（HOOK 钩子 → SETUP 知识缺口 → BUILD 因此/但是因果推进 → CLIMAX 顿悟反转 → LANDING 一句话收束）。\n"
        "3. 画面描写（visual）必须使用所选风格的真实渲染手法与母题（禁止泛泛写“展示PPT文字”），文字主导帧 ≤30%。\n"
        "4. 必须结合【底座镜头配方库】，为每个分镜指定最匹配的 `shot_style`（如 `opening/letterspace-materialize` 或 `data/counter-up`），并在 `recommended_shots` 中总结本脚本最适配的 3-5 个镜头风格及原因。\n"
        "5. 只输出严格合法的 JSON，格式为：\n"
        "{\"beats\": [{\"label\": \"HOOK · ...\", \"duration_sec\": 5, \"shot_style\": \"category/shot-id\", \"visual\": \"...\", \"narration\": \"...\"}], \"recommended_shots\": [{\"shot_id\": \"category/shot-id\", \"reason\": \"...\"}]}"
    )

    shot_section = f"【底座镜头配方库（供适配参考）】\n{shot_catalog}\n\n" if shot_catalog else ""
    user_prompt = (
        f"【视频命题】{topic}\n"
        f"【时长要求】{dur_hint}\n"
        f"【选定风格】{ctx['style_name']}（{ctx['style_id']}）\n"
        f"【该风格擅长内容】{ctx['best_for']}\n"
        f"【该风格展示样式】{ctx['visual_style']}\n"
        f"【该风格创作铁律】{ctx['scene_craft_rules']}\n"
        f"【完整风格配方参考】\n{ctx['recipe_excerpt'][:1800]}\n\n"
        f"{shot_section}"
        "请直接输出 JSON 对象（不要加 markdown 代码块以外的解释）。"
    )

    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.65,
        "response_format": {"type": "json_object"},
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

    content = body["choices"][0]["message"]["content"].strip()
    # Strip optional ```json ... ``` fences
    m = re.search(r"\{.*\}", content, flags=re.S)
    if not m:
        return None
    raw_json = m.group(0)
    try:
        parsed = json.loads(raw_json, strict=False)
    except json.JSONDecodeError:
        repaired = re.sub(r",\s*([}\]])", r"\1", raw_json)
        parsed = json.loads(repaired, strict=False)
    raw_beats = parsed.get("beats")
    if not isinstance(raw_beats, list) or not raw_beats:
        return None
    return {
        "beats": raw_beats,
        "recommended_shots": parsed.get("recommended_shots") or [],
    }


def _enforce_duration(beats: list[dict[str, Any]], explicit_sec: int | None) -> None:
    """Scale beat durations so their sum matches the target total.

    - Explicit seconds wins: clamp into [60, 180] and scale so the sum equals it exactly.
    - Story mode (None): keep the LLM's natural total but clamp it into [60, 180].
    """
    if not beats:
        return
    raw_total = sum(int(b.get("duration_sec") or 0) for b in beats)
    if explicit_sec and explicit_sec > 0:
        target = max(60, min(180, int(explicit_sec)))
    else:
        target = max(60, min(180, raw_total))
    if raw_total <= 0 or raw_total == target:
        return
    scale = target / raw_total
    acc = 0
    for i, b in enumerate(beats):
        if i == len(beats) - 1:
            b["duration_sec"] = target - acc
        else:
            b["duration_sec"] = max(2, round(int(b.get("duration_sec") or 0) * scale))
            acc += b["duration_sec"]
    t = 0
    for b in beats:
        b["time_range"] = f"{t:02d}s - {t + b['duration_sec']:02d}s"
        t += b["duration_sec"]


def build_style_aware_script(
    style: dict[str, Any],
    topic: str,
    duration_sec: int | None = None,
) -> dict[str, Any]:
    """Build a style-grounded storyboard script via deepseek-v4-pro (with template fallback)."""
    ctx = load_style_recipe_context(style)
    env = _load_env_vars()
    llm_model = env.get("STUDIO_LLM_MODEL", "deepseek-v4-pro")

    script_engine = "fallback-template"
    llm_error: str | None = None
    beats: list[dict[str, Any]] = []
    recommended_shots: list[dict[str, Any]] = []

    try:
        llm_res = _call_studio_llm(ctx, topic, duration_sec)
        if llm_res and llm_res.get("beats"):
            t = 0
            for idx, b in enumerate(llm_res["beats"]):
                dur = max(2, int(b.get("duration_sec") or 6))
                start_s, end_s = t, t + dur
                t = end_s
                beats.append({
                    "index": idx + 1,
                    "label": str(b.get("label") or f"SCENE {idx+1}"),
                    "time_range": f"{start_s:02d}s - {end_s:02d}s",
                    "duration_sec": dur,
                    "shot_style": str(b.get("shot_style") or "").strip(),
                    "visual": str(b.get("visual") or "").strip(),
                    "narration": str(b.get("narration") or "").strip(),
                })
            if isinstance(llm_res.get("recommended_shots"), list):
                recommended_shots = llm_res["recommended_shots"]
            script_engine = llm_model
    except Exception as exc:
        llm_error = str(exc)

    if not beats:
        target = duration_sec if (duration_sec and duration_sec > 0) else 75
        b1 = max(3, round(target * 0.14))
        b2 = max(6, round(target * 0.28))
        b3 = max(6, round(target * 0.34))
        b4 = max(4, target - b1 - b2 - b3)
        backdrop = str(style.get("backdrop", "kinetic"))
        sname = style.get("name", style.get("id", ""))
        if backdrop == "stopmotion":
            visuals = [
                f"微距镜头推近手工材质主角与核心道具，一拍二定格动作直接抛出「{topic}」的冲突瞬间。",
                f"角色第一次尝试解决「{topic}」中的难题，材质道具夸张变形（压扁/拉长）但意外失败。",
                f"切换中景并加入新道具反转，第三次尝试豁然开朗，展现「{topic}」的核心机制。",
                "角色与道具定格定帧，暖色棚光收束，极简落版。",
            ]
        elif backdrop == "vox":
            visuals = [
                f"牛皮纸网格底 + 撕纸贴纸弹入核心物品/数据数字，荧光笔直接划出「{topic}」最大反差。",
                "多张剪报与档案卡片带牛皮胶带依次贴上，对比展示表面现象与真实原因。",
                "半调网点背景切换，关键证据放大特写 + 红色箭头连线揭示底层真相。",
                "全屏拼贴收束到核心结论卡片，干净留白收尾。",
            ]
        elif backdrop == "whiteboard":
            visuals = [
                f"铅笔光标从空白画布直接画出代表「{topic}」的主角小人/核心草图，前 3 秒动起来。",
                "镜头横向平移，笔尖顺着因果箭头依次勾勒出问题拆解图与对比框。",
                "高亮彩色马克笔圈出最关键的转折节点，小人完成动作交互给出解法。",
                "镜头拉远展示完整手绘思维导图全貌，一句话总结落版。",
            ]
        elif backdrop == "papercraft":
            visuals = [
                f"微距俯拍，代表「{topic}」的卡纸主体从折叠地面沿铰链缓缓立起，投下柔和彩色影。",
                "镜头低角度穿行立体纸艺场景，各层卡纸机关随旁白依次翻折展开。",
                "聚光灯打向中央立体主结构，纸艺零件联动演示核心原理。",
                "镜头缓缓拉升为全景立体书微缩模型，自然收尾。",
            ]
        elif backdrop == "ink-press":
            visuals = [
                f"暖纸底上超大衬线主字与「{topic}」3D 遮罩视窗同步切入，拒绝静态标题页。",
                "Shotcraft 卡片以 3D 透视滑入，用清晰动效拆解结构与数据变化。",
                "触发爆炸拆解/焦点高亮镜头，把最核心的洞察推至视觉中心。",
                "干净负空间排版收束，底部等宽信息条淡出。",
            ]
        else:
            visuals = [
                f"以「{sname}」特有的笔触/光影动效直接切入「{topic}」具象场景，前 3 秒制造视觉钩子。",
                f"保持单套锁定色板推进画面演进（{ctx['visual_style'][:48]}），文字占比控制在 30% 以内。",
                "触发该风格的签名转场，用强烈对比或核心母题动作呈现关键反转与洞察。",
                "核心视觉母题缓慢定格，留出呼吸感完成收尾。",
            ]
        narrations = [
            f"说起「{topic}」，大多数人的第一反应其实恰好相反——真正决定结果的关键，往往藏在最容易被忽略的细节里。",
            f"如果把「{topic}」拆开来看，表面上看似复杂的表象，背后其实是由两股核心力量相互拉扯推动的。",
            f"真正的转折点在于：当你换一个视角重新连接这些要素，原本卡住的局面会瞬间打通，这就是最核心的底层逻辑。",
            f"看懂了这一层，下次再遇到「{topic}」，你就能一眼抓住本质。",
        ]
        t = 0
        labels = ["HOOK · 视觉钩子", "SETUP · 拆解铺垫", "CLIMAX · 核心反转", "LANDING · 收束落版"]
        for idx, dur in enumerate([b1, b2, b3, b4]):
            start_s, end_s = t, t + dur
            t = end_s
            beats.append({
                "index": idx + 1,
                "label": labels[idx],
                "time_range": f"{start_s:02d}s - {end_s:02d}s",
                "duration_sec": dur,
                "visual": visuals[idx],
                "narration": narrations[idx],
            })

    _enforce_duration(beats, duration_sec)

    total = sum(b["duration_sec"] for b in beats)
    lines = [
        f"【命题】{topic}",
        f"【选定风格】{ctx['style_name']}（{ctx['style_id']}）｜ 编剧引擎：{script_engine}",
        f"【风格技法】{ctx['scene_craft_rules']}",
        "",
    ]
    for b in beats:
        shot_tag = f" ｜ 适配镜头：{b['shot_style']}" if b.get("shot_style") else ""
        lines.append(f"[{b['time_range']}] {b['label']}（{b['duration_sec']}s{shot_tag}）")
        lines.append(f"  画面：{b['visual']}")
        lines.append(f"  旁白：{b['narration']}")
        lines.append("")

    if recommended_shots:
        lines.append("【本脚本适配的底座镜头风格推荐】")
        for rs in recommended_shots:
            if isinstance(rs, dict):
                lines.append(f"  - {rs.get('shot_id', '')}：{rs.get('reason', '')}")
        lines.append("")

    return {
        "suggested_duration_sec": total,
        "script_engine": script_engine,
        "llm_error": llm_error,
        "pipeline_stages": ["idea", "script", "scene_plan", "assets(TTS+BGM)", "edit", "compose", "publish"],
        "style_context": ctx,
        "beats": beats,
        "recommended_shots": recommended_shots,
        "script_text": "\n".join(lines).strip(),
    }


def recommend_styles_for_topic(topic: str, styles: list[dict[str, Any]]) -> dict[str, Any]:
    """Recommend 3 best-fitting styles from the catalog for a given topic."""
    env = _load_env_vars()
    base_url = env.get("STUDIO_LLM_BASE_URL", "").rstrip("/")
    api_key = env.get("STUDIO_LLM_API_KEY", "")
    model = env.get("STUDIO_LLM_MODEL", "deepseek-v4-pro")

    by_id = {s["id"]: s for s in styles}
    picks: list[dict[str, Any]] = []
    engine = "keyword-fallback"

    if base_url and api_key:
        compact_catalog = "\n".join(
            f"{s['id']} | {s['name']} | {s['category']} | {s.get('best_for', '')}"
            for s in styles
        )
        sys_prompt = (
            "你是 OpenMontage 视频平台的视觉总监。请根据用户的【视频命题】，从【风格目录】中挑选 3 个最契合、且彼此视觉差异明显的风格。\n"
            "只输出严格合法的 JSON：{\"recommendations\": [{\"id\": \"风格id\", \"reason\": \"一句话说明为什么契合该命题（15-30字）\"}]}"
        )
        user_prompt = f"【视频命题】{topic}\n\n【风格目录】\n{compact_catalog[:12000]}"
        payload = json.dumps({
            "model": model,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.6,
        }).encode("utf-8")
        try:
            req = urllib.request.Request(
                f"{base_url}/chat/completions",
                data=payload,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            )
            with urllib.request.urlopen(req, timeout=25) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"].strip()
            m = re.search(r"\{.*\}", content, flags=re.S)
            if m:
                parsed = json.loads(m.group(0), strict=False)
                for item in parsed.get("recommendations", []):
                    sid = str(item.get("id", "")).strip()
                    if sid in by_id and all(p["id"] != sid for p in picks):
                        picks.append({
                            "id": sid,
                            "reason": str(item.get("reason") or "视觉风格与命题高度契合").strip(),
                        })
                    if len(picks) == 3:
                        break
                if picks:
                    engine = model
        except Exception:
            pass

    if len(picks) < 3:
        tokens = [t for t in re.split(r"[\s,，。！？、]+", topic.lower()) if t]
        scored = []
        for s in styles:
            if any(p["id"] == s["id"] for p in picks):
                continue
            hay = f"{s['name']} {s['category']} {s.get('best_for', '')} {s.get('visual_style', '')}".lower()
            score = sum(2 for tok in tokens if tok in hay) + (1 if s.get("preview_video") else 0)
            scored.append((score, s))
        scored.sort(key=lambda x: x[0], reverse=True)
        for _, s in scored[: 3 - len(picks)]:
            picks.append({
                "id": s["id"],
                "reason": f"擅长「{s.get('best_for', s['category'])}」，适合演绎该主题。",
            })

    return {"engine": engine, "recommendations": picks}
