"""Procedural SVG style thumbnail generator for OpenMontage Studio."""

from __future__ import annotations

import hashlib
import html
from typing import Any


def _seed_int(text: str) -> int:
    return int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16)


def render_style_svg(style: dict[str, Any]) -> str:
    """Return a crisp 320x180 SVG preview card reflecting the style's palette and visual motif."""
    sid = str(style.get("id", "default"))
    raw_pal = style.get("palette")
    if isinstance(raw_pal, dict):
        palette = list(raw_pal.get("swatches") or [
            raw_pal.get("background", "#141413"),
            raw_pal.get("text", "#262523"),
            (raw_pal.get("primary") or ["#D97757"])[0],
            (raw_pal.get("accent") or ["#6A9BCC"])[0],
        ])
    elif isinstance(raw_pal, list):
        palette = list(raw_pal)
    else:
        palette = ["#141413", "#262523", "#D97757", "#6A9BCC"]
    while len(palette) < 4:
        palette.append(palette[-1])
    bg, surface, accent, accent2 = [html.escape(str(c)) for c in palette[:4]]
    mode = str(style.get("backdrop_mode", "kinetic"))
    motif = str(style.get("motif", mode))
    seed = _seed_int(sid)
    title = html.escape(str(style.get("short_label") or style.get("name") or sid)[:16])
    badge = html.escape(str(style.get("source_badge") or style.get("category") or "Style")[:18])

    art_layer = _motif_svg(sid, motif, bg, surface, accent, accent2, seed)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 180" width="320" height="180">
  <defs>
    <linearGradient id="g_{seed}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg}"/>
      <stop offset="100%" stop-color="{surface}"/>
    </linearGradient>
    <linearGradient id="fade_{seed}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="40%" stop-color="#000000" stop-opacity="0"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0.72"/>
    </linearGradient>
  </defs>
  <rect width="320" height="180" fill="url(#g_{seed})"/>
  {art_layer}
  <rect width="320" height="180" fill="url(#fade_{seed})"/>
  <rect x="12" y="12" width="108" height="20" rx="6" fill="rgba(0,0,0,0.48)" stroke="rgba(255,255,255,0.16)" stroke-width="0.8"/>
  <text x="20" y="25.5" font-family="system-ui, -apple-system, sans-serif" font-size="10" font-weight="600" fill="#F5F3EE">{badge}</text>
  <circle cx="272" cy="22" r="5" fill="{accent}"/>
  <circle cx="286" cy="22" r="5" fill="{accent2}"/>
  <circle cx="300" cy="22" r="5" fill="{surface}" stroke="rgba(255,255,255,0.3)" stroke-width="0.8"/>
  <text x="14" y="164" font-family="system-ui, -apple-system, sans-serif" font-size="14" font-weight="700" fill="#FFFFFF" letter-spacing="0.2">{title}</text>
</svg>'''


def _motif_svg(sid: str, motif: str, bg: str, surface: str, accent: str, accent2: str, seed: int) -> str:
    m = motif.lower()
    if "pixel" in m or "8bit" in m or "gameboy" in m:
        rects = []
        for row in range(6):
            for col in range(10):
                v = (seed + row * 7 + col * 13) % 5
                c = accent if v == 0 else (accent2 if v == 1 else (surface if v == 2 else "transparent"))
                if c != "transparent":
                    rects.append(f'<rect x="{30 + col*26}" y="{28 + row*20}" width="22" height="16" fill="{c}" opacity="0.82"/>')
        return "\n  ".join(rects)

    if "ink" in m or "wash" in m or "shui" in m or "ma_yuan" in m:
        return f'''
  <path d="M0 145 Q75 82 145 125 T275 90 L320 118 L320 180 L0 180 Z" fill="{accent2}" opacity="0.24"/>
  <path d="M40 155 Q125 65 205 130 T320 105 L320 180 L0 180 Z" fill="{accent}" opacity="0.32"/>
  <circle cx="242" cy="54" r="18" fill="{accent}" opacity="0.78"/>'''

    if "vapor" in m or "neon" in m or "raytrace" in m:
        lines = [f'<line x1="160" y1="88" x2="{x}" y2="180" stroke="{accent2}" stroke-width="1" opacity="0.55"/>' for x in range(-40, 380, 40)]
        hlines = [f'<line x1="0" y1="{y}" x2="320" y2="{y}" stroke="{accent2}" stroke-width="1" opacity="0.45"/>' for y in (98, 112, 130, 152)]
        return f'''
  <circle cx="160" cy="74" r="36" fill="{accent}" opacity="0.88"/>
  <rect x="0" y="88" width="320" height="92" fill="{bg}" opacity="0.72"/>
  {"".join(lines + hlines)}'''

    if "pop" in m or "kirby" in m or "haring" in m:
        dots = [f'<circle cx="{24 + i*22}" cy="{38 + j*22}" r="3.2" fill="{accent2}" opacity="0.35"/>' for i in range(13) for j in range(5)]
        return f'''
  {"".join(dots)}
  <polygon points="165,34 190,68 232,58 205,92 238,122 192,118 175,152 152,118 110,126 135,92 108,58 148,68" fill="{accent}" stroke="#111" stroke-width="2.5"/>'''

    if "bauhaus" in m or "construct" in m or "swiss" in m or "cubism" in m or "minimal" in m:
        return f'''
  <rect x="44" y="34" width="84" height="84" fill="{accent}" opacity="0.88"/>
  <circle cx="212" cy="86" r="46" fill="{accent2}" opacity="0.86"/>
  <polygon points="118,142 184,42 248,142" fill="{surface}" opacity="0.72" stroke="{accent}" stroke-width="2"/>'''

    if "whiteboard" in m or "hand" in m or "xkcd" in m or "crayon" in m or "doodle" in m:
        return f'''
  <path d="M48 118 Q108 52 168 106 T276 74" fill="none" stroke="{accent}" stroke-width="4" stroke-linecap="round" stroke-dasharray="10 6"/>
  <circle cx="96" cy="72" r="22" fill="none" stroke="{accent2}" stroke-width="3.2"/>
  <rect x="192" y="56" width="68" height="48" rx="6" fill="none" stroke="{accent}" stroke-width="3" transform="rotate(-4 226 80)"/>'''

    if "papercraft" in m or "vox" in m or "matisse" in m or "shadow" in m:
        return f'''
  <path d="M22 154 L92 58 L164 132 L228 46 L298 154 Z" fill="{accent2}" opacity="0.78"/>
  <path d="M62 162 L134 74 L206 144 L268 78 L308 162 Z" fill="{accent}" opacity="0.88"/>
  <rect x="206" y="42" width="44" height="16" rx="2" fill="{surface}" opacity="0.65" transform="rotate(-12 228 50)"/>'''

    if "stopmotion" in m or "clay" in m or "felt" in m or "wood" in m or "crochet" in m:
        return f'''
  <ellipse cx="160" cy="134" rx="88" ry="18" fill="rgba(0,0,0,0.28)"/>
  <circle cx="160" cy="88" r="44" fill="{accent}"/>
  <circle cx="144" cy="80" r="6" fill="#FFFFFF"/><circle cx="145" cy="80" r="2.8" fill="#181818"/>
  <circle cx="176" cy="80" r="6" fill="#FFFFFF"/><circle cx="177" cy="80" r="2.8" fill="#181818"/>
  <path d="M145 100 Q160 112 175 100" fill="none" stroke="#181818" stroke-width="3.5" stroke-linecap="round"/>'''

    # Default painterly / vangogh / impressionism / impasto swirl
    ox = (seed % 30) - 15
    return f'''
  <circle cx="{112 + ox}" cy="78" r="44" fill="none" stroke="{accent}" stroke-width="6" stroke-dasharray="18 8" opacity="0.82"/>
  <circle cx="{112 + ox}" cy="78" r="24" fill="none" stroke="{accent2}" stroke-width="5" stroke-dasharray="12 6" opacity="0.85"/>
  <path d="M168 122 C196 48, 248 44, 286 96" fill="none" stroke="{accent}" stroke-width="7" stroke-linecap="round" opacity="0.78"/>
  <path d="M180 138 C215 72, 260 68, 294 114" fill="none" stroke="{accent2}" stroke-width="5" stroke-linecap="round" opacity="0.75"/>'''
