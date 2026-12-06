"""Lightweight perceptual-hash memory and import-time junk-image quarantine.

Zero new dependencies (uses Pillow only). Never deletes image files; only marks
obvious non-material fragments (shadows, slivers, solid blocks, off-canvas) as
excluded so users can review or restore them in the quarantine tab.
"""

from __future__ import annotations

import re
from pathlib import Path

PERCEPTUAL_HASH_RE = re.compile(r"^[0-9a-fA-F]{16}$")
PERCEPTUAL_HASH_MAX_DISTANCE = 4
MANUAL_PROTECTED_SOURCES = frozenset({"manual", "manual-review", "manual-draft", "manual-delete", "manual-page-delete"})


def normalized_perceptual_hash(value: object) -> str:
    candidate = str(value or "").strip().lower()
    return candidate if PERCEPTUAL_HASH_RE.fullmatch(candidate) else ""


def compute_dhash(image_path: Path | None) -> str:
    """Compute a 64-bit difference hash (16 hex chars) on a white-composited image."""
    if image_path is None or not image_path.exists():
        return ""
    try:
        from PIL import Image

        with Image.open(image_path) as source:
            rgba = source.convert("RGBA")
            canvas = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            canvas.alpha_composite(rgba)
            gray = canvas.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
            pixels = list(gray.get_flattened_data() if hasattr(gray, "get_flattened_data") else gray.getdata())
    except Exception:
        return ""
    bits = 0
    for row in range(8):
        offset = row * 9
        for col in range(8):
            bits = (bits << 1) | (1 if pixels[offset + col] > pixels[offset + col + 1] else 0)
    return f"{bits:016x}"


def dhash_distance(left: object, right: object) -> int:
    a = normalized_perceptual_hash(left)
    b = normalized_perceptual_hash(right)
    if not a or not b:
        return 64
    return (int(a, 16) ^ int(b, 16)).bit_count()


def ensure_asset_perceptual_hash(asset: dict, assets_dir: Path) -> str:
    existing = normalized_perceptual_hash(asset.get("perceptual_hash"))
    if existing:
        return existing
    filename = str(asset.get("filename") or "").strip()
    if not filename:
        return ""
    digest = compute_dhash(assets_dir / Path(filename).name)
    if digest:
        asset["perceptual_hash"] = digest
    return digest


def detect_junk_asset(asset: dict, image_path: Path | None) -> tuple[bool, str]:
    """Identify non-material fragments (off-canvas, slivers, flat fills, dark shadows)."""
    if asset.get("off_canvas"):
        return True, "位于页面画布之外的图片，已自动隔离"
    if image_path is None or not image_path.exists():
        return False, ""
    try:
        from PIL import Image

        with Image.open(image_path) as source:
            width, height = source.size
            if width <= 0 or height <= 0:
                return True, "无效尺寸图片，已自动隔离"
            min_side = min(width, height)
            max_side = max(width, height)
            if min_side < 16:
                return True, "极小碎片或线条元素，已自动隔离"
            if min_side <= 40 and (max_side / max(1, min_side)) >= 18:
                return True, "PDF/PPT 细长切片元素，已自动隔离"

            # Downsample for fast pixel analysis on large exports.
            rgba = source.convert("RGBA")
            if max_side > 160:
                rgba.thumbnail((160, 160), Image.Resampling.BILINEAR)
            alpha_min, alpha_max = rgba.getchannel("A").getextrema()
            if alpha_max <= 8:
                return True, "全透明空白图片，已自动隔离"

            pixels = list(rgba.get_flattened_data() if hasattr(rgba, "get_flattened_data") else rgba.getdata())
            visible = [px for px in pixels if px[3] > 8]
            if not visible:
                return True, "全透明空白图片，已自动隔离"
            visible_ratio = len(visible) / max(1, len(pixels))
            if visible_ratio < 0.005:
                return True, "几乎空白的透明碎片，已自动隔离"

            # Semi-transparent dark shadow overlay (e.g., rug/furniture drop shadow).
            if alpha_min == 0 and alpha_max <= 235:
                avg_alpha = sum(px[3] for px in visible) / len(visible)
                dark_neutral = sum(
                    1 for r, g, b, _ in visible
                    if max(r, g, b) <= 35 and (max(r, g, b) - min(r, g, b)) <= 12
                )
                if dark_neutral / len(visible) >= 0.96 and avg_alpha <= 185:
                    return True, "半透明纯暗色阴影元素，已自动隔离"
    except Exception:
        return False, ""
    return False, ""


def quarantine_junk_assets(assets: list[dict], assets_dir: Path) -> int:
    """Quarantine obvious junk fragments at import time without deleting files."""
    count = 0
    for asset in assets:
        if asset.get("excluded"):
            continue
        source = str(asset.get("classification_source") or "").strip()
        if source in MANUAL_PROTECTED_SOURCES:
            continue
        filename = str(asset.get("filename") or "").strip()
        image_path = assets_dir / Path(filename).name if filename else None
        is_junk, reason = detect_junk_asset(asset, image_path)
        if not is_junk:
            continue
        asset.update({
            "category": "文字/版式元素",
            "subcategory": "自动隔离碎片",
            "object_type": "自动隔离碎片",
            "page_types": [],
            "category_confidence": 0.95,
            "classification_source": "content-rule",
            "classification_reason": reason,
            "excluded": True,
        })
        count += 1
    return count


def format_memory_prompt_hints(library: dict | None, page_label: str = "", limit: int = 6) -> str:
    """Summarize recent human-confirmed classifications as concise few-shot hints for VLM prompts."""
    if not isinstance(library, dict) or limit <= 0:
        return ""
    records = [
        item for item in reversed(library.get("asset_classification_memory", []))
        if isinstance(item, dict) and str(item.get("category") or "").strip() not in {"", "待确认"}
    ]
    if not records:
        return ""
    page_label = str(page_label or "").strip()
    prioritized = sorted(
        records,
        key=lambda item: 0 if (page_label and page_label in (item.get("page_types") or [])) else 1,
    )
    snippets: list[str] = []
    seen: set[tuple[str, str]] = set()
    for item in prioritized:
        cat = str(item.get("category") or "").strip()
        obj = str(item.get("object_type") or item.get("subcategory") or "").strip()
        key = (cat, obj)
        if key in seen:
            continue
        seen.add(key)
        pages = [str(p).strip() for p in (item.get("page_types") or []) if str(p).strip()][:2]
        label = f"{cat}/{obj}" if obj else cat
        if pages:
            label += f"（适用：{'、'.join(pages)}）"
        snippets.append(label)
        if len(snippets) >= limit:
            break
    if not snippets:
        return ""
    return "近期人工确认偏好参考（仅作口径校准，以目标图实际内容为准）：" + "；".join(snippets) + "。"

