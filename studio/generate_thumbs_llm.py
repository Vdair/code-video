"""Concurrent bespoke SVG thumbnail generator powered by deepseek-v4-pro."""

from __future__ import annotations

import concurrent.futures
import json
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from studio.catalog_scanner import scan_all_styles
from studio.style_context import _load_env_vars, load_style_recipe_context

OUT_DIR = ROOT_DIR / "studio" / "generated_thumbs"


def _generate_one(style: dict[str, Any], base_url: str, api_key: str, model: str) -> tuple[str, bool, str]:
    sid = style["id"]
    out_file = OUT_DIR / f"{sid}.svg"
    if out_file.exists() and out_file.stat().st_size > 400:
        return sid, True, "cached"

    ctx = load_style_recipe_context(style)
    sys_prompt = (
        "你是顶级视觉插画师与 SVG 矢量艺术家。请为指定艺术风格绘制一张【320x180】的精致代表性缩略图（纯 SVG 代码）。\n"
        "严格要求：\n"
        "1. 必须直接输出一个完整的 <svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 320 180\" width=\"320\" height=\"180\">...</svg>，不要输出任何解释或 markdown。\n"
        "2. 禁止画成千篇一律的两个圆圈加一条波浪线！必须画出该风格最标志性的构图、人物/建筑/器物剪影、笔触纹理（用 <defs><pattern>/<filter>/<linearGradient>）、标志性色板和光影氛围。\n"
        "3. 右下角或左下角可保留极克制的暗色渐变遮罩以便识别，但画面主体必须饱满、丰富、一眼认出是该画风（如敦煌飞天飘带矿物色、波斯细密画金箔亭台、吉卜力夏日云朵与绿野、包豪斯几何人物、MS Paint 鼠标涂鸦、皮影镂空人物与暖光等）。\n"
        "4. 不要放 <script> 或外部图片链接，保持代码精简优雅（约 30-70 个矢量元素即可，避免冗长重复点）。"
    )
    user_prompt = (
        f"风格名称：{ctx['style_name']}（{sid}）\n"
        f"擅长内容：{ctx['best_for']}\n"
        f"展示样式：{ctx['visual_style']}\n"
        f"参考配方：{ctx['recipe_excerpt'][:450]}\n"
        "请直接输出完整的 320x180 SVG 代码："
    )

    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.7,
        "max_tokens": 6000,
    }).encode("utf-8")

    try:
        req = urllib.request.Request(
            f"{base_url}/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
        )
        with urllib.request.urlopen(req, timeout=90) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        raw = body["choices"][0]["message"]["content"]
        m = re.search(r"<svg[\s\S]*?</svg>", raw, flags=re.I)
        if not m:
            return sid, False, "no <svg> found"
        svg = m.group(0)
        if "<script" in svg.lower():
            return sid, False, "rejected script tag"
        out_file.write_text(svg, encoding="utf-8")
        return sid, True, "generated"
    except Exception as exc:
        return sid, False, str(exc)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    env = _load_env_vars()
    base_url = env.get("STUDIO_LLM_BASE_URL", "").rstrip("/")
    api_key = env.get("STUDIO_LLM_API_KEY", "")
    model = env.get("STUDIO_LLM_MODEL", "deepseek-v4-pro")
    if not base_url or not api_key:
        raise SystemExit("Missing STUDIO_LLM_BASE_URL or STUDIO_LLM_API_KEY in .env")

    styles = scan_all_styles()
    # Target styles that don't have a real .jpg/.png preview
    targets = [
        s for s in styles
        if not (str(s.get("preview_img", "")).endswith((".png", ".jpg", ".jpeg")))
    ]
    print(f"Total styles: {len(styles)} | Missing real raster preview (to generate SVG): {len(targets)}")

    ok, fail = 0, 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        futs = [pool.submit(_generate_one, s, base_url, api_key, model) for s in targets]
        for fut in concurrent.futures.as_completed(futs):
            sid, success, msg = fut.result()
            if success:
                ok += 1
            else:
                fail += 1
                print(f"  FAIL {sid}: {msg}")
            if (ok + fail) % 10 == 0 or (ok + fail) == len(targets):
                print(f"Progress: {ok + fail}/{len(targets)} (ok={ok}, fail={fail})")


if __name__ == "__main__":
    main()
