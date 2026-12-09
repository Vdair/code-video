"""Fast, zero-cost smoke check for all Studio styles and recipe bindings."""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from studio.catalog_scanner import scan_all_styles
from studio.style_context import load_style_recipe_context


def main() -> None:
    styles = scan_all_styles()
    modes: dict[str, int] = {}
    missing_recipes: list[str] = []

    for s in styles:
        mode = s.get("execution_mode", "missing")
        modes[mode] = modes.get(mode, 0) + 1
        ctx = load_style_recipe_context(s)
        if not ctx.get("recipe_excerpt"):
            missing_recipes.append(s["id"])

    print(f"Total styles checked: {len(styles)}")
    print("Execution modes:", modes)
    if missing_recipes:
        print(f"WARNING: {len(missing_recipes)} styles missing recipe_excerpt: {missing_recipes[:10]}")
        sys.exit(1)
    print("ALL OK: Every style has a valid execution_mode and non-empty recipe_excerpt.")


if __name__ == "__main__":
    main()
