from __future__ import annotations

import base64
import copy
import io
import json
import hashlib
import mimetypes
from math import isfinite, log
import os
import re
import shutil
import subprocess
import threading
import time
import traceback
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from page_structure_recognition import (
    build_page_name_catalog,
    build_pending_groups,
    page_layout_signature,
    recognize_page_structure,
    validated_manual_structure_evidence,
)
from asset_intelligence import (
    PERCEPTUAL_HASH_MAX_DISTANCE,
    compute_dhash,
    dhash_distance,
    ensure_asset_perceptual_hash,
    format_memory_prompt_hints,
    normalized_perceptual_hash,
    quarantine_junk_assets,
)


BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
DATA_DIR = BASE_DIR / "workspace_data"
ORIGINALS_DIR = DATA_DIR / "originals"
ASSETS_DIR = DATA_DIR / "assets"
PREVIEWS_DIR = DATA_DIR / "previews"
EXPORTS_DIR = DATA_DIR / "exports"
COMPOSITION_THUMBS_DIR = DATA_DIR / "composition_thumbs"
LIBRARY_FILE = DATA_DIR / "library.json"
EMBEDDED_ASSET_VERSION = 3
CODEX_TEMP_DIR = Path(os.environ.get("CODEX_TEMP_DIR", r"I:\Codex镜像\codex临时文件"))
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen3-vl:8b")
COMFY_VISION_URL = os.environ.get("COMFY_VISION_URL", "http://127.0.0.1:11435").rstrip("/")
LOCAL_VISION_ENABLED = os.environ.get("LOCAL_VISION_ENABLED", "1").lower() in {"1", "true", "yes"}
COMFY_PYTHON = Path(os.environ.get("COMFY_PYTHON", r"K:\COMFYUI_dapaopao\python_dapao312\python.exe"))
LOCAL_MODEL_PATH = Path(os.environ.get(
    "SOFT_FURNISH_VISION_MODEL",
    r"K:\COMFYUI_dapaopao\ComfyUI\models\prompt_generator\Qwen3-VL-4B-Instruct",
))
VISION_WORKER_SCRIPT = BASE_DIR / "vision_worker.py"
LOCAL_WORKER_LOCK = threading.Lock()
LOCAL_WORKER_PROCESS: subprocess.Popen | None = None
CLOUD_ENDPOINTS = {
    "dashscope": "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
    "openai": "https://api.openai.com/v1/chat/completions",
}
CLOUD_MODELS = {
    "dashscope": os.environ.get("DASHSCOPE_VISION_MODEL", "qwen-vl-plus"),
    "openai": os.environ.get("OPENAI_VISION_MODEL", "gpt-4.1-mini"),
}
VISION_JOBS: dict[str, dict] = {}
VISION_JOB_OPTIONS: dict[str, dict] = {}
VISION_LOCK = threading.Lock()
LIBRARY_WRITE_LOCK = threading.RLock()
LIBRARY_CACHE_LOCK = threading.RLock()
LIBRARY_CACHE: dict | None = None
LIBRARY_CACHE_MTIME_NS = 0
LIBRARY_RESPONSE_CACHE: bytes | None = None
LIBRARY_RESPONSE_CACHE_MTIME_NS = 0
TAXONOMY_CACHE: dict | None = None
TAXONOMY_CACHE_MTIME_NS = 0
COMPOSITION_ASPECT_CACHE_LOCK = threading.RLock()
COMPOSITION_ASPECT_CACHE: dict[tuple[str, int, int], float] = {}

VISION_CATEGORIES = (
    "方案背景/氛围",
    "家具",
    "灯具",
    "饰品",
    "艺术品",
    "花艺绿植",
    "材质/面料",
    "故事线意向图",
    "人物/品牌故事",
    "平面分析图",
    "主题意向图",
    "意向图",
    "空间效果图",
    "公司Logo",
    "文字/版式元素",
    "待确认",
)
VISION_CATEGORY_ALIASES = {
    "地毯": "饰品",
    "地毯类": "饰品",
    "窗帘": "材质/面料",
    "窗帘布": "材质/面料",
}
STYLE_REFERENCE_CATEGORY = "空间效果图"
STYLE_REFERENCE_SCOPE = "style"
ASSET_PAGE_TYPES = (
    ("story", "故事线"),
    ("living-room", "客厅软装拼贴"),
    ("dining-room", "餐厅软装拼贴"),
    ("bedroom", "卧室软装拼贴"),
    ("furniture-list", "家具清单"),
    ("accessory-list", "饰品清单"),
    ("material-board", "材质/面料"),
    ("rendering", "空间效果图"),
    ("plan", "平面分析"),
    ("cover", "封面/分隔页"),
    ("other", "其他/待确认"),
)
ASSET_PAGE_TYPE_KEYS = {key for key, _ in ASSET_PAGE_TYPES}
PAGE_TYPE_SCHEMA_VERSION = 4
OBJECT_TYPE_TAXONOMY = {
    "家具": ("单人沙发", "双人沙发", "三人沙发", "转角沙发", "沙发", "休闲椅", "餐椅", "书椅", "单椅", "茶几", "边几", "餐桌", "书桌", "床", "床头柜", "电视柜", "柜类", "凳子", "屏风", "其他家具"),
    "灯具": ("吊灯", "落地灯", "台灯", "壁灯", "吸顶灯", "射灯", "线性灯", "其他灯具"),
    "饰品": ("摆件", "器皿", "托盘", "烛台", "镜子", "靠垫", "地毯", "其他饰品"),
    "艺术品": ("挂画", "雕塑", "摄影作品", "艺术装置", "其他艺术品"),
    "花艺绿植": ("花艺", "盆栽", "大型绿植", "枝叶", "其他绿植"),
    "材质/面料": ("石材", "木材", "金属", "玻璃", "皮革", "面料", "窗帘", "地毯材质", "其他材质"),
    "意向图": ("空间意向", "色彩意向", "生活方式", "其他意向"),
    "故事线意向图": ("故事线画面", "人物场景", "生活方式", "其他故事意向"),
    "主题意向图": ("主题画面", "概念图", "色彩意向", "其他主题意向"),
    "方案背景/氛围": ("氛围图", "场景底图", "生活方式", "其他氛围"),
    "人物/品牌故事": ("人物", "品牌历史", "设计师", "艺术家", "其他品牌故事"),
    "平面分析图": ("平面图", "动线图", "功能分析", "其他平面分析"),
    "文字/版式元素": ("标题文字", "装饰文字", "版式装饰", "其他版式元素"),
    "空间效果图": ("客厅效果图", "餐厅效果图", "卧室效果图", "其他空间效果图"),
}


def page_type_family(label: str) -> str:
    value = str(label or "").strip()
    if value == "效果图页" or value.startswith("效果图"):
        return "render"
    if value.startswith("故事线"):
        return "story"
    if value.startswith("软装方案拼贴"):
        return "collage"
    if value.startswith("饰品分析"):
        return "accessory"
    if value.startswith("家具品牌分析"):
        return "furniture-detail"
    if value.startswith("平面") or value.startswith("户型"):
        return "plan"
    if value.startswith("封面") or value == "封底":
        return "cover"
    return "other"


def page_classification_role(slide_or_classification: dict | None) -> str:
    """Return the stable retention role used by downstream material filtering.

    A full page name (prefix plus detail) is a named project page.  A fixed
    effect-page name is retained as a style reference, while a fixed cover or
    back-cover name is structural.  Any other confirmed name without a detail
    suffix is project information and should not be treated as reusable
    material.  Pending/placeholder classifications remain unclassified.
    """
    value = slide_or_classification if isinstance(slide_or_classification, dict) else {}
    classification = value.get("classification") if isinstance(value.get("classification"), dict) else value
    label = str(classification.get("label") or "").strip()
    if label in {"", "\u5f85\u786e\u8ba4", "\u5176\u4ed6", "\u5176\u4ed6/\u5f85\u786e\u8ba4"}:
        return "pending"
    key = str(classification.get("key") or "").strip().lower()
    prefix_id = str(classification.get("prefix_id") or "").strip().lower()
    if key in {"render", "rendering"} or prefix_id == "render-page" or page_type_family(label) == "render":
        return "effect"
    if key in {"cover", "back-cover"} or prefix_id in {"cover", "back-cover"} or page_type_family(label) == "cover":
        return "cover"
    if str(classification.get("suffix") or "").strip() or "-" in label:
        return "classified"
    return "project-info"


TEXT_ASSET_CATEGORY = "文字/版式元素"
TEXT_ASSET_OBJECT_TYPES = {"标题文字", "装饰文字", "版式装饰", "其他版式元素"}
TEXT_ASSET_MARKERS = ("text", "font", "shadow", "glow", "文字", "字体", "阴影", "字影")


def _is_transparent_black_text_render(asset: dict, image_path: Path | None = None) -> bool:
    """Detect low-opacity black shape exports used for text/shadow overlays."""
    if not asset.get("filled_shape_asset") or image_path is None or not image_path.exists():
        return False
    try:
        slide_area = float(asset.get("slide_area", 1) or 1)
    except (TypeError, ValueError):
        return False
    if slide_area > 0.06:
        return False
    try:
        from PIL import Image, ImageStat

        with Image.open(image_path) as source:
            rgba = source.convert("RGBA")
            red, green, blue, alpha = rgba.getextrema()
            if max(red[1], green[1], blue[1]) > 8 or not 0 < alpha[1] <= 180:
                return False
            alpha_channel = rgba.getchannel("A")
            opacity_ratio = ImageStat.Stat(alpha_channel).mean[0] / alpha[1]
            width, height = rgba.size
            small_width = max(1, min(128, width))
            small_height = max(1, min(128, height))
            mask = alpha_channel.resize((small_width, small_height), Image.Resampling.BILINEAR).point(
                lambda value: 255 if value > 12 else 0
            )
            pixels = mask.tobytes()
            visited = bytearray(len(pixels))
            components = 0
            for index, value in enumerate(pixels):
                if not value or visited[index]:
                    continue
                components += 1
                stack = [index]
                visited[index] = 1
                while stack:
                    current = stack.pop()
                    y, x = divmod(current, small_width)
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            if not dx and not dy:
                                continue
                            ny, nx = y + dy, x + dx
                            if 0 <= ny < small_height and 0 <= nx < small_width:
                                neighbor = ny * small_width + nx
                                if pixels[neighbor] and not visited[neighbor]:
                                    visited[neighbor] = 1
                                    stack.append(neighbor)
    except (OSError, ValueError, ZeroDivisionError):
        return False
    if opacity_ratio > 0.2:
        return False
    if components >= 2:
        return True
    return width <= 220 and height <= 220 and opacity_ratio <= 0.1


def is_non_material_text_asset(
    asset: dict | None,
    result: dict | None = None,
    image_path: Path | None = None,
) -> bool:
    """Identify text/shadow renders that should never become reusable materials."""
    value = asset if isinstance(asset, dict) else {}
    candidate = result if isinstance(result, dict) else value.get("recognition_draft")
    candidate = candidate if isinstance(candidate, dict) else value
    category = canonical_category(str(candidate.get("category") or value.get("category") or "").strip())
    object_type = str(candidate.get("object_type") or value.get("object_type") or "").strip()
    if category == TEXT_ASSET_CATEGORY or object_type in TEXT_ASSET_OBJECT_TYPES:
        return True
    if str(value.get("content_kind") or "").strip().lower() in {"text", "text-overlay", "text-shadow", "decorative-text"}:
        return True
    shape_name = str(value.get("source_shape_name") or "").strip().lower()
    if value.get("filled_shape_asset") and any(marker in shape_name for marker in TEXT_ASSET_MARKERS):
        return True
    if _is_transparent_black_text_render(value, image_path=image_path):
        return True
    return False


def apply_non_material_asset_policy(asset: dict, result: dict | None = None) -> bool:
    """Exclude text/shadow assets while retaining the original file and record."""
    # A user decision is authoritative; automated content rules cannot rewrite it.
    source = str(asset.get("classification_source") or "").strip()
    if source in {"manual", "manual-review", "manual-delete", "manual-page-delete"}:
        return False
    target_reason = "字体或文字阴影没有方案制作价值，保留原图但不进入可用素材"
    try:
        category_confidence = float(asset.get("category_confidence", 0) or 0)
    except (TypeError, ValueError):
        category_confidence = 0.0
    if (
        source == "content-rule"
        and asset.get("category") == TEXT_ASSET_CATEGORY
        and asset.get("subcategory") == "装饰文字"
        and asset.get("object_type") == "装饰文字"
        and category_confidence >= 0.95
        and asset.get("classification_reason") == target_reason
        and asset.get("excluded") is True
        and asset.get("classified_at")
        and "recognition_draft" not in asset
        and "review_state" not in asset
    ):
        return False
    image_path = None
    filename = str(asset.get("filename") or "").strip()
    if filename:
        image_path = ASSETS_DIR / Path(filename).name
    if not is_non_material_text_asset(asset, result, image_path=image_path):
        return False
    asset.update({
        "category": TEXT_ASSET_CATEGORY,
        "subcategory": "装饰文字",
        "object_type": "装饰文字",
        "page_types": [],
        "category_confidence": max(0.95, float((result or {}).get("confidence", 0) or 0)),
        "classification_source": "content-rule",
        "classification_reason": target_reason,
        "classified_at": now_iso(),
        "excluded": True,
    })
    asset.pop("recognition_draft", None)
    asset.pop("review_state", None)
    return True


def build_page_type_catalog(library: dict | None = None) -> list[tuple[str, str]]:
    library = library if isinstance(library, dict) else {}
    labels: list[str] = []
    for project in library.get("projects", []):
        for slide in project.get("slides", []):
            if slide.get("deleted"):
                continue
            label = str((slide.get("classification") or {}).get("label") or "").strip()
            if not label or label in {"待确认", "其他/待确认"}:
                continue
            if label not in labels:
                labels.append(label)
    if not labels:
        labels = [label for _, label in ASSET_PAGE_TYPES]
    return [(label, label) for label in labels]


def runtime_page_type_catalog() -> list[tuple[str, str]]:
    try:
        return build_page_type_catalog(read_library())
    except NameError:
        return [(key, label) for key, label in ASSET_PAGE_TYPES]


def page_type_keys(library: dict | None = None) -> set[str]:
    return {key for key, _ in build_page_type_catalog(library)}


def source_page_type_labels(asset: dict, library: dict | None = None, project: dict | None = None) -> list[str]:
    library = library if isinstance(library, dict) else {}
    if project is None:
        project = next((item for item in library.get("projects", []) if item.get("id") == asset.get("project_id")), None)
    if project is None:
        return []
    pages = {
        int(slide.get("number", 0) or 0): slide
        for slide in project.get("slides", [])
        if slide.get("number") is not None and not slide.get("deleted")
    }
    labels = []
    for page_number in sorted(asset_source_pages(asset)):
        label = str((pages.get(page_number, {}).get("classification") or {}).get("label") or "").strip()
        if label and label not in {"待确认", "其他/待确认"} and label not in labels:
            labels.append(label)
    return labels


def default_taxonomy() -> dict:
    return {
        "categories": list(VISION_CATEGORIES),
        "object_types": {category: list(values) for category, values in OBJECT_TYPE_TAXONOMY.items()},
        "category_aliases": {category: category for category in VISION_CATEGORIES},
        "system_categories": list(VISION_CATEGORIES),
        "removed_categories": [],
    }


def normalize_taxonomy(value: object) -> dict:
    defaults = default_taxonomy()
    if not isinstance(value, dict):
        return defaults
    categories = [str(item).strip()[:80] for item in (value.get("categories") or []) if str(item).strip()]
    categories = list(dict.fromkeys(categories))
    raw_removed = value.get("removed_categories") if isinstance(value.get("removed_categories"), list) else []
    removed_categories = {str(item).strip()[:80] for item in raw_removed if str(item).strip()}
    raw_aliases = value.get("category_aliases") if isinstance(value.get("category_aliases"), dict) else {}
    represented_system_categories = {str(item).strip() for item in raw_aliases.values() if str(item).strip()}
    for category in VISION_CATEGORIES:
        if category not in categories and category not in represented_system_categories and category not in removed_categories:
            categories.append(category)
    raw_object_types = value.get("object_types") if isinstance(value.get("object_types"), dict) else {}
    for canonical in VISION_CATEGORIES:
        labels = [label for label in categories if str(raw_aliases.get(label) or label) == canonical]
        if len(labels) <= 1:
            continue
        preferred = next((label for label in labels if label != canonical), labels[-1])
        categories = [label for label in categories if label == preferred or label not in labels]
        if preferred not in raw_object_types and canonical in raw_object_types:
            raw_object_types[preferred] = raw_object_types.get(canonical, [])
        raw_aliases[preferred] = canonical
        if preferred != canonical:
            raw_aliases.pop(canonical, None)
    aliases = {category: str(raw_aliases.get(category) or category).strip()[:80] for category in categories}
    object_types = {}
    for category in categories:
        values = raw_object_types.get(category, defaults["object_types"].get(category, []))
        object_types[category] = list(dict.fromkeys(str(item).strip()[:80] for item in values if str(item).strip()))
    system_categories = [category for category in categories if aliases.get(category) in VISION_CATEGORIES]
    return {
        "categories": categories,
        "object_types": object_types,
        "category_aliases": aliases,
        "system_categories": system_categories,
        "removed_categories": sorted(item for item in removed_categories if item not in categories),
    }


def canonical_category(category: str) -> str:
    taxonomy = runtime_taxonomy()
    return str(taxonomy.get("category_aliases", {}).get(category) or category)


def category_label_for(canonical: str) -> str:
    taxonomy = runtime_taxonomy()
    for label, value in taxonomy.get("category_aliases", {}).items():
        if value == canonical:
            return label
    return canonical


def runtime_taxonomy() -> dict:
    global TAXONOMY_CACHE, TAXONOMY_CACHE_MTIME_NS
    try:
        if LIBRARY_FILE.exists():
            mtime_ns = LIBRARY_FILE.stat().st_mtime_ns
            with LIBRARY_CACHE_LOCK:
                if TAXONOMY_CACHE is not None and mtime_ns == TAXONOMY_CACHE_MTIME_NS:
                    return TAXONOMY_CACHE
            raw = json.loads(LIBRARY_FILE.read_text(encoding="utf-8"))
            taxonomy = normalize_taxonomy(raw.get("taxonomy") if isinstance(raw, dict) else None)
            with LIBRARY_CACHE_LOCK:
                TAXONOMY_CACHE = taxonomy
                TAXONOMY_CACHE_MTIME_NS = mtime_ns
            return taxonomy
    except (OSError, json.JSONDecodeError):
        pass
    return default_taxonomy()


def update_taxonomy(library: dict, updates: dict) -> dict:
    taxonomy = normalize_taxonomy(library.get("taxonomy"))
    categories = taxonomy["categories"]
    object_types = taxonomy["object_types"]
    aliases = taxonomy["category_aliases"]
    removed_categories = set(taxonomy.get("removed_categories") or [])
    action = str(updates.get("action") or "").strip()
    category = str(updates.get("category") or "").strip()[:80]
    new_category = str(updates.get("new_category") or "").strip()[:80]
    object_type = str(updates.get("object_type") or "").strip()[:80]
    new_object_type = str(updates.get("new_object_type") or "").strip()[:80]
    if action == "add_category":
        category = str(updates.get("value") or category).strip()[:80]
        if not category:
            raise ValueError("分类名称不能为空")
        if category in categories:
            raise ValueError("这个分类已经存在")
        categories.append(category)
        object_types[category] = []
        removed_categories.discard(category)
    elif action == "move_category":
        if category not in categories:
            raise ValueError("没有找到这个分类")
        direction = str(updates.get("direction") or "").strip().lower()
        if direction not in {"up", "down"}:
            raise ValueError("分类移动方向无效")
        index = categories.index(category)
        target_index = index - 1 if direction == "up" else index + 1
        if 0 <= target_index < len(categories):
            categories[index], categories[target_index] = categories[target_index], categories[index]
    elif action == "reorder_category":
        if category not in categories:
            raise ValueError("没有找到这个分类")
        try:
            target_index = int(updates.get("target_index"))
        except (TypeError, ValueError) as error:
            raise ValueError("分类目标位置无效") from error
        if not 0 <= target_index < len(categories):
            raise ValueError("分类目标位置无效")
        categories.remove(category)
        categories.insert(target_index, category)
    elif action in {"rename_category", "delete_category"}:
        if category not in categories:
            raise ValueError("没有找到这个分类")
        if action == "rename_category":
            if not new_category:
                raise ValueError("新分类名称不能为空")
            if new_category in categories:
                raise ValueError("新分类名称已经存在")
            categories[categories.index(category)] = new_category
            object_types[new_category] = object_types.pop(category, [])
            aliases[new_category] = aliases.pop(category, category)
            for asset in library.get("assets", []):
                if asset.get("category") == category:
                    asset["category"] = new_category
                    ensure_asset_taxonomy(asset, reset_page_types=True, library=library)
                    sync_asset_library_scope(asset)
            for record in library.get("asset_classification_memory", []):
                if record.get("category") == category:
                    record["category"] = new_category
        else:
            if aliases.get(category) == "待确认":
                raise ValueError("待确认是系统保留分类，不能删除")
            for asset in library.get("assets", []):
                if asset.get("category") != category:
                    draft = asset.get("recognition_draft")
                    if not isinstance(draft, dict) or draft.get("category") != category:
                        continue
                asset["category"] = "待确认"
                asset["subcategory"] = "其他"
                asset["object_type"] = ""
                draft = asset.get("recognition_draft")
                if isinstance(draft, dict) and draft.get("category") == category:
                    draft["category"] = "待确认"
                    draft["subcategory"] = "其他"
                    draft["object_type"] = ""
                    draft["page_types"] = []
                ensure_asset_taxonomy(asset, reset_page_types=True, library=library)
                sync_asset_library_scope(asset)
            for record in library.get("asset_classification_memory", []):
                if record.get("category") == category:
                    record["category"] = "待确认"
                    record["subcategory"] = "其他"
                    record["object_type"] = ""
            categories.remove(category)
            object_types.pop(category, None)
            aliases.pop(category, None)
            if category in VISION_CATEGORIES:
                removed_categories.add(category)
    elif action == "add_object_type":
        if category not in categories:
            raise ValueError("没有找到所属分类")
        object_type = str(updates.get("value") or object_type).strip()[:80]
        if not object_type:
            raise ValueError("子分类名称不能为空")
        if object_type in object_types.setdefault(category, []):
            raise ValueError("这个子分类已经存在")
        object_types[category].append(object_type)
    elif action == "move_object_type":
        if category not in categories or object_type not in object_types.get(category, []):
            raise ValueError("没有找到这个子分类")
        direction = str(updates.get("direction") or "").strip().lower()
        if direction not in {"up", "down"}:
            raise ValueError("子分类移动方向无效")
        types = object_types[category]
        index = types.index(object_type)
        target_index = index - 1 if direction == "up" else index + 1
        if 0 <= target_index < len(types):
            types[index], types[target_index] = types[target_index], types[index]
    elif action == "reorder_object_type":
        if category not in categories or object_type not in object_types.get(category, []):
            raise ValueError("没有找到这个子分类")
        try:
            target_index = int(updates.get("target_index"))
        except (TypeError, ValueError) as error:
            raise ValueError("子分类目标位置无效") from error
        types = object_types[category]
        if not 0 <= target_index < len(types):
            raise ValueError("子分类目标位置无效")
        types.remove(object_type)
        types.insert(target_index, object_type)
    elif action in {"rename_object_type", "delete_object_type"}:
        if category not in categories or object_type not in object_types.get(category, []):
            raise ValueError("没有找到这个子分类")
        if action == "rename_object_type":
            if not new_object_type:
                raise ValueError("新子分类名称不能为空")
            if new_object_type in object_types[category]:
                raise ValueError("新子分类名称已经存在")
            index = object_types[category].index(object_type)
            object_types[category][index] = new_object_type
            for asset in library.get("assets", []):
                if asset.get("category") == category and asset.get("object_type") == object_type:
                    asset["object_type"] = new_object_type
                    asset["subcategory"] = new_object_type
            for record in library.get("asset_classification_memory", []):
                if record.get("category") == category and record.get("object_type") == object_type:
                    record["object_type"] = new_object_type
                    record["subcategory"] = new_object_type
        else:
            used_count = sum(1 for asset in library.get("assets", []) if asset.get("category") == category and asset.get("object_type") == object_type)
            if used_count:
                raise ValueError(f"这个子分类仍被 {used_count} 张图片使用，请先重新分类")
            object_types[category].remove(object_type)
    else:
        raise ValueError("不支持的分类管理操作")
    library["taxonomy"] = normalize_taxonomy({"categories": categories, "object_types": object_types, "category_aliases": aliases, "removed_categories": sorted(removed_categories)})
    return library["taxonomy"]

for directory in (DATA_DIR, ORIGINALS_DIR, ASSETS_DIR, PREVIEWS_DIR, EXPORTS_DIR, COMPOSITION_THUMBS_DIR):
    directory.mkdir(parents=True, exist_ok=True)
try:
    CODEX_TEMP_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    CODEX_TEMP_DIR = DATA_DIR / "temp"
    CODEX_TEMP_DIR.mkdir(parents=True, exist_ok=True)


CATEGORY_RULES = [
    ("render", "空间效果图", ("效果图", "rendering", "render"), 0.94),
    ("divider", "分割页", ("目录", "章节", "分割", "divider", "chapter", "contents", "section"), 0.95),
    ("theme", "主题页", ("主题", "概念", "主题页", "风格", "theme", "concept"), 0.88),
    ("plan", "平面分析页", ("平面", "布局", "平面分析", "动线", "户型", "plan", "layout"), 0.92),
    ("background", "方案背景/氛围页", ("背景", "氛围", "调性", "定位", "客群", "客户画像", "background", "positioning"), 0.82),
    ("story", "故事线意向页", ("故事线", "故事", "意向", "灵感", "story", "mood", "inspiration"), 0.88),
    ("accessory", "饰品分析页", ("饰品", "摆件", "配饰", "accessory", "decor"), 0.86),
    ("furniture", "家具拼贴页", ("家具", "沙发", "茶几", "餐桌", "床", "椅", "furniture"), 0.84),
]

DEFAULT_PAGE_NAME_PREFIXES = (
    ("cover", "封面", True),
    ("back-cover", "封底", True),
    ("story", "故事线", False),
    ("soft-furnishing-board", "软装方案拼贴", False),
    ("accessory-analysis", "饰品分析", False),
    ("furniture-brand-detail", "家具品牌分析与细节", False),
    ("render-page", "效果图页", True),
)
PAGE_NAME_RESERVED_VALUES = {"", "待确认", "其他", "未知", "其他/待确认"}


def is_style_reference_asset(asset: dict) -> bool:
    return asset.get("library_scope") == STYLE_REFERENCE_SCOPE or canonical_category(str(asset.get("category") or "")) == STYLE_REFERENCE_CATEGORY


def sync_asset_library_scope(asset: dict) -> bool:
    previous = asset.get("library_scope")
    if canonical_category(str(asset.get("category") or "")) == STYLE_REFERENCE_CATEGORY and not asset.get("excluded"):
        asset["library_scope"] = STYLE_REFERENCE_SCOPE
    else:
        asset.pop("library_scope", None)
    return previous != asset.get("library_scope")


def normalize_object_type(category: str, raw_value: object) -> str:
    value = str(raw_value or "").strip()[:80]
    if not value:
        return ""
    aliases = {"边桌": "边几", "角几": "边几", "地灯": "落地灯", "休闲沙发": "单人沙发"}
    value = aliases.get(value, value)
    options = tuple(runtime_taxonomy().get("object_types", {}).get(category, OBJECT_TYPE_TAXONOMY.get(category, ())))
    if value in options:
        return value
    for option in sorted(options, key=len, reverse=True):
        if option in value:
            return option
    return ""


def object_type_conflict_category(category: str, raw_value: object) -> str:
    value = str(raw_value or "").strip()[:80]
    if not value:
        return ""
    taxonomy = runtime_taxonomy()
    for candidate_category, options in taxonomy.get("object_types", {}).items():
        if candidate_category == category:
            continue
        for option in options:
            if value == option or option in value:
                return str(candidate_category)
    return ""


def normalize_asset_category(value: object) -> str:
    category = canonical_category(str(value or "").strip())
    if category in runtime_taxonomy().get("categories", VISION_CATEGORIES):
        return category
    return "待确认"


def infer_asset_page_types(category: str, object_type: str = "", page_catalog: list[tuple[str, str]] | None = None, asset: dict | None = None, library: dict | None = None, project: dict | None = None) -> list[str]:
    category = canonical_category(category)
    catalog = page_catalog if page_catalog is not None else runtime_page_type_catalog()
    if asset is not None:
        source_labels = source_page_type_labels(asset, library, project)
        return [label for label, _ in catalog if label in source_labels]
    allowed_families: set[str]
    if category == STYLE_REFERENCE_CATEGORY:
        allowed_families = {"render"}
    elif category in {"家具", "灯具"}:
        allowed_families = {"collage", "furniture-detail"}
    elif category in {"饰品", "艺术品", "花艺绿植", "地毯"}:
        allowed_families = {"collage", "accessory"}
    elif category == "材质/面料":
        allowed_families = {"story", "collage", "furniture-detail"}
    elif category in {"故事线意向图", "意向图", "方案背景/氛围", "主题意向图", "人物/品牌故事"}:
        allowed_families = {"story"}
    elif category == "平面分析图":
        allowed_families = {"plan"}
    elif category in {"文字/版式元素", "公司Logo"}:
        allowed_families = {"cover"}
    elif category == "待确认":
        return [key for key, _ in catalog]
    else:
        allowed_families = {"collage", "accessory", "furniture-detail"}
    return [key for key, label in catalog if page_type_family(label) in allowed_families]


def normalize_asset_page_types(raw_value: object, category: str, object_type: str = "", page_catalog: list[tuple[str, str]] | None = None, asset: dict | None = None, library: dict | None = None, project: dict | None = None) -> list[str]:
    if isinstance(raw_value, str):
        values = re.split(r"[,，、\s]+", raw_value)
    elif isinstance(raw_value, list):
        values = raw_value
    else:
        values = []
    catalog = page_catalog if page_catalog is not None else runtime_page_type_catalog()
    valid = {key for key, _ in catalog}
    normalized = list(dict.fromkeys(str(value).strip() for value in values if str(value).strip() in valid))
    return normalized or infer_asset_page_types(category, object_type, catalog, asset, library, project)


def ensure_asset_taxonomy(
    asset: dict,
    reset_page_types: bool = False,
    page_catalog: list[tuple[str, str]] | None = None,
    library: dict | None = None,
    project: dict | None = None,
) -> bool:
    previous = (asset.get("object_type"), asset.get("page_types"))
    if is_manual_saved_asset(asset) or asset.get("classification_source") in {"manual-delete", "manual-page-delete"}:
        return False
    raw_category = str(asset.get("category") or "待确认").strip()
    category = normalize_asset_category(raw_category)
    unknown_category = category != raw_category
    if unknown_category:
        asset["category"] = category
        asset["subcategory"] = "其他"
        asset["object_type"] = ""
    object_type = "" if unknown_category or (category == "待确认" and asset.get("subcategory") == "其他") else normalize_object_type(category, asset.get("object_type") or asset.get("subcategory"))
    asset["object_type"] = object_type
    raw_page_types = None if reset_page_types else asset.get("page_types")
    asset["page_types"] = normalize_asset_page_types(
        raw_page_types,
        category,
        object_type,
        page_catalog,
        asset,
        library,
        project,
    )
    return previous != (asset.get("object_type"), asset.get("page_types"))


def asset_is_stored_for_composition(asset: dict, projects_by_id: dict[str, dict]) -> bool:
    project = projects_by_id.get(str(asset.get("project_id")))
    if project is None or not project.get("assets_saved", project.get("storage_mode") == "assets"):
        return False
    page_numbers = project.get("asset_page_numbers")
    if not isinstance(page_numbers, list):
        return True
    selected_pages = {int(number) for number in page_numbers if str(number).isdigit()}
    return bool(asset_source_pages(asset) & selected_pages)


def prune_composition_sources(library: dict) -> bool:
    pages = library.get("composition", [])
    if not pages or not any(isinstance(page, dict) and page.get("sources") for page in pages):
        return False
    assets_by_id = {str(asset.get("id")): asset for asset in library.get("assets", []) if asset.get("id")}
    projects_by_id = {str(project.get("id")): project for project in library.get("projects", []) if project.get("id")}
    page_catalog = build_page_type_catalog(library)
    changed = False
    for page in pages:
        if not isinstance(page, dict):
            continue
        page_type = str(page.get("type") or "other")
        sources = page.get("sources") if isinstance(page.get("sources"), list) else []
        valid_sources = []
        for source_id in sources:
            asset = assets_by_id.get(str(source_id))
            if asset is None or asset.get("excluded") or is_style_reference_asset(asset):
                continue
            if not asset_is_stored_for_composition(asset, projects_by_id):
                continue
            if page_type not in normalize_asset_page_types(asset.get("page_types"), str(asset.get("category") or "待确认"), str(asset.get("object_type") or ""), page_catalog=page_catalog, asset=asset, library=library, project=projects_by_id.get(str(asset.get("project_id")))):
                continue
            valid_sources.append(str(source_id))
        valid_sources = list(dict.fromkeys(valid_sources))[:100]
        if valid_sources != sources:
            page["sources"] = valid_sources
            changed = True
    return changed


def trim_transparent_border(image, alpha_threshold: int = 8):
    """Crop empty PNG canvas while retaining visible antialiased edges and shadows."""
    rgba = image.convert("RGBA")
    alpha = rgba.getchannel("A")
    threshold = max(0, min(254, int(alpha_threshold)))
    visible = alpha.point(lambda value: 255 if value > threshold else 0)
    bounds = visible.getbbox()
    if not bounds or bounds == (0, 0, rgba.width, rgba.height):
        return rgba
    return rgba.crop(bounds)


def image_direction_signal(image, alpha_threshold: int = 8) -> int:
    """Return -1 for a left-heavy silhouette, 1 for right-heavy, 0 when neutral."""
    subject = trim_transparent_border(image, alpha_threshold)
    alpha = subject.getchannel("A")
    width, height = subject.size
    if width < 4 or height < 4:
        return 0
    pixels = alpha.load()
    midpoint = width // 2
    masses = []
    for start, end in ((0, midpoint), (midpoint, width)):
        occupied = sum(
            1
            for x in range(start, end)
            for y in range(height)
            if pixels[x, y] > alpha_threshold
        )
        masses.append(occupied / max(1, (end - start) * height))
    delta = masses[1] - masses[0]
    if abs(delta) < 0.08:
        return 0
    return 1 if delta > 0 else -1


def should_mirror_image(replacement, template) -> bool:
    replacement_signal = image_direction_signal(replacement)
    template_signal = image_direction_signal(template)
    return bool(template_signal and replacement_signal and template_signal != replacement_signal)


def should_mirror_asset(replacement_path: Path, template_path: Path) -> bool:
    if not replacement_path.exists() or not template_path.exists():
        return False
    try:
        from PIL import Image

        with Image.open(replacement_path) as replacement, Image.open(template_path) as template:
            return should_mirror_image(replacement, template)
    except Exception:
        return False


def fit_composition_image(image, size: tuple[int, int], placement_mode: str = "contain"):
    from PIL import Image, ImageOps

    width = max(1, int(size[0]))
    height = max(1, int(size[1]))
    rgba = image.convert("RGBA")
    if placement_mode == "cover":
        return ImageOps.fit(rgba, (width, height), method=Image.Resampling.LANCZOS)
    rgba = trim_transparent_border(rgba)
    if placement_mode == "fit-width":
        target_width = max(1, round(width * 0.92))
        target_height = max(1, round(rgba.height * target_width / max(rgba.width, 1)))
        resized = rgba.resize((target_width, target_height), Image.Resampling.LANCZOS)
        if target_height > height:
            top = max(0, (target_height - height) // 2)
            resized = resized.crop((0, top, target_width, top + height))
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        canvas.alpha_composite(resized, ((width - resized.width) // 2, (height - resized.height) // 2))
        return canvas
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    scale = min(width / max(rgba.width, 1), height / max(rgba.height, 1))
    contained_size = (
        max(1, round(rgba.width * scale)),
        max(1, round(rgba.height * scale)),
    )
    contained = rgba.resize(contained_size, Image.Resampling.LANCZOS)
    canvas.alpha_composite(contained, ((width - contained.width) // 2, (height - contained.height) // 2))
    return canvas


def resize_preview_canvas_to_template_ratio(image, canvas_width: float, canvas_height: float):
    from PIL import Image

    try:
        width = max(1, int(float(canvas_width)))
        height = max(1, int(float(canvas_height)))
    except (TypeError, ValueError):
        return image
    target_height = max(1, round(image.width * height / width))
    if abs(target_height - image.height) <= 2:
        return image
    return image.resize((image.width, target_height), Image.Resampling.LANCZOS)


def derive_template_perspective_metadata(layout: dict) -> dict:
    """Capture stable page-level ground and layer cues without transforming pixels."""
    layout = layout if isinstance(layout, dict) else {}
    canvas = layout.get("canvas") if isinstance(layout.get("canvas"), dict) else {}
    try:
        canvas_width = float(canvas.get("width", 0) or 0)
        canvas_height = float(canvas.get("height", 0) or 0)
    except (TypeError, ValueError):
        canvas_width = canvas_height = 0.0
    canvas_aspect_ratio = round(canvas_width / canvas_height, 6) if canvas_width > 0 and canvas_height > 0 else 0.0

    def fraction(value: object) -> float:
        try:
            value = float(value or 0)
        except (TypeError, ValueError):
            value = 0.0
        return round(max(0.0, min(1.0, value)), 6)

    image_slots = []
    ground_slots = []
    for element in layout.get("elements", []) if isinstance(layout.get("elements"), list) else []:
        if not isinstance(element, dict) or element.get("kind") != "image":
            continue
        try:
            layer_index = int(element.get("layer_index", 0) or 0)
        except (TypeError, ValueError):
            layer_index = 0
        try:
            slot = int(element.get("slot", 0) or 0)
        except (TypeError, ValueError):
            slot = 0
        shape_path = [int(value) for value in element.get("shape_path", []) if str(value).isdigit()]
        left = fraction(element.get("left"))
        top = fraction(element.get("top"))
        width = fraction(element.get("width"))
        height = fraction(element.get("height"))
        role = str(element.get("required_object_type") or element.get("required_category") or "").strip()
        record = {
            "slot": slot,
            "shape_path": shape_path,
            "layer_index": layer_index,
            "role": role,
        }
        image_slots.append(record)
        category = str(element.get("required_category") or "").strip()
        if category == "地毯":
            ground_slots.append({
                "slot": slot,
                "shape_path": shape_path,
                "layer_index": layer_index,
                "anchor": {
                    "x": round(left + width / 2, 6),
                    "y": round(top + height, 6),
                },
            })

    image_slots.sort(key=lambda item: (item["layer_index"], item["slot"], item["shape_path"]))
    ground_slots.sort(key=lambda item: (item["anchor"]["y"], item["layer_index"], item["slot"]))
    ground_anchor = ground_slots[-1]["anchor"] if ground_slots else None
    return {
        "version": 1,
        "canvas_aspect_ratio": canvas_aspect_ratio,
        "ground_slots": ground_slots,
        "ground_anchor": ground_anchor,
        "depth_order": image_slots,
    }


def asset_visual_aspect_ratio(asset: dict, assets_dir: Path = ASSETS_DIR) -> float:
    for key in ("subject_aspect_ratio", "aspect_ratio"):
        try:
            ratio = float(asset.get(key, 0) or 0)
        except (TypeError, ValueError):
            ratio = 0
        if ratio > 0 and isfinite(ratio):
            return ratio

    source_path = Path(assets_dir) / Path(str(asset.get("filename") or "")).name
    try:
        stat = source_path.stat()
    except OSError:
        return 0.0
    cache_key = (str(source_path.resolve()), int(stat.st_mtime_ns), int(stat.st_size))
    with COMPOSITION_ASPECT_CACHE_LOCK:
        cached = COMPOSITION_ASPECT_CACHE.get(cache_key)
    if cached is not None:
        return cached
    try:
        from PIL import Image

        with Image.open(source_path) as source:
            subject = trim_transparent_border(source)
            ratio = subject.width / max(subject.height, 1)
    except Exception:
        ratio = 0.0
    with COMPOSITION_ASPECT_CACHE_LOCK:
        COMPOSITION_ASPECT_CACHE[cache_key] = ratio
    return ratio


def template_slot_match_score(slot: dict, asset: dict, source_order: int) -> tuple[float, int]:
    required_category = str(slot.get("required_category") or "待确认")
    required_subcategory = str(slot.get("required_subcategory") or "")
    required_object_type = str(slot.get("required_object_type") or "")
    asset_category = str(asset.get("category") or "待确认")
    asset_subcategory = str(asset.get("subcategory") or "")
    asset_object_type = str(asset.get("object_type") or "")
    score = 0
    if str(slot.get("source_asset_id") or "") == str(asset.get("id") or ""):
        score += 80
    if required_object_type and required_object_type == asset_object_type:
        score += 40
    if required_subcategory and required_subcategory == asset_subcategory:
        score += 25
    if required_category and required_category == asset_category:
        score += 20
    try:
        slot_ratio = float(slot.get("aspect_ratio", 0) or 0)
    except (TypeError, ValueError):
        slot_ratio = 0
    asset_ratio = asset_visual_aspect_ratio(asset)
    if slot_ratio > 0 and asset_ratio > 0:
        ratio_distance = abs(log(asset_ratio / slot_ratio))
        score += max(0.0, 30.0 * (1.0 - ratio_distance / log(4.0)))
    slot_is_background = required_category == "方案背景/氛围"
    asset_is_background = asset_category == "方案背景/氛围"
    if slot_is_background != asset_is_background:
        score -= 100
    return score, -source_order


def template_slot_accepts_asset(slot: dict, asset: dict) -> bool:
    required_category = canonical_category(str(slot.get("required_category") or "待确认"))
    asset_category = canonical_category(str(asset.get("category") or "待确认"))
    if not required_category or required_category == "待确认" or required_category != asset_category:
        return False

    required_object_type = str(slot.get("required_object_type") or "").strip()
    asset_object_type = str(asset.get("object_type") or "").strip()
    if required_object_type and required_object_type not in {"待确认", "其他", "无"}:
        return required_object_type == asset_object_type

    required_subcategory = str(slot.get("required_subcategory") or "").strip()
    asset_subcategory = str(asset.get("subcategory") or "").strip()
    if required_subcategory and required_subcategory not in {"待确认", "其他", "无"}:
        return required_subcategory == asset_subcategory
    return True


def build_template_slot_assignment(slot: dict, asset: dict) -> dict:
    assignment = dict(slot)
    assignment["template_source_asset_id"] = str(slot.get("source_asset_id") or "")
    assignment.update({
        "source_asset_id": str(asset.get("id") or ""),
        "source_filename": Path(str(asset.get("filename") or "")).name,
        "source_category": str(asset.get("category") or "待确认"),
        "source_subcategory": str(asset.get("subcategory") or ""),
        "source_object_type": str(asset.get("object_type") or ""),
    })
    return assignment


def slot_path_key(slot: dict | None) -> str:
    if not isinstance(slot, dict):
        return ""
    path = slot.get("shape_path") or []
    return ":".join(str(int(value)) for value in path if str(value).lstrip("-").isdigit())


def assign_assets_to_template_slots(
    slots: list[dict],
    assets: list[dict],
    slot_overrides: dict | None = None,
) -> list[dict]:
    indexed_assets = list(enumerate(assets))
    override_by_path = {
        str(key): str(value)
        for key, value in (slot_overrides or {}).items()
        if str(key).strip() and str(value).strip()
    }
    ordered_slots = sorted(
        (slot for slot in slots if slot.get("kind") == "image" and slot.get("shape_path")),
        key=lambda slot: (int(slot.get("layer_index", 0) or 0), int(slot.get("slot", 0) or 0)),
    )
    assignments_by_slot: dict[int, dict] = {}
    used_asset_indexes: set[int] = set()

    # Explicit user choices are authoritative and may repeat across deduplicated occurrences.
    for slot_index, slot in enumerate(ordered_slots):
        override_id = override_by_path.get(slot_path_key(slot))
        if not override_id:
            continue
        exact = next(
            ((asset_index, asset) for asset_index, asset in indexed_assets if str(asset.get("id") or "") == override_id),
            None,
        )
        if exact is None or not template_slot_accepts_asset(slot, exact[1]):
            continue
        assignments_by_slot[slot_index] = build_template_slot_assignment(slot, exact[1])
        used_asset_indexes.add(exact[0])

    # Exact source identities are authoritative and may repeat across deduplicated occurrences.
    for slot_index, slot in enumerate(ordered_slots):
        if slot_index in assignments_by_slot:
            continue
        source_asset_id = str(slot.get("source_asset_id") or "")
        if not source_asset_id:
            continue
        exact = next(
            ((asset_index, asset) for asset_index, asset in indexed_assets if str(asset.get("id") or "") == source_asset_id),
            None,
        )
        if exact is None:
            continue
        asset_index, asset = exact
        assignments_by_slot[slot_index] = build_template_slot_assignment(slot, asset)
        used_asset_indexes.add(asset_index)

    for slot_index, slot in enumerate(ordered_slots):
        if slot_index in assignments_by_slot:
            continue
        compatible = [
            (asset_index, asset)
            for asset_index, asset in indexed_assets
            if asset_index not in used_asset_indexes and template_slot_accepts_asset(slot, asset)
        ]
        if not compatible:
            continue
        asset_index, asset = max(compatible, key=lambda item: template_slot_match_score(slot, item[1], item[0]))
        assignments_by_slot[slot_index] = build_template_slot_assignment(slot, asset)
        used_asset_indexes.add(asset_index)

    return [assignments_by_slot[index] for index in range(len(ordered_slots)) if index in assignments_by_slot]


def composition_asset_is_allowed(
    asset: dict,
    page_type: str,
    library: dict,
    projects_by_id: dict[str, dict] | None = None,
) -> bool:
    if not isinstance(asset, dict) or not asset.get("id") or asset.get("excluded") or is_style_reference_asset(asset):
        return False
    projects_by_id = projects_by_id or {
        str(project.get("id")): project
        for project in library.get("projects", [])
        if project.get("id")
    }
    if not asset_is_stored_for_composition(asset, projects_by_id):
        return False
    catalog = build_page_type_catalog(library)
    page_labels = {str(key): str(label) for key, label in catalog}
    page_key = str(page_type or "").strip()
    page_label = page_labels.get(page_key, page_key)
    raw_page_types = asset.get("page_types")
    if isinstance(raw_page_types, (list, tuple, set)) and raw_page_types:
        return any(str(item).strip() in {page_key, page_label} for item in raw_page_types)
    valid_page_types = normalize_asset_page_types(
        asset.get("page_types"),
        str(asset.get("category") or "待确认"),
        str(asset.get("object_type") or ""),
        catalog,
        asset=asset,
        library=library,
        project=projects_by_id.get(str(asset.get("project_id"))),
    )
    return page_key in valid_page_types or page_label in valid_page_types


def _template_profile_slide(project: dict, slide_number: int) -> dict | None:
    return next(
        (
            item for item in (project.get("template_profile") or {}).get("slides", [])
            if int(item.get("number", 0) or 0) == int(slide_number)
        ),
        None,
    )


def suggest_composition_page(
    library: dict,
    template_project_id: str,
    slide_number: int,
    page_type: str,
    variation: int = 0,
    locked_slots: list[str] | set[str] | tuple[str, ...] | None = None,
    existing_assignments: dict | None = None,
) -> dict:
    project = next(
        (item for item in library.get("projects", []) if str(item.get("id") or "") == str(template_project_id)),
        None,
    )
    profile_slide = _template_profile_slide(project or {}, slide_number)
    if project is None or profile_slide is None:
        raise ValueError("没有找到对应的模板页面")
    slots = [
        slot for slot in (profile_slide.get("layout") or {}).get("elements", [])
        if slot.get("kind") == "image" and slot.get("shape_path")
    ]
    projects_by_id = {
        str(item.get("id")): item
        for item in library.get("projects", [])
        if item.get("id")
    }
    assets = [
        asset for asset in library.get("assets", [])
        if composition_asset_is_allowed(asset, page_type, library, projects_by_id)
    ]
    locked = {str(item) for item in (locked_slots or [])}
    previous = {str(key): str(value) for key, value in (existing_assignments or {}).items() if str(value).strip()}
    source_ids = {str(slot.get("source_asset_id") or "") for slot in slots if slot.get("source_asset_id")}
    result_assignments = dict(previous)
    selected_ids: list[str] = []
    for slot_index, slot in enumerate(sorted(slots, key=lambda item: (int(item.get("layer_index", 0) or 0), int(item.get("slot", 0) or 0)))):
        key = slot_path_key(slot)
        if not key or key in locked:
            if previous.get(key):
                selected_ids.append(previous[key])
            continue
        required_category = canonical_category(str(slot.get("required_category") or "待确认"))
        required_subcategory = str(slot.get("required_subcategory") or "").strip()
        required_object_type = str(slot.get("required_object_type") or "").strip()
        compatible = [asset for asset in assets if template_slot_accepts_asset(slot, asset)]
        non_template = [asset for asset in compatible if str(asset.get("id") or "") not in source_ids]
        pool = non_template or compatible
        if not pool:
            continue
        ranked = sorted(
            enumerate(pool),
            key=lambda item: template_slot_match_score(slot, item[1], item[0]),
            reverse=True,
        )
        best_score = template_slot_match_score(slot, ranked[0][1], ranked[0][0])[0]
        suitable = [item for item in ranked if template_slot_match_score(slot, item[1], item[0])[0] >= best_score - 10.0]
        offset = (int(variation or 0) + slot_index) % len(suitable)
        chosen = suitable[offset][1]
        result_assignments[key] = str(chosen.get("id") or "")
        selected_ids.append(str(chosen.get("id") or ""))
    for value in result_assignments.values():
        if value and value not in selected_ids:
            selected_ids.append(value)
    return {
        "sources": list(dict.fromkeys(selected_ids))[:100],
        "slot_assignments": result_assignments,
        "variation": int(variation or 0),
        "slots": slots,
    }


def build_composition_export_plan(library: dict) -> dict:
    template_project_id = str(library.get("composition_template_project_id") or "").strip()
    project = next((item for item in library.get("projects", []) if str(item.get("id") or "") == template_project_id), None)
    if project is None or not (project.get("template_saved") or project.get("template_learned")):
        raise ValueError("请先选择已学习的方案模板")
    source_name = Path(str(project.get("source_url") or "").removeprefix("/media/originals/")).name
    if not source_name:
        raise ValueError("方案模板缺少原始 PPT")
    profile_slides = {
        int(item.get("number", 0) or 0): item
        for item in (project.get("template_profile") or {}).get("slides", [])
        if int(item.get("number", 0) or 0) > 0
    }
    selected_numbers = {int(number) for number in project.get("template_page_numbers", []) if str(number).isdigit()}
    assets_by_id = {str(asset.get("id") or ""): asset for asset in library.get("assets", []) if asset.get("id")}
    pages = []
    for index, page in enumerate(sorted(library.get("composition", []), key=lambda item: int(item.get("order", 0) or 0)), start=1):
        slide_number = int(page.get("slide_number", 0) or 0)
        if not slide_number or slide_number not in profile_slides or selected_numbers and slide_number not in selected_numbers:
            raise ValueError(f"第 {index} 页没有选择已学习的模板页面")
        selected_assets = []
        selected_ids = list(page.get("sources", []) if isinstance(page.get("sources"), list) else [])
        slot_overrides = page.get("slot_assignments") if isinstance(page.get("slot_assignments"), dict) else {}
        selected_ids.extend(str(value) for value in slot_overrides.values() if str(value).strip())
        for asset_id in dict.fromkeys(selected_ids):
            asset = assets_by_id.get(str(asset_id))
            if asset is None or asset.get("excluded") or is_style_reference_asset(asset):
                continue
            if composition_asset_is_export_blocked(asset):
                raise ValueError(f"第 {index} 页包含待确认图片，请先完成分类")
            selected_assets.append(asset)
        if not selected_assets:
            raise ValueError(f"请为第 {index} 页选择图片")
        profile_layout = profile_slides[slide_number].get("layout") or {}
        perspective = profile_layout.get("perspective") if isinstance(profile_layout.get("perspective"), dict) else derive_template_perspective_metadata(profile_layout)
        slots = []
        for raw_slot in profile_layout.get("elements") or []:
            slot = dict(raw_slot)
            template_source = assets_by_id.get(str(slot.get("source_asset_id") or ""))
            if template_source is not None:
                slot["template_source_filename"] = Path(str(template_source.get("filename") or "")).name
            slots.append(slot)
        assignments = assign_assets_to_template_slots(slots, selected_assets, slot_overrides)
        if not assignments:
            raise ValueError(f"第 {index} 页的模板没有可用图片槽")
        pages.append({
            "order": index,
            "page_id": str(page.get("id") or ""),
            "page_type": str(page.get("type") or ""),
            "page_label": str(page.get("label") or profile_slides[slide_number].get("page_label") or ""),
            "source_slide": slide_number,
            "slots": [slot for slot in slots if slot.get("kind") == "image" and slot.get("shape_path")],
            "assignments": assignments,
            "perspective": perspective,
        })
    if not pages:
        raise ValueError("方案制作中还没有页面")
    return {
        "template_project_id": template_project_id,
        "source_name": source_name,
        "pages": pages,
    }


def normalize_composition_pages(
    library: dict,
    template_project_id: str,
    pages: list[dict],
    auto_suggest: bool = True,
) -> list[dict]:
    if not isinstance(pages, list) or len(pages) > 200:
        raise ValueError("方案制作页面数量必须是 0 到 200 页")
    template_project_id = str(template_project_id or "").strip()[:80]
    template_project = next(
        (item for item in library.get("projects", []) if str(item.get("id") or "") == template_project_id),
        None,
    ) if template_project_id else None
    if template_project_id and template_project is None:
        raise ValueError("没有找到方案模板")
    if template_project_id and not template_project.get("template_saved"):
        raise ValueError("请先在方案储存中将方案设置为学习模板")
    if pages and not template_project_id:
        raise ValueError("请先为整套方案选择一个模板")
    valid_slide_numbers = {
        int(slide.get("number"))
        for slide in (template_project or {}).get("slides", [])
        if slide.get("number") is not None
        and not slide.get("deleted")
        and (
            not template_project.get("template_page_numbers")
            or int(slide.get("number")) in {int(number) for number in template_project.get("template_page_numbers", [])}
        )
    }
    page_catalog = build_page_type_catalog(library)
    page_keys = {key for key, _ in page_catalog}
    normalized = []
    for index, page in enumerate(pages, start=1):
        if not isinstance(page, dict):
            continue
        try:
            slide_number = int(page.get("slide_number") or 0)
        except (TypeError, ValueError):
            slide_number = 0
        if slide_number and slide_number not in valid_slide_numbers:
            raise ValueError(f"模板中没有第 {slide_number} 页")
        page_type = str(page.get("type") or "other").strip()
        if page_type not in page_keys:
            page_type = page_catalog[0][0] if page_catalog else page_type
        variation = max(0, min(10000, int(page.get("variation", 0) or 0)))
        raw_locked = page.get("locked_slots") if isinstance(page.get("locked_slots"), list) else []
        locked_slots = list(dict.fromkeys(str(item)[:120] for item in raw_locked if str(item).strip()))[:200]
        raw_assignments = page.get("slot_assignments") if isinstance(page.get("slot_assignments"), dict) else {}
        slot_assignments = {
            str(key)[:120]: str(value)[:80]
            for key, value in raw_assignments.items()
            if str(key).strip() and str(value).strip()
        }
        if auto_suggest and template_project is not None and slide_number:
            suggestion = suggest_composition_page(
                library,
                template_project_id,
                slide_number,
                page_type,
                variation=variation,
                locked_slots=locked_slots,
                existing_assignments=slot_assignments,
            )
            slot_assignments = suggestion.get("slot_assignments") or slot_assignments
            suggested_sources = suggestion.get("sources") or []
        else:
            suggested_sources = []
        raw_sources = page.get("sources") if isinstance(page.get("sources"), list) else []
        requested_sources = [str(item)[:80] for item in raw_sources if str(item).strip()]
        requested_sources.extend(str(value) for value in slot_assignments.values() if str(value).strip())
        requested_sources.extend(str(item) for item in suggested_sources if str(item).strip())
        projects_by_id = {
            str(project.get("id")): project
            for project in library.get("projects", [])
            if project.get("id")
        }
        allowed_source_ids = {
            str(asset.get("id"))
            for asset in library.get("assets", [])
            if composition_asset_is_allowed(asset, page_type, library, projects_by_id)
        }
        normalized_sources = list(dict.fromkeys(item for item in requested_sources if item in allowed_source_ids))[:100]
        perspective = {}
        if template_project is not None and slide_number:
            profile_slide = _template_profile_slide(template_project, slide_number) or {}
            profile_layout = profile_slide.get("layout") if isinstance(profile_slide.get("layout"), dict) else {}
            perspective = profile_layout.get("perspective") if isinstance(profile_layout.get("perspective"), dict) else derive_template_perspective_metadata(profile_layout)
        normalized.append({
            "id": str(page.get("id") or uuid.uuid4().hex)[:120],
            "order": index,
            "type": page_type,
            "label": str(page.get("label") or "其他/待确认")[:120],
            "slide_number": slide_number,
            "sources": normalized_sources,
            "slot_assignments": {key: value for key, value in slot_assignments.items() if value in allowed_source_ids},
            "locked_slots": locked_slots,
            "variation": variation,
            "preview_url": str(page.get("preview_url") or "")[:240],
            "perspective": perspective,
        })
    return normalized


def composition_pages_with_perspective(library: dict) -> list[dict]:
    """Expose legacy composition pages with derived perspective metadata without writing data."""
    template_project_id = str(library.get("composition_template_project_id") or "").strip()
    template_project = next(
        (item for item in library.get("projects", []) if str(item.get("id") or "") == template_project_id),
        None,
    )
    pages = []
    for raw_page in library.get("composition", []) if isinstance(library.get("composition"), list) else []:
        if not isinstance(raw_page, dict):
            continue
        page = copy.deepcopy(raw_page)
        perspective = page.get("perspective") if isinstance(page.get("perspective"), dict) else None
        if perspective is None or perspective.get("version") != 1:
            try:
                slide_number = int(page.get("slide_number") or 0)
            except (TypeError, ValueError):
                slide_number = 0
            profile_slide = _template_profile_slide(template_project or {}, slide_number) if slide_number else None
            layout = profile_slide.get("layout") if isinstance(profile_slide, dict) and isinstance(profile_slide.get("layout"), dict) else {}
            perspective = layout.get("perspective") if isinstance(layout.get("perspective"), dict) else derive_template_perspective_metadata(layout)
        page["perspective"] = perspective
        pages.append(page)
    return pages


def composition_asset_thumbnail_path(asset: dict) -> Path | None:
    from PIL import Image

    source_path = ASSETS_DIR / Path(str(asset.get("filename") or "")).name
    if not source_path.exists():
        return None
    digest = str(asset.get("content_hash") or asset.get("id") or "").strip()
    if not digest:
        digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
    target = COMPOSITION_THUMBS_DIR / f"{digest[:40]}-trim-v2.jpg"
    if target.exists():
        return target
    temporary = target.with_suffix(".tmp.jpg")
    try:
        with Image.open(source_path) as source:
            rgba = trim_transparent_border(source)
            rgba.thumbnail((640, 640), Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", rgba.size, "#f4f1ec")
            canvas.paste(rgba, mask=rgba.getchannel("A"))
            canvas.save(temporary, format="JPEG", quality=82, optimize=True)
        temporary.replace(target)
        return target
    except Exception:
        temporary.unlink(missing_ok=True)
        return source_path


def render_composition_previews(library: dict) -> list[dict]:
    from PIL import Image, ImageOps

    plan = build_composition_export_plan(library)
    project = next(
        item for item in library.get("projects", [])
        if str(item.get("id") or "") == str(plan.get("template_project_id") or "")
    )
    assets_by_id = {str(asset.get("id")): asset for asset in library.get("assets", []) if asset.get("id")}
    pages_by_id = {str(page.get("id")): page for page in library.get("composition", []) if page.get("id")}
    rendered_pages = []
    for page_plan in plan.get("pages", []):
        page = pages_by_id.get(str(page_plan.get("page_id"))) or {}
        source_slide = int(page_plan.get("source_slide", 0) or 0)
        source_slide_data = next((item for item in project.get("slides", []) if int(item.get("number", 0) or 0) == source_slide), {})
        base_path = slide_preview_path(source_slide_data)
        if base_path is not None and base_path.exists():
            canvas = Image.open(base_path).convert("RGBA")
        else:
            canvas = Image.new("RGBA", (1280, 720), (245, 242, 237, 255))
        profile_slide = _template_profile_slide(project, source_slide)
        template_canvas = (
            ((profile_slide or {}).get("layout") or {}).get("canvas")
            or (source_slide_data.get("template_layout") or {}).get("canvas")
            or {}
        )
        canvas = resize_preview_canvas_to_template_ratio(
            canvas,
            template_canvas.get("width", 0),
            template_canvas.get("height", 0),
        )
        width, height = canvas.size
        assignments_by_path = {
            slot_path_key(assignment): assignment
            for assignment in page_plan.get("assignments", [])
        }
        for slot in page_plan.get("slots", []):
            assignment = assignments_by_path.get(slot_path_key(slot))
            if assignment is None:
                continue
            asset = assets_by_id.get(str(assignment.get("source_asset_id") or ""))
            if asset is None:
                continue
            source_path = composition_asset_thumbnail_path(asset)
            if source_path is None or not source_path.exists():
                continue
            try:
                with Image.open(source_path) as source:
                    image = source.convert("RGBA")
                    replacement_path = ASSETS_DIR / Path(str(asset.get("filename") or "")).name
                    template_path = ASSETS_DIR / Path(str(assignment.get("template_source_filename") or "")).name
                    if should_mirror_asset(replacement_path, template_path):
                        image = ImageOps.mirror(image)
                    box_width = max(1, round(float(slot.get("width", 0) or 0) * width))
                    box_height = max(1, round(float(slot.get("height", 0) or 0) * height))
                    fitted = fit_composition_image(
                        image,
                        (box_width, box_height),
                        str(assignment.get("placement_mode") or "contain"),
                    )
                    left = round(float(slot.get("left", 0) or 0) * width)
                    top = round(float(slot.get("top", 0) or 0) * height)
                    canvas.alpha_composite(fitted, (left, top))
            except Exception:
                continue
        digest = hashlib.sha256(json.dumps({
            "template": plan.get("template_project_id"),
            "page": page_plan.get("page_id"),
            "slide": source_slide,
            "assignments": [(item.get("shape_path"), item.get("source_asset_id")) for item in page_plan.get("assignments", [])],
            "perspective": page_plan.get("perspective") or {},
        }, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:20]
        filename = f"composition-preview-{digest}.jpg"
        canvas.convert("RGB").save(PREVIEWS_DIR / filename, quality=88, optimize=True)
        page["preview_url"] = f"/media/previews/{filename}"
        page["perspective"] = page_plan.get("perspective") or {}
        rendered_pages.append(page)
    return rendered_pages


def composition_export_is_confirmed(payload: object) -> bool:
    return isinstance(payload, dict) and payload.get("confirmed") is True


def composition_asset_is_export_blocked(asset: dict) -> bool:
    if not isinstance(asset, dict):
        return True
    if str(asset.get("review_state") or "").strip().lower() == "pending":
        return True
    category = str(asset.get("category") or "").strip()
    return category in {"待确认", "其他/待确认"}


def validate_composition_export_delivery(output_path: Path, expected_slide_count: int | None = None) -> dict:
    output_path = Path(output_path)
    try:
        size = output_path.stat().st_size
    except OSError as error:
        raise ValueError("交付文件不存在") from error
    if size <= 0 or not zipfile.is_zipfile(output_path):
        raise ValueError("交付文件不是有效 PPTX")
    try:
        with zipfile.ZipFile(output_path) as archive:
            broken_member = archive.testzip()
    except (OSError, zipfile.BadZipFile) as error:
        raise ValueError("交付文件无法读取") from error
    if broken_member:
        raise ValueError("交付文件包含损坏内容")
    try:
        from pptx import Presentation

        slide_count = len(Presentation(str(output_path)).slides)
    except Exception as error:
        raise ValueError("交付文件无法读取") from error
    if expected_slide_count is not None and slide_count != int(expected_slide_count):
        raise ValueError("交付文件页数与方案不一致")
    return {
        "filename": output_path.name,
        "size": size,
        "slide_count": slide_count,
        "sha256": hashlib.sha256(output_path.read_bytes()).hexdigest(),
    }


def prepare_composition_assignment_images(plan: dict, assets_dir: Path, temp_dir: Path) -> int:
    from PIL import Image, ImageOps

    prepared = 0
    temp_dir.mkdir(parents=True, exist_ok=True)
    for page in plan.get("pages", []):
        for assignment in page.get("assignments", []):
            source_path = assets_dir / Path(str(assignment.get("source_filename") or "")).name
            if not source_path.exists():
                raise FileNotFoundError(f"找不到资料库图片：{source_path.name}")
            if str(assignment.get("source_asset_id") or "") == str(assignment.get("template_source_asset_id") or ""):
                assignment["image_path"] = str(source_path.resolve())
                continue
            ratio = float(assignment.get("aspect_ratio", 0) or 0)
            if ratio <= 0:
                assignment["image_path"] = str(source_path.resolve())
                continue
            with Image.open(source_path) as source:
                rgba = source.convert("RGBA")
                template_path = Path(assets_dir) / Path(str(assignment.get("template_source_filename") or "")).name
                mirrored = should_mirror_asset(source_path, template_path)
                if mirrored:
                    rgba = ImageOps.mirror(rgba)
                if assignment.get("placement_mode") != "cover":
                    rgba = trim_transparent_border(rgba)
                assignment["mirror_horizontal"] = mirrored
                width = 1600
                height = max(1, round(width / ratio))
                fitted = fit_composition_image(
                    rgba,
                    (width, height),
                    str(assignment.get("placement_mode") or "contain"),
                )
                prepared_path = temp_dir / f"page-{page['order']}-slot-{assignment.get('slot', prepared)}.png"
                fitted.save(prepared_path, format="PNG", optimize=True)
            assignment["image_path"] = str(prepared_path.resolve())
            prepared += 1
    return prepared


def find_pptx_shape_by_path(slide, shape_path: list[int] | tuple[int, ...]):
    collection = slide.shapes
    found = None
    parent_collection = None
    for depth, shape_id in enumerate(shape_path):
        parent_collection = collection
        found = next((shape for shape in collection if int(getattr(shape, "shape_id", 0) or 0) == int(shape_id)), None)
        if found is None:
            return None
        if depth < len(shape_path) - 1:
            collection = getattr(found, "shapes", None)
            if collection is None:
                return None
    return (found, parent_collection) if found is not None and parent_collection is not None else None


def remove_off_canvas_pictures(slide, slide_number: int, canvas_width: int, canvas_height: int) -> int:
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    outside_paths = [
        tuple(shape_path)
        for shape, shape_path, _layer_path, _group_member_key, absolute_box in iter_template_shapes(
            slide.shapes,
            slide_number,
        )
        if (shape.shape_type == MSO_SHAPE_TYPE.PICTURE or shape_has_embedded_image(shape))
        and not template_box_intersects_canvas(absolute_box, canvas_width, canvas_height)
    ]
    removed = 0
    for shape_path in sorted(outside_paths, key=len, reverse=True):
        found = find_pptx_shape_by_path(slide, shape_path)
        if found is None:
            continue
        target, shape_collection = found
        shape_collection._spTree.remove(target.element)
        removed += 1
    return removed


def move_pptx_shape_to_layer(slide, shape, layer_index: int) -> None:
    shape_tree = slide.shapes._spTree
    element = shape.element
    shape_tree.remove(element)
    insert_at = min(max(2 + int(layer_index), 2), len(shape_tree))
    shape_tree.insert(insert_at, element)


def replace_pptx_shape_image(shape, image_path: Path) -> bool:
    from pptx.oxml.ns import qn

    blips = list(shape._element.xpath(".//a:blip"))
    if not blips:
        return False
    _, relationship_id = shape.part.get_or_add_image_part(str(image_path))
    for blip in blips:
        blip.set(qn("r:embed"), relationship_id)
    return True


def export_composition_pptx(
    library: dict,
    output_path: Path,
    originals_dir: Path = ORIGINALS_DIR,
    assets_dir: Path = ASSETS_DIR,
    temp_root: Path = CODEX_TEMP_DIR,
) -> dict:
    from pptx import Presentation

    plan = build_composition_export_plan(library)
    source_path = originals_dir / Path(plan["source_name"]).name
    if source_path.suffix.lower() not in {".pptx", ".pptm"} or not source_path.exists():
        raise ValueError("原始 PPT 模板不存在")
    source_slides = [int(page.get("source_slide", 0) or 0) for page in plan.get("pages", [])]
    if len(source_slides) != len(set(source_slides)):
        raise ValueError("当前测试版同一模板页只能使用一次")
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    task_dir = Path(temp_root) / f"mur-design-export-{uuid.uuid4().hex}"
    task_dir.mkdir(parents=True, exist_ok=True)
    prepared_count = prepare_composition_assignment_images(plan, Path(assets_dir), task_dir / "images")
    export_plan_path = task_dir / "export-plan.json"
    export_plan_path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")

    presentation = Presentation(str(source_path))
    slide_ids = list(presentation.slides._sldIdLst)
    selected_ids = []
    for slide_number in source_slides:
        if slide_number < 1 or slide_number > len(slide_ids):
            raise ValueError(f"模板中没有第 {slide_number} 页")
        selected_ids.append(slide_ids[slide_number - 1])
    for slide_id in slide_ids:
        if slide_id in selected_ids:
            continue
        presentation.part.drop_rel(slide_id.rId)
        presentation.slides._sldIdLst.remove(slide_id)
    for slide_id in selected_ids:
        presentation.slides._sldIdLst.remove(slide_id)
        presentation.slides._sldIdLst.append(slide_id)

    replaced_count = 0
    removed_off_canvas_count = 0
    for page, slide in zip(plan.get("pages", []), presentation.slides):
        removed_off_canvas_count += remove_off_canvas_pictures(
            slide,
            int(page.get("source_slide", 0) or 0),
            presentation.slide_width,
            presentation.slide_height,
        )
        assignments_by_path = {
            tuple(int(value) for value in assignment.get("shape_path", [])): assignment
            for assignment in page.get("assignments", [])
        }
        for slot in page.get("slots", []):
            found = find_pptx_shape_by_path(slide, slot.get("shape_path", []))
            if found is None:
                continue
            target, shape_collection = found
            assignment = assignments_by_path.get(tuple(int(value) for value in slot.get("shape_path", [])))
            if assignment is None:
                continue
            image_path = Path(str(assignment.get("image_path") or ""))
            if not image_path.exists():
                continue
            if not replace_pptx_shape_image(target, image_path):
                raise RuntimeError(f"模板第 {page['source_slide']} 页的图片槽 {assignment.get('slot')} 无法替换")
            if str(assignment.get("source_asset_id") or "") != str(assignment.get("template_source_asset_id") or ""):
                target.crop_left = 0
                target.crop_right = 0
                target.crop_top = 0
                target.crop_bottom = 0
            target.name = f"Mur Design Asset {page['order']}-{assignment.get('slot', replaced_count)}"
            replaced_count += 1
    presentation.save(str(output_path))
    delivery = validate_composition_export_delivery(output_path, expected_slide_count=len(plan.get("pages", [])))
    return {
        "path": str(output_path),
        "slide_count": len(plan.get("pages", [])),
        "replaced_count": replaced_count,
        "removed_off_canvas_count": removed_off_canvas_count,
        "prepared_background_count": prepared_count,
        "delivery": delivery,
        "plan": plan,
    }


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def safe_name(value: str) -> str:
    value = re.sub(r"[^\w\-. ]+", "_", value, flags=re.UNICODE).strip()
    return value[:120] or "未命名"


def _default_page_name_prefix(name: str) -> tuple[str, bool]:
    for prefix_id, prefix_name, allow_without_suffix in DEFAULT_PAGE_NAME_PREFIXES:
        if prefix_name == name:
            return prefix_id, allow_without_suffix
    return uuid.uuid5(uuid.NAMESPACE_URL, f"mur-design:page-name-prefix:{name}").hex, False


def _validated_page_name_prefix_name(value: object) -> str:
    name = str(value or "").strip()[:40]
    if name in PAGE_NAME_RESERVED_VALUES:
        raise ValueError("分页类目名称不能为空或使用保留名称")
    if "-" in name:
        raise ValueError("分页类目 XXX 不能包含连字符")
    return name


def normalize_page_name_prefixes(library: dict) -> list[dict]:
    raw_prefixes = library.get("page_name_prefixes")
    normalized: list[dict] = []
    seen_ids: set[str] = set()
    seen_names: set[str] = set()

    if isinstance(raw_prefixes, list):
        for item in raw_prefixes:
            if not isinstance(item, dict):
                continue
            try:
                name = _validated_page_name_prefix_name(item.get("name"))
            except ValueError:
                continue
            prefix_id = str(item.get("id") or _default_page_name_prefix(name)[0]).strip()[:80]
            if not prefix_id or prefix_id in seen_ids or name in seen_names:
                continue
            default_id, default_exception = _default_page_name_prefix(name)
            normalized.append({
                "id": prefix_id or default_id,
                "name": name,
                "allow_without_suffix": bool(item.get("allow_without_suffix", default_exception)),
            })
            seen_ids.add(prefix_id)
            seen_names.add(name)
    else:
        for item in library.get("classification_memory", []):
            if not isinstance(item, dict):
                continue
            label = str(item.get("label") or "").strip()
            if not label or label in PAGE_NAME_RESERVED_VALUES:
                continue
            prefix_name, separator, _ = label.partition("-")
            try:
                prefix_name = _validated_page_name_prefix_name(prefix_name)
            except ValueError:
                continue
            if prefix_name in seen_names:
                continue
            prefix_id, default_exception = _default_page_name_prefix(prefix_name)
            normalized.append({
                "id": prefix_id,
                "name": prefix_name,
                "allow_without_suffix": bool(default_exception or not separator),
            })
            seen_ids.add(prefix_id)
            seen_names.add(prefix_name)
        if not normalized:
            normalized = [
                {"id": prefix_id, "name": name, "allow_without_suffix": allow_without_suffix}
                for prefix_id, name, allow_without_suffix in DEFAULT_PAGE_NAME_PREFIXES
            ]

    library["page_name_prefixes"] = normalized
    return normalized


def validate_page_name(
    library: dict,
    *,
    prefix_id: str = "",
    suffix: str = "",
    label: str = "",
) -> dict:
    prefixes = normalize_page_name_prefixes(library)
    prefix = next((item for item in prefixes if str(item.get("id")) == str(prefix_id).strip()), None)
    normalized_suffix = str(suffix or "").strip()
    normalized_label = str(label or "").strip()

    if prefix is None and normalized_label:
        prefix = next((item for item in prefixes if item.get("allow_without_suffix") and item.get("name") == normalized_label), None)
        if prefix is None:
            prefix = next(
                (
                    item
                    for item in sorted(prefixes, key=lambda candidate: len(str(candidate.get("name") or "")), reverse=True)
                    if normalized_label.startswith(f"{item.get('name')}-")
                ),
                None,
            )
        if prefix is not None and not prefix.get("allow_without_suffix"):
            normalized_suffix = normalized_label[len(str(prefix.get("name"))) + 1:].strip()
    if prefix is None:
        raise ValueError("没有找到分页类目 XXX，请先由用户新建类目")

    if prefix.get("allow_without_suffix"):
        if normalized_suffix:
            raise ValueError("该分页类目使用固定名称，不填写具体名称 YYY")
        final_label = str(prefix.get("name") or "").strip()
    else:
        normalized_suffix = normalized_suffix[:60]
        if normalized_suffix in PAGE_NAME_RESERVED_VALUES:
            raise ValueError("请填写分页的具体名称 YYY")
        final_label = f"{prefix.get('name')}-{normalized_suffix}"
    return {
        "prefix_id": prefix.get("id"),
        "prefix": prefix.get("name"),
        "suffix": normalized_suffix,
        "label": final_label[:80],
    }


def create_page_name_prefix(library: dict, name: str) -> dict:
    normalized_name = _validated_page_name_prefix_name(name)
    prefixes = normalize_page_name_prefixes(library)
    if any(item.get("name") == normalized_name for item in prefixes):
        raise ValueError("分页类目已存在")
    created = {"id": uuid.uuid4().hex, "name": normalized_name, "allow_without_suffix": False}
    prefixes.append(created)
    library["page_name_prefixes"] = prefixes
    return created


def _rename_page_label(value: object, old_name: str, new_name: str, allow_without_suffix: bool) -> str:
    label = str(value or "").strip()
    if allow_without_suffix and label == old_name:
        return new_name
    if label.startswith(f"{old_name}-"):
        return f"{new_name}-{label[len(old_name) + 1:]}"
    return label


def rename_page_name_prefix(library: dict, prefix_id: str, name: str) -> dict:
    normalized_name = _validated_page_name_prefix_name(name)
    prefixes = normalize_page_name_prefixes(library)
    prefix = next((item for item in prefixes if str(item.get("id")) == str(prefix_id)), None)
    if prefix is None:
        raise ValueError("没有找到分页类目")
    if any(item is not prefix and item.get("name") == normalized_name for item in prefixes):
        raise ValueError("分页类目已存在")
    old_name = str(prefix.get("name") or "")
    if old_name == normalized_name:
        return prefix

    allow_without_suffix = bool(prefix.get("allow_without_suffix"))
    prefix["name"] = normalized_name
    for project in library.get("projects", []):
        for slide in project.get("slides", []):
            for field in ("classification", "classification_candidate"):
                value = slide.get(field)
                if not isinstance(value, dict):
                    continue
                current_label = str(value.get("label") or "").strip()
                renamed_label = _rename_page_label(current_label, old_name, normalized_name, allow_without_suffix)
                if str(value.get("prefix_id") or "") == str(prefix_id) or renamed_label != current_label:
                    value["prefix_id"] = prefix_id
                    value["prefix"] = normalized_name
                    value["label"] = renamed_label
    for item in library.get("classification_memory", []):
        if not isinstance(item, dict):
            continue
        current_label = str(item.get("label") or "").strip()
        renamed_label = _rename_page_label(current_label, old_name, normalized_name, allow_without_suffix)
        if str(item.get("prefix_id") or "") == str(prefix_id) or renamed_label != current_label:
            item["prefix_id"] = prefix_id
            item["label"] = renamed_label
    for asset in library.get("assets", []):
        page_types = asset.get("page_types")
        if isinstance(page_types, list):
            asset["page_types"] = [
                _rename_page_label(value, old_name, normalized_name, allow_without_suffix)
                for value in page_types
            ]
    return prefix


def read_library() -> dict:
    if not LIBRARY_FILE.exists():
        return {"projects": [], "assets": [], "composition": [], "composition_template_project_id": ""}
    try:
        global LIBRARY_CACHE, LIBRARY_CACHE_MTIME_NS
        mtime_ns = LIBRARY_FILE.stat().st_mtime_ns
        with LIBRARY_CACHE_LOCK:
            if LIBRARY_CACHE is not None and mtime_ns == LIBRARY_CACHE_MTIME_NS:
                return copy.deepcopy(LIBRARY_CACHE)
        library = json.loads(LIBRARY_FILE.read_text(encoding="utf-8"))
        if not isinstance(library, dict):
            return {"projects": [], "assets": [], "composition": [], "composition_template_project_id": ""}
        library.setdefault("projects", [])
        library.setdefault("assets", [])
        library.setdefault("composition", [])
        library.setdefault("composition_template_project_id", "")
        library.setdefault("classification_memory", [])
        library.setdefault("asset_classification_memory", [])
        library.setdefault("asset_exclusion_memory", [])
        library["page_name_prefixes"] = normalize_page_name_prefixes(library)
        library["taxonomy"] = normalize_taxonomy(library.get("taxonomy"))
        library["page_types"] = [{"key": key, "label": label} for key, label in build_page_type_catalog(library)]
        apply_asset_exclusion_memory(library)
        with LIBRARY_CACHE_LOCK:
            LIBRARY_CACHE = copy.deepcopy(library)
            LIBRARY_CACHE_MTIME_NS = mtime_ns
        return library
    except (OSError, json.JSONDecodeError):
        return {"projects": [], "assets": [], "composition": [], "composition_template_project_id": ""}


def library_response_bytes() -> bytes:
    """Reuse the serialized library while the source file is unchanged."""
    global LIBRARY_RESPONSE_CACHE, LIBRARY_RESPONSE_CACHE_MTIME_NS
    with LIBRARY_CACHE_LOCK:
        try:
            mtime_ns = LIBRARY_FILE.stat().st_mtime_ns
        except OSError:
            mtime_ns = 0
        if LIBRARY_RESPONSE_CACHE is not None and mtime_ns == LIBRARY_RESPONSE_CACHE_MTIME_NS:
            return LIBRARY_RESPONSE_CACHE
        payload = json_bytes(read_library())
        LIBRARY_RESPONSE_CACHE = payload
        LIBRARY_RESPONSE_CACHE_MTIME_NS = mtime_ns
        return payload


def _asset_review_revision(asset: dict) -> float:
    for key in ("draft_updated_at", "classification_saved_at"):
        try:
            value = float(asset.get(key, 0) or 0)
        except (TypeError, ValueError):
            value = 0.0
        if value > 0:
            return value
    return 0.0


def _merge_live_asset_review_fields(library: dict) -> None:
    if not LIBRARY_FILE.exists():
        return
    try:
        live = json.loads(LIBRARY_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return
    live_assets = {
        str(asset.get("id")): asset
        for asset in live.get("assets", [])
        if isinstance(asset, dict) and asset.get("id")
    }
    review_fields = (
        "category", "subcategory", "object_type", "page_types", "category_confidence",
        "classification_reason", "classification_source", "classified_at", "excluded",
        "library_scope", "review_state", "recognition_draft", "draft_updated_at",
        "classification_saved_at",
    )
    for asset in library.get("assets", []):
        live_asset = live_assets.get(str(asset.get("id")))
        if live_asset is None or _asset_review_revision(live_asset) <= _asset_review_revision(asset):
            continue
        for key in review_fields:
            if key in live_asset:
                asset[key] = copy.deepcopy(live_asset[key])
            else:
                asset.pop(key, None)


def write_library(library: dict) -> None:
    global LIBRARY_CACHE, LIBRARY_CACHE_MTIME_NS, LIBRARY_RESPONSE_CACHE, LIBRARY_RESPONSE_CACHE_MTIME_NS, TAXONOMY_CACHE, TAXONOMY_CACHE_MTIME_NS
    with LIBRARY_WRITE_LOCK:
        _merge_live_asset_review_fields(library)
        temporary = LIBRARY_FILE.with_suffix(".tmp")
        temporary.write_text(json.dumps(library, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(LIBRARY_FILE)
        with LIBRARY_CACHE_LOCK:
            LIBRARY_CACHE = copy.deepcopy(library)
            LIBRARY_CACHE_MTIME_NS = LIBRARY_FILE.stat().st_mtime_ns
            LIBRARY_RESPONSE_CACHE = None
            LIBRARY_RESPONSE_CACHE_MTIME_NS = 0
            TAXONOMY_CACHE = normalize_taxonomy(library.get("taxonomy"))
            TAXONOMY_CACHE_MTIME_NS = LIBRARY_CACHE_MTIME_NS


def classify_slide(text: str, image_count: int) -> dict:
    normalized = (text or "").lower()
    best = None
    best_score = 0
    for key, label, keywords, confidence in CATEGORY_RULES:
        hits = sum(1 for keyword in keywords if keyword.lower() in normalized)
        if hits and (hits > best_score or (hits == best_score and best is not None and confidence > best["confidence"])):
            best_score = hits
            best = {"key": key, "label": label, "confidence": confidence}
    if best:
        return best
    if image_count >= 5:
        return {"key": "moodboard", "label": "图片拼贴页", "confidence": 0.58}
    if image_count >= 2:
        return {"key": "inspiration", "label": "意向图片页", "confidence": 0.48}
    return {"key": "unknown", "label": "待确认", "confidence": 0.35}


def page_memory_features(project: dict, slide: dict) -> dict:
    text = re.sub(r"\s+", " ", str(slide.get("text") or "").strip().lower())[:1200]
    tokens: set[str] = set()
    for segment in re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]+", text):
        if re.fullmatch(r"[\u4e00-\u9fff]+", segment):
            tokens.add(segment)
            tokens.update(segment[index:index + 2] for index in range(max(0, len(segment) - 1)))
        else:
            tokens.add(segment)
    layout = slide.get("template_layout") or {}
    kinds = sorted(str(item.get("kind") or "shape") for item in layout.get("elements", []) if isinstance(item, dict))
    return {
        "style": str(project.get("style") or "").strip(),
        "text_tokens": sorted(token for token in tokens if len(token) >= 2),
        "image_count": int(slide.get("image_count", 0) or 0),
        "layout_kinds": kinds[:80],
    }


def remember_manual_classification(library: dict, project: dict, slide: dict) -> None:
    memory = library.setdefault("classification_memory", [])
    classification = slide.get("classification") or {}
    features = page_memory_features(project, slide)
    record = {
        "id": f"{project.get('id')}:{slide.get('number')}",
        "project_id": project.get("id"),
        "project_name": project.get("name"),
        "slide_number": slide.get("number"),
        "key": str(classification.get("key") or "manual")[:80],
        "label": str(classification.get("label") or "待确认").strip()[:80],
        "text_sample": str(slide.get("text") or "").strip()[:500],
        "features": features,
        "updated_at": now_iso(),
    }
    try:
        page_name = validate_page_name(library, label=record["label"])
    except ValueError:
        page_name = None
    if page_name:
        record["prefix_id"] = page_name["prefix_id"]
        record["suffix"] = page_name["suffix"]
        catalog = build_page_name_catalog(
            normalize_page_name_prefixes(library),
            [item for item in memory if isinstance(item, dict)],
            _existing_import_page_labels(library),
        )
        label_parts = (catalog.get("label_parts") or {}).get(record["label"], {})
        role = str(label_parts.get("role") or "")
        title = str(slide.get("title") or "").strip()
        if not title:
            title = next((line.strip() for line in str(slide.get("text") or "").splitlines() if line.strip()), "")
        structure_evidence = validated_manual_structure_evidence(
            {
                "title_aliases": [title] if title else [],
                "chapter": role if role in {"cover", "story", "plan", "back"} else "spaces" if role else "",
                "space": str(label_parts.get("space") or ""),
                "role": role,
                "layout_signature": page_layout_signature(slide),
            }
        )
        record.update(structure_evidence)
    for index, existing in enumerate(memory):
        if existing.get("id") == record["id"]:
            memory[index] = record
            break
    else:
        memory.append(record)
    if len(memory) > 1000:
        del memory[:-1000]


def remember_manual_asset_classification(library: dict, project: dict, asset: dict) -> None:
    """Persist exact-image and perceptual-hash corrections so repeat/near-identical images reuse them."""
    content_hash = str(asset.get("content_hash") or "").strip()
    perceptual_hash = ensure_asset_perceptual_hash(asset, ASSETS_DIR)
    if not content_hash and not perceptual_hash:
        return
    memory = library.setdefault("asset_classification_memory", [])
    record = {
        "id": f"asset:{content_hash}" if content_hash else f"asset-dhash:{perceptual_hash}",
        "content_hash": content_hash,
        "perceptual_hash": perceptual_hash,
        "style": str(project.get("style") or "").strip(),
        "category": str(asset.get("category") or "待确认"),
        "subcategory": str(asset.get("subcategory") or "")[:120],
        "object_type": str(asset.get("object_type") or "")[:80],
        "page_types": list(asset.get("page_types") or []),
        "updated_at": now_iso(),
    }
    for index, existing in enumerate(memory):
        if existing.get("id") == record["id"]:
            memory[index] = record
            break
    else:
        memory.append(record)
    if len(memory) > 2000:
        del memory[:-2000]


def remembered_asset_result(library: dict, asset: dict, project: dict, slide: dict) -> dict | None:
    content_hash = str(asset.get("content_hash") or "").strip()
    memory_items = [item for item in library.get("asset_classification_memory", []) if isinstance(item, dict)]
    if content_hash:
        records = [item for item in memory_items if str(item.get("content_hash") or "") == content_hash]
        if records:
            record = records[-1]
            return enforce_effect_page_policy({
                "category": str(record.get("category") or "待确认"),
                "subcategory": str(record.get("subcategory") or "")[:120],
                "object_type": str(record.get("object_type") or "")[:80],
                "page_types": list(record.get("page_types") or []),
                "confidence": 1.0,
                "reason": "沿用已确认的图片分类",
            }, asset, project, slide)
    perceptual_hash = ensure_asset_perceptual_hash(asset, ASSETS_DIR)
    if not perceptual_hash:
        return None
    best_record = None
    best_distance = PERCEPTUAL_HASH_MAX_DISTANCE + 1
    for item in reversed(memory_items):
        item_dhash = normalized_perceptual_hash(item.get("perceptual_hash"))
        if not item_dhash:
            continue
        distance = dhash_distance(perceptual_hash, item_dhash)
        if distance < best_distance:
            best_distance = distance
            best_record = item
            if distance == 0:
                break
    if best_record is None:
        return None
    return enforce_effect_page_policy({
        "category": str(best_record.get("category") or "待确认"),
        "subcategory": str(best_record.get("subcategory") or "")[:120],
        "object_type": str(best_record.get("object_type") or "")[:80],
        "page_types": list(best_record.get("page_types") or []),
        "confidence": 0.95,
        "reason": "沿用相似图片的已确认分类",
    }, asset, project, slide)


CONTENT_HASH_RE = re.compile(r"^[0-9a-fA-F]{64}$")
NEAR_DUPLICATE_CONFIDENCE_THRESHOLD = 0.98


def normalized_content_hash(value: object) -> str:
    candidate = str(value or "").strip().lower()
    return candidate if CONTENT_HASH_RE.fullmatch(candidate) else ""


def is_manual_priority_asset(asset: dict) -> bool:
    source = str(asset.get("classification_source") or "").strip()
    if source in {"manual", "manual-review", "manual-draft"}:
        return True
    draft = asset.get("recognition_draft")
    return isinstance(draft, dict) and str(draft.get("classification_source") or "").strip() == "manual-draft"


def remember_manual_asset_exclusion(library: dict, asset: dict) -> dict | None:
    """Record a recoverable manual exclusion preference keyed by verified content hash (+ dHash)."""
    content_hash = normalized_content_hash(asset.get("content_hash"))
    if not content_hash:
        return None
    perceptual_hash = ensure_asset_perceptual_hash(asset, ASSETS_DIR)
    source = str(asset.get("classification_source") or "manual-delete").strip()
    if source not in {"manual-delete", "manual-page-delete"}:
        source = "manual-delete"
    memory = library.setdefault("asset_exclusion_memory", [])
    record = next((item for item in memory if isinstance(item, dict) and item.get("id") == f"asset-exclusion:{content_hash}"), None)
    if record is None:
        record = {
            "id": f"asset-exclusion:{content_hash}",
            "content_hash": content_hash,
            "decision": "exclude",
            "events": [],
        }
        if perceptual_hash:
            record["perceptual_hash"] = perceptual_hash
        memory.append(record)
    elif perceptual_hash and not record.get("perceptual_hash"):
        record["perceptual_hash"] = perceptual_hash
    event = {
        "asset_id": str(asset.get("id") or ""),
        "project_id": str(asset.get("project_id") or ""),
        "source": source,
        "source_pages": sorted(asset_source_pages(asset)),
        "reason": str(asset.get("classification_reason") or "manual exclusion"),
        "created_at": now_iso(),
    }
    event_key = "|".join((event["asset_id"], event["project_id"], event["source"], ",".join(str(page) for page in event["source_pages"])))
    event["event_key"] = event_key
    events = [item for item in record.get("events", []) if isinstance(item, dict)]
    event_exists = any(
        str(item.get("event_key") or "") == event_key
        or (
            not item.get("event_key")
            and str(item.get("asset_id") or "") == event["asset_id"]
            and str(item.get("project_id") or "") == event["project_id"]
            and str(item.get("source") or "") == event["source"]
            and sorted(item.get("source_pages") or []) == event["source_pages"]
        )
        for item in events
    )
    if not event_exists:
        record["events"] = events + [event]
        record["updated_at"] = event["created_at"]
    record["source"] = source
    record["reason"] = event["reason"]
    if "updated_at" not in record:
        record["updated_at"] = event["created_at"]
    return record


def backfill_manual_asset_exclusion_memory(library: dict) -> int:
    """Backfill exclusion memory from legacy manual decisions without changing assets."""
    before = {
        (str(record.get("id") or ""), str(event.get("event_key") or ""))
        for record in library.get("asset_exclusion_memory", [])
        if isinstance(record, dict)
        for event in record.get("events", [])
        if isinstance(event, dict)
    }
    for asset in library.get("assets", []):
        if str(asset.get("classification_source") or "").strip() not in {"manual-delete", "manual-page-delete"}:
            continue
        remember_manual_asset_exclusion(library, asset)
    after = {
        (str(record.get("id") or ""), str(event.get("event_key") or ""))
        for record in library.get("asset_exclusion_memory", [])
        if isinstance(record, dict)
        for event in record.get("events", [])
        if isinstance(event, dict)
    }
    return len(after - before)


def remembered_asset_exclusion(library: dict, asset: dict) -> dict | None:
    if is_manual_priority_asset(asset):
        return None
    content_hash = normalized_content_hash(asset.get("content_hash"))
    exclusion_items = [
        record for record in reversed(library.get("asset_exclusion_memory", []))
        if isinstance(record, dict) and record.get("decision") == "exclude"
    ]
    if content_hash:
        for record in exclusion_items:
            if normalized_content_hash(record.get("content_hash")) == content_hash:
                return record
    perceptual_hash = normalized_perceptual_hash(asset.get("perceptual_hash"))
    if not perceptual_hash:
        return None
    for record in exclusion_items:
        record_dhash = normalized_perceptual_hash(record.get("perceptual_hash"))
        if record_dhash and dhash_distance(perceptual_hash, record_dhash) <= PERCEPTUAL_HASH_MAX_DISTANCE:
            return record
    return None


def apply_asset_exclusion_memory(library: dict) -> int:
    changed = 0
    for asset in library.get("assets", []):
        record = remembered_asset_exclusion(library, asset)
        if record is None:
            continue
        if not asset.get("excluded"):
            asset["excluded"] = True
            changed += 1
        if asset.get("exclusion_memory_id") != record.get("id"):
            asset["exclusion_memory_id"] = record.get("id")
            changed += 1
        if asset.get("classification_source") in {None, "", "stored", "memory"}:
            asset["classification_source"] = "memory-exclusion"
    return changed


def is_manual_saved_asset(asset: dict) -> bool:
    """A saved human decision must never be replaced by a later vision run."""
    source = str(asset.get("classification_source") or "").strip()
    return source in {"manual", "manual-review"} and asset.get("review_state") != "pending"


def fallback_vision_result(page_types: list[str] | None = None) -> dict:
    return {
        "category": "待确认",
        "subcategory": "其他",
        "object_type": "",
        "page_types": list(page_types or ["other"]),
        "confidence": 0.0,
        "reason": "模型未返回可解析结果，已保留为待确认/其他，请人工确认后保存。",
        "fallback": True,
    }


def page_memory_similarity(memory: dict, features: dict) -> tuple[float, float]:
    saved = memory.get("features") or {}
    saved_tokens = set(saved.get("text_tokens") or [])
    current_tokens = set(features.get("text_tokens") or [])
    token_overlap = 0.0
    if saved_tokens and current_tokens:
        intersection = len(saved_tokens & current_tokens)
        token_overlap = intersection / max(1, min(len(saved_tokens), len(current_tokens)))
        token_jaccard = intersection / max(1, len(saved_tokens | current_tokens))
    else:
        token_jaccard = 0.0
    style_score = float(bool(saved.get("style") and saved.get("style") == features.get("style")))
    saved_count = int(saved.get("image_count", 0) or 0)
    current_count = int(features.get("image_count", 0) or 0)
    image_score = 1.0 - min(1.0, abs(saved_count - current_count) / max(4, saved_count, current_count))
    saved_kinds = set(saved.get("layout_kinds") or [])
    current_kinds = set(features.get("layout_kinds") or [])
    layout_score = 1.0 if saved_kinds == current_kinds and saved_kinds else len(saved_kinds & current_kinds) / max(1, len(saved_kinds | current_kinds))
    score = token_jaccard * 0.55 + style_score * 0.2 + image_score * 0.1 + layout_score * 0.15
    if not saved_tokens or not current_tokens:
        score = style_score * 0.45 + image_score * 0.25 + layout_score * 0.3
    return score, token_overlap


def _is_manual_page_classification(slide: dict) -> bool:
    if bool(slide.get("manual_classification")):
        return True
    classification = slide.get("classification") or {}
    return str(classification.get("source") or "").strip() in {"manual", "manual-review"}


def apply_page_classification_memory(library: dict, project: dict) -> int:
    memory = [item for item in library.get("classification_memory", []) if isinstance(item, dict)]
    if not memory:
        return 0
    projects_by_id = {
        str(item.get("id") or ""): item
        for item in library.get("projects", [])
        if isinstance(item, dict) and item.get("id")
    }
    target_slide_count = int(project.get("slide_count", 0) or len(project.get("slides", [])))
    applied = 0
    for slide in project.get("slides", []):
        if slide.get("deleted") or _is_manual_page_classification(slide):
            continue
        slide_number = int(slide.get("number", 0) or 0)
        position_matches = []
        for item in memory:
            if str(item.get("project_id") or "") == str(project.get("id") or ""):
                continue
            source_project = projects_by_id.get(str(item.get("project_id") or ""))
            if source_project is None:
                continue
            source_slide_count = int(source_project.get("slide_count", 0) or len(source_project.get("slides", [])))
            if source_slide_count == target_slide_count and int(item.get("slide_number", 0) or 0) == slide_number:
                position_matches.append(item)
        if position_matches:
            best = max(position_matches, key=lambda item: (str(item.get("updated_at") or ""), str(item.get("id") or "")))
            label = str(best.get("label") or "待确认").strip()
            if label not in {"", "待确认", "其他/待确认"}:
                slide["classification"] = {
                    "key": best.get("key") or "manual",
                    "label": label,
                    "confidence": 0.99,
                    "source": "memory",
                }
                slide["classification_memory_id"] = best.get("id")
                slide["classification_memory_match"] = "position"
                applied += 1
                continue
        features = page_memory_features(project, slide)
        ranked = sorted(
            (
                (page_memory_similarity(item, features), item)
                for item in memory
                if str(item.get("project_id") or "") != str(project.get("id") or "")
            ),
            key=lambda item: item[0][0],
            reverse=True,
        )
        if not ranked:
            continue
        (score, token_overlap), best = ranked[0]
        threshold = score >= 0.62 and token_overlap >= 0.5 if features.get("text_tokens") and best.get("features", {}).get("text_tokens") else score >= 0.86
        if not threshold:
            continue
        slide["classification"] = {
            "key": best.get("key") or "manual",
            "label": best.get("label") or "待确认",
            "confidence": round(min(0.96, 0.68 + score * 0.25), 2),
            "source": "memory",
        }
        slide["classification_memory_id"] = best.get("id")
        slide["classification_memory_match"] = "content"
        applied += 1
    return applied


CONTROLLED_PREFIX_ID_BY_PAGE_KEY = {
    "render": "render-page",
    "accessory": "accessory-analysis",
    "story": "story",
    "theme": "story",
    "background": "story",
    "furniture": "soft-furnishing-board",
}
PAGE_NAME_PREFIX_EVIDENCE_BY_KEY = {
    "render": ("效果图",),
    "accessory": ("饰品", "摆件", "配饰"),
    "story": ("故事线", "故事", "灵感", "意向"),
    "theme": ("主题", "概念", "设计理念"),
    "background": ("定位", "客群", "人物", "生活方式", "背景", "氛围"),
    "furniture": ("家具", "软装拼贴", "软装方案拼贴"),
}
PAGE_NAME_ROOM_SUFFIXES = (
    "主卧衣帽间（女性）", "主卧衣帽间（男性）", "主卧室次空间", "次卧室卫生间",
    "女孩房衣帽间", "主卧卫生间", "主卧衣帽间", "多功能室", "主卧室", "次卧室",
    "女孩房", "儿童房", "老人房", "卫生间", "衣帽间", "客厅", "餐厅", "厨房", "书房",
    "玄关", "走道", "阳台", "主卧", "次卧",
)


def _candidate_page_name_suffix(slide: dict, prefix_name: str) -> tuple[str, str]:
    text = str(slide.get("text") or "")
    compact_text = re.sub(r"\s+", "", text)
    for room_name in PAGE_NAME_ROOM_SUFFIXES:
        if room_name in compact_text:
            return room_name, f"页面文字包含“{room_name}”"

    ignored = {
        prefix_name, "饰品分析", "家具分析", "软装方案", "软装方案拼贴", "故事线",
        "主题", "主题页", "方案背景", "空间效果图", "效果图", "目录", "分页",
    }
    for raw_line in text.splitlines():
        line = re.sub(r"\s+", "", raw_line).strip("-—_·:：|/")
        if not re.search(r"[\u4e00-\u9fff]", line):
            continue
        if line in ignored or line in PAGE_NAME_RESERVED_VALUES or not (4 <= len(line) <= 18):
            continue
        return line, f"页面标题包含“{line}”"
    return "", ""


def infer_page_name_candidate(library: dict, slide: dict) -> dict | None:
    analysis = slide.get("classification_analysis") or slide.get("classification") or {}
    confidence = float(analysis.get("confidence", 0) or 0)
    prefixes = normalize_page_name_prefixes(library)
    text = re.sub(r"\s+", "", str(slide.get("text") or ""))
    text_matches = [item for item in prefixes if str(item.get("name") or "") in text]
    explicit_prefix_match = len(text_matches) == 1
    if len(text_matches) == 1:
        prefix = text_matches[0]
        confidence = max(confidence, 0.9)
    elif len(text_matches) > 1:
        return None
    else:
        analysis_key = str(analysis.get("key") or "")
        evidence = PAGE_NAME_PREFIX_EVIDENCE_BY_KEY.get(analysis_key, ())
        if not evidence or not any(token in text for token in evidence):
            return None
        prefix_id = CONTROLLED_PREFIX_ID_BY_PAGE_KEY.get(analysis_key)
        prefix = next((item for item in prefixes if str(item.get("id")) == str(prefix_id)), None)
    if prefix is None or confidence < 0.8:
        return None

    if prefix.get("allow_without_suffix"):
        page_name = validate_page_name(library, prefix_id=str(prefix.get("id") or ""))
        reason = f"页面识别为“{prefix.get('name')}”"
    else:
        suffix, reason = _candidate_page_name_suffix(slide, str(prefix.get("name") or ""))
        if not suffix:
            return None
        if str(prefix.get("id") or "") == "story" and suffix in PAGE_NAME_ROOM_SUFFIXES and not explicit_prefix_match:
            return None
        if str(prefix.get("id") or "") in {"accessory-analysis", "soft-furnishing-board"} and suffix not in PAGE_NAME_ROOM_SUFFIXES:
            return None
        page_name = validate_page_name(library, prefix_id=str(prefix.get("id") or ""), suffix=suffix)
    return {
        **page_name,
        "confidence": round(confidence, 2),
        "reason": reason,
        "review_state": "pending",
        "source": "system-candidate",
    }


PAGE_STRUCTURE_RECOGNITION_VERSION = "page-structure-v1"


class PageNameRecognitionConflict(ValueError):
    """The recognition batch or pending group changed before user save."""


def save_page_name_group(
    library: dict,
    project: dict,
    group_id: str,
    payload: dict,
) -> dict:
    """Apply one user-selected valid name to unchanged members of a pending group."""
    recognition = project.get("page_name_recognition")
    if not isinstance(recognition, dict):
        raise PageNameRecognitionConflict("页面识别批次不存在")
    expected_batch_id = str(payload.get("expected_batch_id") or "").strip()
    batch_id = str(recognition.get("batch_id") or "").strip()
    if not expected_batch_id or expected_batch_id != batch_id:
        raise PageNameRecognitionConflict("页面识别批次已变化，请重新识别")

    groups = recognition.get("groups")
    if not isinstance(groups, list):
        raise PageNameRecognitionConflict("待确认分组不存在")
    selected_group = next(
        (group for group in groups if isinstance(group, dict) and str(group.get("group_id") or "") == str(group_id)),
        None,
    )
    if selected_group is None:
        raise PageNameRecognitionConflict("待确认分组已变化，请重新识别")

    # Validate the user-selected name before touching any member or memory.
    validate_page_name(
        library,
        prefix_id=str(payload.get("prefix_id") or ""),
        suffix=str(payload.get("suffix") or ""),
        label=str(payload.get("label") or ""),
    )

    slide_numbers = []
    for raw_number in selected_group.get("slide_numbers") or []:
        try:
            number = int(raw_number)
        except (TypeError, ValueError):
            continue
        if number not in slide_numbers:
            slide_numbers.append(number)
    slides_by_number = {
        int(slide.get("number", 0) or 0): slide
        for slide in project.get("slides", [])
        if isinstance(slide, dict)
    }
    saved_slide_numbers = []
    skipped_slide_numbers = []
    for slide_number in slide_numbers:
        slide = slides_by_number.get(slide_number)
        if (
            slide is None
            or slide.get("deleted")
            or _is_manual_page_classification(slide)
            or str(slide.get("pending_group_id") or "") not in {"", str(group_id)}
        ):
            skipped_slide_numbers.append(slide_number)
            continue
        save_manual_page_name(library, project, slide, payload)
        saved_slide_numbers.append(slide_number)

    remaining_groups = []
    remaining_numbers = [number for number in slide_numbers if number not in saved_slide_numbers]
    for group in groups:
        if not isinstance(group, dict):
            continue
        if str(group.get("group_id") or "") != str(group_id):
            remaining_groups.append(group)
        elif remaining_numbers:
            updated_group = copy.deepcopy(group)
            updated_group["slide_numbers"] = remaining_numbers
            updated_group["member_count"] = len(remaining_numbers)
            remaining_groups.append(updated_group)
    recognition["groups"] = remaining_groups
    recognition["pending"] = max(0, int(recognition.get("pending", 0) or 0) - len(saved_slide_numbers))
    recognition["memory"] = int(recognition.get("memory", 0) or 0) + len(saved_slide_numbers)
    recognition["automatic_saving_enabled"] = False
    project["page_name_recognition"] = recognition
    return {
        "group_id": str(group_id),
        "batch_id": batch_id,
        "saved_slide_numbers": saved_slide_numbers,
        "skipped_slide_numbers": skipped_slide_numbers,
        "remaining_groups": copy.deepcopy(remaining_groups),
        "automatic_saving_enabled": False,
    }


def build_structured_page_recognition(library: dict, project: dict) -> dict:
    prefixes = normalize_page_name_prefixes(library)
    persisted_labels = _existing_import_page_labels(library)
    memories = [item for item in library.get("classification_memory", []) if isinstance(item, dict)]
    catalog = build_page_name_catalog(prefixes, memories, persisted_labels)
    decisions = recognize_page_structure(project.get("slides", []), catalog)
    groups = build_pending_groups(project.get("slides", []), decisions)
    recognition_input = {
        "version": PAGE_STRUCTURE_RECOGNITION_VERSION,
        "project": {
            "id": str(project.get("id") or ""),
            "slide_count": int(project.get("slide_count", 0) or len(project.get("slides", []))),
            "style": str(project.get("style") or ""),
        },
        "prefixes": [
            {
                "id": str(item.get("id") or ""),
                "name": str(item.get("name") or ""),
                "allow_without_suffix": bool(item.get("allow_without_suffix")),
            }
            for item in prefixes
        ],
        "persisted_labels": sorted(persisted_labels),
        "memory": [
            {
                "id": str(item.get("id") or ""),
                "label": str(item.get("label") or ""),
                "prefix_id": str(item.get("prefix_id") or ""),
                "suffix": str(item.get("suffix") or ""),
                "features": copy.deepcopy(item.get("features") or {}),
                "structure": validated_manual_structure_evidence(item),
            }
            for item in sorted(memories, key=lambda value: (str(value.get("id") or ""), str(value.get("label") or "")))
        ],
        "slides": [
            {
                "number": int(slide.get("number", 0) or 0),
                "title": str(slide.get("title") or ""),
                "title_lines": [str(item or "") for item in slide.get("title_lines", [])]
                if isinstance(slide.get("title_lines"), list)
                else [],
                "text": str(slide.get("text") or ""),
                "image_count": int(slide.get("image_count", 0) or 0),
                "layout_signature": page_layout_signature(slide),
                "classification_analysis": copy.deepcopy(
                    slide.get("classification_analysis")
                    if isinstance(slide.get("classification_analysis"), dict)
                    else slide.get("classification") or {}
                ),
                "manual_classification": _is_manual_page_classification(slide),
                "manual_label": str((slide.get("classification") or {}).get("label") or "")
                if _is_manual_page_classification(slide)
                else "",
                "deleted": bool(slide.get("deleted")),
            }
            for slide in sorted(project.get("slides", []), key=lambda item: int(item.get("number", 0) or 0))
            if isinstance(slide, dict)
        ],
    }
    canonical_input = json.dumps(recognition_input, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    input_sha256 = hashlib.sha256(canonical_input.encode("utf-8")).hexdigest()
    return {
        "version": PAGE_STRUCTURE_RECOGNITION_VERSION,
        "decisions": decisions,
        "groups": groups,
        "input_sha256": input_sha256,
        "batch_id": f"page-structure-{input_sha256[:20]}",
        "automatic_saving_enabled": False,
    }


def apply_controlled_page_naming(library: dict, project: dict) -> dict:
    candidates = []
    skipped = 0
    for slide in project.get("slides", []):
        if slide.get("deleted") or _is_manual_page_classification(slide):
            skipped += 1
            continue
        if not isinstance(slide.get("classification_analysis"), dict):
            slide["classification_analysis"] = copy.deepcopy(slide.get("classification") or {})
        slide["classification"] = {"key": "unknown", "label": "待确认", "confidence": 0.0, "source": "controlled"}
        slide.pop("classification_candidate", None)
        slide.pop("classification_memory_id", None)
        slide.pop("classification_memory_match", None)
        slide.pop("pending_group_id", None)
        candidates.append(slide)

    structured = build_structured_page_recognition(library, project)
    memory_count = apply_page_classification_memory(library, project)
    approved_labels = {
        str(item.get("label") or "").strip()
        for item in library.get("classification_memory", [])
        if isinstance(item, dict) and str(item.get("label") or "").strip() not in PAGE_NAME_RESERVED_VALUES
    }
    unresolved_numbers = set()
    for slide in candidates:
        if str((slide.get("classification") or {}).get("source") or "") == "memory":
            continue
        analysis = slide.get("classification_analysis") or {}
        analysis_label = str(analysis.get("label") or "").strip()
        try:
            analysis_confidence = float(analysis.get("confidence", 0) or 0)
        except (TypeError, ValueError):
            analysis_confidence = 0.0
        if analysis_confidence >= 0.8 and analysis_label in approved_labels:
            try:
                page_name = validate_page_name(library, label=analysis_label)
            except ValueError:
                page_name = None
            if page_name is not None:
                slide["classification"] = {
                    "key": "manual",
                    "label": page_name["label"],
                    "confidence": round(analysis_confidence, 2),
                    "source": "memory-label",
                    "prefix_id": page_name["prefix_id"],
                    "prefix": page_name["prefix"],
                    "suffix": page_name["suffix"],
                }
                slide["classification_memory_match"] = "analysis-label"
                memory_count += 1
                continue
        unresolved_numbers.add(int(slide.get("number", 0) or 0))

    unresolved_decisions = [
        decision for decision in structured["decisions"] if int(decision.get("slide_number", 0) or 0) in unresolved_numbers
    ]
    groups = build_pending_groups(project.get("slides", []), unresolved_decisions)
    decisions_by_number = {
        int(item.get("slide_number", 0) or 0): item for item in unresolved_decisions
    }
    groups_by_slide = {
        int(slide_number): group
        for group in groups
        for slide_number in group.get("slide_numbers", [])
    }
    candidate_count = 0
    pending_count = 0
    for slide in candidates:
        slide_number = int(slide.get("number", 0) or 0)
        if slide_number not in unresolved_numbers:
            continue
        decision = decisions_by_number.get(slide_number, {})
        group = groups_by_slide.get(slide_number)
        if group:
            slide["pending_group_id"] = group["group_id"]
        candidate_label = str(decision.get("candidate_label") or "")
        if candidate_label:
            try:
                page_name = validate_page_name(library, label=candidate_label)
            except ValueError:
                page_name = None
            if page_name is not None:
                analysis = slide.get("classification_analysis") or {}
                slide["classification_candidate"] = {
                    **page_name,
                    "confidence": float(analysis.get("confidence", 0) or 0),
                    "confidence_tier": decision.get("confidence_tier") or "pending",
                    "evidence": copy.deepcopy(decision.get("evidence") or []),
                    "pending_group_id": slide.get("pending_group_id"),
                    "review_state": "pending",
                    "source": "system-candidate",
                }
                candidate_count += 1
                continue
        slide.pop("classification_candidate", None)
        pending_count += 1

    result = {
        "memory": memory_count,
        "candidate": candidate_count,
        "pending": pending_count,
        "skipped": skipped,
        "batch_id": structured["batch_id"],
        "input_sha256": structured["input_sha256"],
        "automatic_saving_enabled": False,
        "groups": copy.deepcopy(groups),
    }
    project["page_name_recognition"] = {
        "version": structured["version"],
        "batch_id": structured["batch_id"],
        "input_sha256": structured["input_sha256"],
        "automatic_saving_enabled": False,
        "memory": memory_count,
        "candidate": candidate_count,
        "pending": pending_count,
        "skipped": skipped,
        "groups": copy.deepcopy(groups),
    }
    return result


def recognize_existing_project_page_names(library: dict, project: dict) -> dict:
    """Re-evaluate imported page names without inventing prefixes or remembering candidates."""
    for slide in project.get("slides", []):
        if slide.get("deleted") or _is_manual_page_classification(slide):
            continue
        if not isinstance(slide.get("classification_analysis"), dict):
            slide["classification_analysis"] = copy.deepcopy(slide.get("classification") or {})
    return apply_controlled_page_naming(library, project)


def _existing_import_page_labels(library: dict) -> set[str]:
    """Return only page labels already persisted in the library."""
    labels: set[str] = set()
    for item in library.get("classification_memory", []):
        if isinstance(item, dict):
            label = str(item.get("label") or "").strip()
            if label and label not in PAGE_NAME_RESERVED_VALUES:
                labels.add(label)
    for project in library.get("projects", []):
        for slide in project.get("slides", []):
            classification = slide.get("classification") or {}
            label = str(classification.get("label") or "").strip()
            if label and label not in PAGE_NAME_RESERVED_VALUES:
                labels.add(label)
    return labels


def apply_import_page_naming(library: dict, project: dict) -> dict:
    """Reuse persisted full page labels; never invent a label during import."""
    for slide in project.get("slides", []):
        if slide.get("deleted") or _is_manual_page_classification(slide):
            continue
        if not isinstance(slide.get("classification_analysis"), dict):
            slide["classification_analysis"] = copy.deepcopy(slide.get("classification") or {})

    result = apply_controlled_page_naming(library, project)
    for slide in project.get("slides", []):
        if slide.get("deleted") or _is_manual_page_classification(slide):
            continue
        classification = slide.get("classification") or {}
        source = str(classification.get("source") or "")
        if source in {"memory", "memory-label"}:
            classification["source"] = "import-memory"
            slide["classification"] = classification
            slide.pop("classification_reason", None)
        elif source == "controlled":
            classification["source"] = "import-controlled"
            slide["classification"] = classification
            if str(classification.get("label") or "") == "待确认":
                slide["classification_reason"] = "未匹配现有分页名称"
    project["page_name_recognition"]["automatic_saving_enabled"] = False
    return result


def save_manual_page_name(library: dict, project: dict, slide: dict, payload: dict) -> dict:
    page_name = validate_page_name(
        library,
        prefix_id=str(payload.get("prefix_id") or ""),
        suffix=str(payload.get("suffix") or ""),
        label=str(payload.get("label") or ""),
    )
    slide["classification"] = {
        "key": "manual",
        "label": page_name["label"],
        "confidence": 1.0,
        "source": "manual",
        "prefix_id": page_name["prefix_id"],
        "prefix": page_name["prefix"],
        "suffix": page_name["suffix"],
    }
    slide["manual_classification"] = True
    slide.pop("classification_candidate", None)
    slide.pop("classification_memory_id", None)
    slide.pop("classification_memory_match", None)
    remember_manual_classification(library, project, slide)
    return slide


def approve_page_name_candidate(library: dict, project: dict, slide: dict, payload: dict) -> dict:
    candidate = slide.get("classification_candidate")
    if not isinstance(candidate, dict) or candidate.get("review_state") != "pending":
        raise ValueError("这一页没有待审核名称")
    selected = {
        "prefix_id": payload.get("prefix_id") or candidate.get("prefix_id"),
        "suffix": payload.get("suffix") if "suffix" in payload else candidate.get("suffix"),
    }
    return save_manual_page_name(library, project, slide, selected)


def reject_page_name_candidate(slide: dict) -> dict:
    candidate = slide.get("classification_candidate")
    if not isinstance(candidate, dict) or candidate.get("review_state") != "pending":
        raise ValueError("这一页没有待审核名称")
    slide.pop("classification_candidate", None)
    slide["classification"] = {"key": "unknown", "label": "待确认", "confidence": 0.0, "source": "controlled"}
    return slide


def asset_category_for_slide(classification: dict) -> str | None:
    return {
        "render": "空间效果图",
        "rendering": "空间效果图",
        "background": "方案背景/氛围",
        "furniture": "家具",
        "accessory": "饰品",
        "story": "故事线意向图",
        "inspiration": "意向图",
        "moodboard": "意向图",
        "plan": "平面分析图",
        "theme": "主题意向图",
    }.get(classification.get("key"))


def apply_slide_asset_policy(assets: list[dict], slide_index: int, slide_images: list[Path], classification: dict) -> int:
    """Route obvious render-page images into the style archive."""
    if str(classification.get("source") or "") not in {"manual", "memory"}:
        return 0
    matched = [asset for asset in assets if asset["source_page"] == slide_index]
    if classification.get("key") in {"render", "rendering"}:
        for asset in matched:
            asset.update({
                "category": "空间效果图",
                "object_type": "其他空间效果图",
                "page_types": infer_asset_page_types(STYLE_REFERENCE_CATEGORY, asset=asset),
                "category_confidence": classification.get("confidence", 0),
                "classification_source": "page-rule",
                "excluded": False,
            })
            sync_asset_library_scope(asset)
    return 0


def slide_is_effect_page(slide: dict) -> bool:
    classification = slide.get("classification") or {}
    source = str(classification.get("source") or "")
    if not slide.get("manual_classification") and source not in {"manual", "memory"}:
        return False
    key = str(classification.get("key") or "").strip()
    label = str(classification.get("label") or "").strip()
    heading = re.split(r"[-－—]", label, maxsplit=1)[0].strip()
    return key in {"render", "rendering"} or heading in {"效果图页", "空间效果图"}


def is_single_large_effect_image(asset: dict, slide: dict) -> bool:
    """A true effect image is a single, dominant picture on a manually marked page."""
    if not slide_is_effect_page(slide):
        return False
    if asset.get("grouped_asset") or asset.get("is_composite"):
        return False
    try:
        area = float(asset.get("slide_area", 0) or 0)
    except (TypeError, ValueError):
        area = 0.0
    image_count = int(slide.get("image_count", 0) or 0)
    if image_count <= 1:
        return area >= 0.55
    # Multi-image effect pages can contain one dominant room view plus small detail images.
    return area >= 0.45


def enforce_effect_page_policy(result: dict, asset: dict, project: dict, slide: dict) -> dict:
    """Prevent non-effect pages and masked/composite images from becoming effect images."""
    if canonical_category(str(result.get("category") or "")) != STYLE_REFERENCE_CATEGORY:
        return result
    if is_single_large_effect_image(asset, slide):
        return result
    fallback = dict(result)
    fallback.update({
        "category": category_label_for("方案背景/氛围"),
        "subcategory": "页面背景/氛围图",
        "object_type": "场景底图",
        "page_types": infer_asset_page_types("方案背景/氛围", asset=asset, project=project),
        "reason": f"{str(result.get('reason') or '').strip()}；根据效果图页和蒙版底图规则归为方案背景/氛围",
    })
    return fallback


def unroute_effect_page_assets(project: dict, slide: dict, assets: list[dict]) -> int:
    """Put archived effect assets back into confirmation when a page is no longer an effect page."""
    if slide_is_effect_page(slide):
        return 0
    project_id = project.get("id")
    slide_number = int(slide.get("number", 0) or 0)
    changed = 0
    for asset in assets:
        if asset.get("project_id") != project_id or slide_number not in asset_source_pages(asset):
            continue
        if not is_style_reference_asset(asset):
            continue
        asset.update({
            "category": "待确认",
            "subcategory": "",
            "object_type": "",
            "page_types": infer_asset_page_types("待确认", asset=asset, project=project),
            "category_confidence": 0,
            "classification_source": "stored",
            "classification_reason": "来源页不再是人工确认的效果图页",
            "excluded": False,
        })
        asset.pop("classified_at", None)
        sync_asset_library_scope(asset)
        changed += 1
    return changed


def enforce_existing_effect_page_assets(library: dict) -> int:
    """Migrate old model results that marked non-effect pages as spatial renderings."""
    changed = 0
    projects = {str(item.get("id")): item for item in library.get("projects", [])}
    slides_by_project = {
        project_id: {
            int(slide.get("number", 0) or 0): slide
            for slide in project.get("slides", [])
            if slide.get("number") is not None
        }
        for project_id, project in projects.items()
    }
    for asset in library.get("assets", []):
        if canonical_category(str(asset.get("category") or "")) != STYLE_REFERENCE_CATEGORY:
            continue
        project_id = str(asset.get("project_id") or "")
        project_slides = slides_by_project.get(project_id, {})
        if any(slide_is_effect_page(project_slides.get(page, {})) for page in asset_source_pages(asset)):
            continue
        slide = project_slides.get(int(asset.get("source_page", 0) or 0), {})
        result = enforce_effect_page_policy({
            "category": category_label_for(STYLE_REFERENCE_CATEGORY),
            "subcategory": asset.get("subcategory") or "",
            "object_type": asset.get("object_type") or "",
            "page_types": asset.get("page_types") or [],
            "confidence": float(asset.get("category_confidence", 0) or 0),
            "reason": asset.get("classification_reason") or "",
        }, asset, projects.get(project_id, {}), slide)
        asset.update({
            "category": result["category"],
            "subcategory": result["subcategory"],
            "object_type": result["object_type"],
            "page_types": result["page_types"],
            "category_confidence": min(0.85, float(asset.get("category_confidence", 0) or 0) or 0.85),
            "classification_source": "page-rule",
            "classification_reason": result["reason"],
            "classified_at": now_iso(),
            "excluded": False,
        })
        sync_asset_library_scope(asset)
        changed += 1
    return changed


def route_effect_page_assets(project: dict, slide: dict, assets: list[dict]) -> int:
    if slide.get("deleted") or not slide_is_effect_page(slide):
        return 0
    project_id = project.get("id")
    slide_number = int(slide.get("number", 0) or 0)
    changed = 0
    for asset in assets:
        if asset.get("project_id") != project_id or slide_number not in asset_source_pages(asset) or asset.get("excluded") or asset.get("review_state") == "pending":
            continue
        if not is_single_large_effect_image(asset, slide):
            continue
        object_type = str(asset.get("object_type") or "") if canonical_category(str(asset.get("category") or "")) == STYLE_REFERENCE_CATEGORY else ""
        updates = {
            "category": category_label_for(STYLE_REFERENCE_CATEGORY),
            "subcategory": "",
            "object_type": object_type or "其他空间效果图",
            "page_types": infer_asset_page_types(STYLE_REFERENCE_CATEGORY, asset=asset, project=project),
            "category_confidence": 1.0,
            "classification_source": "manual-effect-page",
            "classification_reason": "原方案页面标记为效果图页",
            "excluded": False,
        }
        if any(asset.get(key) != value for key, value in updates.items()) or asset.get("library_scope") != STYLE_REFERENCE_SCOPE:
            asset.update(updates)
            asset["classified_at"] = now_iso()
            sync_asset_library_scope(asset)
            asset.pop("classification_error", None)
            changed += 1
    return changed


def repair_effect_page_assets(library: dict) -> int:
    """Remove detail images from the style archive while keeping them available for review."""
    projects = {str(project.get("id")): project for project in library.get("projects", [])}
    changed = 0
    for asset in library.get("assets", []):
        if asset.get("excluded") or canonical_category(str(asset.get("category") or "")) != STYLE_REFERENCE_CATEGORY:
            continue
        project = projects.get(str(asset.get("project_id")))
        if project is None:
            continue
        slide = next((item for item in project.get("slides", []) if int(item.get("number", 0) or 0) == int(asset.get("source_page", 0) or 0)), None)
        if slide is None or not slide_is_effect_page(slide) or is_single_large_effect_image(asset, slide):
            continue
        asset.update({
            "category": "待确认",
            "subcategory": "",
            "object_type": "",
            "page_types": infer_asset_page_types("待确认", asset=asset, project=project),
            "category_confidence": 0,
            "classification_source": "effect-page-filter",
            "classification_reason": "效果图页中的细节图，不属于空间效果图主图",
            "classified_at": now_iso(),
            "excluded": False,
        })
        sync_asset_library_scope(asset)
        changed += 1
    return changed


def remove_repeated_logos(assets: list[dict]) -> int:
    groups: dict[str, list[dict]] = {}
    for asset in assets:
        digest = asset.get("content_hash")
        if digest:
            groups.setdefault(digest, []).append(asset)
    logo_ids: set[str] = set()
    for group in groups.values():
        pages = {asset["source_page"] for asset in group}
        if len(pages) < 3:
            continue
        if all(asset.get("slide_area", 1) <= 0.02 and asset.get("near_edge", False) for asset in group):
            logo_ids.update(asset["id"] for asset in group)
    if not logo_ids:
        return 0
    for asset in assets:
        if asset["id"] in logo_ids:
            asset.update({
                "category": category_label_for("公司Logo"),
                "object_type": "",
                "page_types": [],
                "category_confidence": 0.98,
                "classification_source": "repeat-rule",
                "excluded": True,
            })
            sync_asset_library_scope(asset)
    return len(logo_ids)


def asset_occurrences(asset: dict) -> list[dict]:
    raw = asset.get("source_occurrences")
    if isinstance(raw, list) and raw:
        occurrences = [item for item in raw if isinstance(item, dict) and item.get("source_page") is not None]
    else:
        occurrences = [{
            "project_id": asset.get("project_id"),
            "source_page": asset.get("source_page"),
            "source_name": asset.get("source_name"),
        }]
    unique = {}
    for item in occurrences:
        page = int(item.get("source_page", 0) or 0)
        if page < 1:
            continue
        key = (str(item.get("project_id") or ""), page)
        unique[key] = {
            "project_id": item.get("project_id"),
            "source_page": page,
            "source_name": item.get("source_name") or asset.get("source_name"),
        }
    return list(unique.values())


def asset_source_pages(asset: dict) -> set[int]:
    return {int(item.get("source_page", 0) or 0) for item in asset_occurrences(asset) if int(item.get("source_page", 0) or 0) > 0}


def duplicate_priority(asset: dict) -> tuple[int, int, str]:
    source = str(asset.get("classification_source") or "")
    source_score = {
        "manual": 100,
        "manual-review": 95,
        "manual-draft": 90,
        "memory": 45,
        "page-rule": 40,
        "manual-effect-page": 40,
        "cloud-vision": 30,
        "local-vision": 25,
        "stored": 10,
    }.get(source, 15)
    non_style = 1 if not is_style_reference_asset(asset) else 0
    return (non_style, source_score, str(asset.get("classified_at") or ""))


def deduplicate_library_assets(library: dict) -> int:
    """Choose deterministic representatives without deleting source assets or files."""
    grouped: dict[tuple[str, str], list[dict]] = {}
    for asset in library.get("assets", []):
        digest = normalized_content_hash(asset.get("content_hash"))
        project_id = str(asset.get("project_id") or "").strip()
        if digest and project_id:
            grouped.setdefault((project_id, digest), []).append(asset)
    changed = 0
    for group in grouped.values():
        if len(group) < 2:
            continue
        canonical = max(group, key=duplicate_priority)
        canonical_id = str(canonical.get("id") or "")
        if not canonical_id:
            continue
        canonical_changed = (
            canonical.get("is_representative") is not True
            or canonical.get("representative_id") != canonical_id
            or canonical.get("representative_reason") != "exact-content-hash"
            or any(key in canonical for key in ("duplicate_of", "duplicate_relation", "duplicate_confidence"))
        )
        if canonical_changed:
            canonical["is_representative"] = True
            canonical["representative_id"] = canonical_id
            canonical["representative_reason"] = "exact-content-hash"
            changed += 1
        canonical.pop("duplicate_of", None)
        canonical.pop("duplicate_relation", None)
        canonical.pop("duplicate_confidence", None)
        for duplicate in group:
            if duplicate is canonical:
                continue
            duplicate_id = str(duplicate.get("id") or "")
            if not duplicate_id or not canonical_id:
                continue
            if duplicate.get("duplicate_of") != canonical_id or duplicate.get("duplicate_relation") != "exact-content-hash":
                duplicate["duplicate_of"] = canonical_id
                duplicate["representative_id"] = canonical_id
                duplicate["duplicate_relation"] = "exact-content-hash"
                duplicate["duplicate_confidence"] = 1.0
                duplicate["is_representative"] = False
                changed += 1

    near_groups: dict[tuple[str, str], list[dict]] = {}
    for asset in library.get("assets", []):
        group_id = str(asset.get("near_duplicate_group") or asset.get("similarity_group") or "").strip()
        project_id = str(asset.get("project_id") or "").strip()
        if group_id and project_id:
            near_groups.setdefault((project_id, group_id), []).append(asset)
    for group in near_groups.values():
        if len(group) < 2:
            continue
        if any(asset.get("duplicate_relation") == "exact-content-hash" for asset in group):
            continue
        confidences = []
        for asset in group:
            try:
                confidences.append(float(asset.get("near_duplicate_confidence", asset.get("duplicate_confidence", asset.get("similarity_score", 0))) or 0))
            except (TypeError, ValueError):
                confidences.append(0.0)
        confidence = min(confidences) if confidences else 0.0
        if confidence < NEAR_DUPLICATE_CONFIDENCE_THRESHOLD:
            for asset in group:
                asset.pop("duplicate_of", None)
                asset.pop("representative_id", None)
                asset["is_representative"] = False
                if asset.get("duplicate_relation") != "near-duplicate-pending":
                    asset["duplicate_relation"] = "near-duplicate-pending"
                    asset["duplicate_confidence"] = confidence
                    changed += 1
            continue
        canonical = max(group, key=duplicate_priority)
        canonical_id = str(canonical.get("id") or "")
        if not canonical_id:
            continue
        canonical_changed = (
            canonical.get("is_representative") is not True
            or canonical.get("representative_id") != canonical_id
            or canonical.get("representative_reason") != "near-duplicate-high-confidence"
            or any(key in canonical for key in ("duplicate_of", "duplicate_relation", "duplicate_confidence"))
        )
        canonical["is_representative"] = True
        canonical["representative_id"] = canonical_id
        canonical["representative_reason"] = "near-duplicate-high-confidence"
        if canonical_changed:
            changed += 1
        canonical.pop("duplicate_of", None)
        canonical.pop("duplicate_relation", None)
        canonical.pop("duplicate_confidence", None)
        for duplicate in group:
            if duplicate is canonical or not duplicate.get("id"):
                continue
            if duplicate.get("duplicate_of") != canonical_id or duplicate.get("duplicate_relation") != "near-duplicate":
                duplicate["duplicate_of"] = canonical_id
                duplicate["representative_id"] = canonical_id
                duplicate["duplicate_relation"] = "near-duplicate"
                duplicate["duplicate_confidence"] = confidence
                duplicate["is_representative"] = False
                changed += 1
    return changed


def extension_for_image(name: str, default: str = ".bin") -> str:
    suffix = Path(name).suffix.lower()
    allowed = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp"}
    return suffix if suffix in allowed else default


def dominant_colors(paths: list[Path]) -> list[str]:
    try:
        from PIL import Image
    except ImportError:
        return []
    colors: list[tuple[int, int, int]] = []
    for path in paths[:30]:
        try:
            with Image.open(path) as image:
                image = image.convert("RGBA").convert("RGB")
                image.thumbnail((80, 80))
                if hasattr(image, "get_flattened_data"):
                    pixels = list(image.get_flattened_data())
                else:
                    pixels = list(image.getdata())
                if pixels:
                    colors.append(tuple(round(sum(channel[i] for channel in pixels) / len(pixels)) for i in range(3)))
        except Exception:
            continue
    unique: list[str] = []
    for color in colors:
        value = "#%02x%02x%02x" % color
        if value not in unique:
            unique.append(value)
    return unique[:6]


def create_preview(project_id: str, slide_number: int, text: str, image_paths: list[Path]) -> str | None:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    try:
        canvas = Image.new("RGB", (960, 540), "#f4f1ec")
        draw = ImageDraw.Draw(canvas)
        draw.rectangle((28, 28, 932, 512), outline="#d9d2c8", width=2)
        title = (text or "未提取到文字").replace("\n", " ").strip()[:68]
        font = ImageFont.load_default()
        draw.text((54, 52), title or "方案页面", fill="#3b3935", font=font)
        if image_paths:
            count = min(len(image_paths), 6)
            columns = 3 if count > 2 else count
            rows = (count + columns - 1) // columns
            cell_width = 820 // max(columns, 1)
            cell_height = 380 // max(rows, 1)
            for index, path in enumerate(image_paths[:6]):
                try:
                    with Image.open(path) as image:
                        image = image.convert("RGBA").convert("RGB")
                        image.thumbnail((cell_width - 18, cell_height - 18))
                        x = 70 + (index % columns) * cell_width
                        y = 112 + (index // columns) * cell_height
                        left = x + (cell_width - image.width) // 2
                        top = y + (cell_height - image.height) // 2
                        canvas.paste(image, (left, top))
                except Exception:
                    continue
        filename = f"{project_id}_slide_{slide_number}.jpg"
        canvas.save(PREVIEWS_DIR / filename, quality=86)
        return filename
    except Exception:
        return None


def template_shape_layout(
    shape,
    canvas_width: int,
    canvas_height: int,
    image_slot: int | None = None,
    shape_path: tuple[int, ...] = (),
    layer_index: int = 0,
    layer_path: tuple[int, ...] = (),
    absolute_box: tuple[float, float, float, float] | None = None,
) -> dict:
    """Keep geometry and text roles for template learning without storing image pixels."""
    width = max(float(canvas_width or 1), 1.0)
    height = max(float(canvas_height or 1), 1.0)
    shape_left, shape_top, shape_width, shape_height = absolute_box or (
        float(getattr(shape, "left", 0) or 0),
        float(getattr(shape, "top", 0) or 0),
        float(getattr(shape, "width", 0) or 0),
        float(getattr(shape, "height", 0) or 0),
    )
    record = {
        "kind": "image" if image_slot is not None else ("text" if getattr(shape, "has_text_frame", False) else "shape"),
        "left": round(shape_left / width, 6),
        "top": round(shape_top / height, 6),
        "width": round(shape_width / width, 6),
        "height": round(shape_height / height, 6),
        "aspect_ratio": round(shape_width / max(shape_height, 1.0), 6),
        "shape_id": int(getattr(shape, "shape_id", 0) or 0),
        "shape_name": str(getattr(shape, "name", "") or "")[:120],
        "shape_path": list(shape_path),
        "layer_index": int(layer_index),
        "layer_path": list(layer_path),
        "rotation": round(float(getattr(shape, "rotation", 0) or 0), 3),
    }
    if image_slot is not None:
        record["slot"] = image_slot
    elif getattr(shape, "has_text_frame", False):
        record["text_sample"] = str(getattr(shape, "text", "") or "").strip()[:160]
    return record


def template_box_intersects_canvas(
    box: tuple[float, float, float, float],
    canvas_width: float,
    canvas_height: float,
) -> bool:
    left, top, width, height = box
    right = left + max(0.0, width)
    bottom = top + max(0.0, height)
    return right > 0 and bottom > 0 and left < float(canvas_width) and top < float(canvas_height)


def apply_template_transform(box: tuple[float, float, float, float], transform: dict) -> tuple[int, int, int, int]:
    left, top, width, height = box
    return (
        round(float(transform.get("offset_x", 0)) + left * float(transform.get("scale_x", 1))),
        round(float(transform.get("offset_y", 0)) + top * float(transform.get("scale_y", 1))),
        round(width * float(transform.get("scale_x", 1))),
        round(height * float(transform.get("scale_y", 1))),
    )


def iter_template_shapes(
    shapes,
    slide_number: int,
    parent_path: tuple[int, ...] = (),
    layer_path: tuple[int, ...] = (),
    parent_group_id: str = "",
    transform: dict | None = None,
):
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    transform = transform or {"offset_x": 0, "offset_y": 0, "scale_x": 1, "scale_y": 1}
    for layer_index, shape in enumerate(shapes):
        shape_id = int(getattr(shape, "shape_id", 0) or 0)
        shape_path = parent_path + (shape_id,)
        current_layer_path = layer_path + (layer_index,)
        absolute_box = apply_template_transform(
            (
                float(getattr(shape, "left", 0) or 0),
                float(getattr(shape, "top", 0) or 0),
                float(getattr(shape, "width", 0) or 0),
                float(getattr(shape, "height", 0) or 0),
            ),
            transform,
        )
        if shape.shape_type != MSO_SHAPE_TYPE.GROUP:
            yield shape, shape_path, current_layer_path, None, absolute_box
            continue
        group_id = f"{parent_group_id}-group-{shape_id}" if parent_group_id else f"slide-{slide_number}-group-{shape_id}"
        xfrm = shape._element.grpSpPr.xfrm
        child_scale_x = absolute_box[2] / max(float(xfrm.chExt.cx), 1.0)
        child_scale_y = absolute_box[3] / max(float(xfrm.chExt.cy), 1.0)
        child_transform = {
            "offset_x": absolute_box[0] - float(xfrm.chOff.x) * child_scale_x,
            "offset_y": absolute_box[1] - float(xfrm.chOff.y) * child_scale_y,
            "scale_x": child_scale_x,
            "scale_y": child_scale_y,
        }
        picture_index = 0
        for child, child_path, child_layer_path, nested_group_key, child_box in iter_template_shapes(
            shape.shapes,
            slide_number,
            shape_path,
            current_layer_path,
            group_id,
            child_transform,
        ):
            member_key = nested_group_key
            if child.shape_type == MSO_SHAPE_TYPE.PICTURE and not member_key:
                picture_index += 1
                member_key = f"{group_id}:member-{picture_index}"
            yield child, child_path, child_layer_path, member_key, child_box


def template_asset_for_shape(
    shape,
    slide_number: int,
    assets: list[dict],
    group_member_key: str | None = None,
    slot_area: float | None = None,
) -> dict | None:
    shape_key = f"slide-{slide_number}-shape-{int(getattr(shape, 'shape_id', 0) or 0)}"
    normalized_slot_area = float(slot_area or getattr(shape, "template_slot_area", 0) or 0)
    blob_hash = ""
    try:
        blob_hash = hashlib.sha256(shape.image.blob).hexdigest()
    except Exception:
        pass
    candidates = [asset for asset in assets if slide_number in asset_source_pages(asset)]
    if group_member_key:
        candidates = [
            asset
            for asset in candidates
            if int(asset.get("group_member_count", 0) or 0) <= 1
        ]

    def best(matches):
        values = list(matches)
        if not values:
            return None
        return max(values, key=lambda asset: (
            int(not asset.get("excluded")),
            int(str(asset.get("category") or "待确认") != "待确认"),
            duplicate_priority(asset),
        ))

    if group_member_key:
        match = best(asset for asset in candidates if str(asset.get("group_member_key") or "") == group_member_key)
        if match is not None:
            return match
        group_id = group_member_key.split(":member-", 1)[0]
        match = best(
            asset
            for asset in candidates
            if str(asset.get("group_id") or "") == group_id
            and asset.get("is_composite")
            and int(asset.get("group_member_count", 0) or 0) == 1
        )
        if match is not None:
            return match
        deduplicated_single_member = [
            asset
            for asset in candidates
            if asset.get("is_composite")
            and int(asset.get("group_member_count", 0) or 0) == 1
            and int(asset.get("source_page", 0) or 0) != slide_number
            and normalized_slot_area > 0
            and 0.75 <= float(asset.get("slide_area", 0) or 0) / normalized_slot_area <= 1.35
        ]
        if len(deduplicated_single_member) == 1:
            return best(deduplicated_single_member)
    match = best(asset for asset in candidates if str(asset.get("source_shape_key") or "") == shape_key)
    if match is not None:
        return match
    if blob_hash:
        return best(asset for asset in candidates if str(asset.get("content_hash") or "") == blob_hash)
    return None


def infer_template_slot_role(record: dict, asset: dict | None) -> dict:
    asset = asset or {}
    area = max(0.0, float(record.get("width", 0) or 0)) * max(0.0, float(record.get("height", 0) or 0))
    is_lowest_large_image = int(record.get("layer_index", 0) or 0) == 0 and area >= 0.45
    if is_lowest_large_image:
        return {
            "required_category": "方案背景/氛围",
            "required_subcategory": "页面背景/氛围图",
            "required_object_type": "场景底图",
            "required_page_types": list(asset.get("page_types") or []),
            "placement_mode": "cover",
        }
    category = str(asset.get("category") or "待确认")
    return {
        "required_category": category,
        "required_subcategory": str(asset.get("subcategory") or "其他"),
        "required_object_type": str(asset.get("object_type") or ""),
        "required_page_types": list(asset.get("page_types") or []),
        "placement_mode": "cover" if canonical_category(category) == "方案背景/氛围" else "contain",
    }


def render_pptx_slides(path: Path, project_id: str, slide_count: int) -> dict[int, str]:
    """Render original PowerPoint pages through installed PowerPoint when available."""
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    powerpoint = Path(r"C:\Program Files\office2016\Office16\POWERPNT.EXE")
    if not powershell or not powerpoint.exists() or slide_count <= 0:
        return {}
    render_width = 1600
    render_height = 900
    try:
        from pptx import Presentation

        source_presentation = Presentation(str(path))
        render_height = max(1, round(render_width * source_presentation.slide_height / source_presentation.slide_width))
    except Exception:
        pass
    script = f"""
$ppt = New-Object -ComObject PowerPoint.Application
$ppt.Visible = $false
$presentation = $ppt.Presentations.Open($env:MUR_PPTX_SOURCE, $true, $true, $false)
for ($index = 1; $index -le $presentation.Slides.Count; $index++) {{
  $target = Join-Path $env:MUR_PREVIEW_DIR ('{project_id}_slide_' + $index + '.png')
  $presentation.Slides.Item($index).Export($target, 'PNG', {render_width}, {render_height})
}}
$presentation.Close()
$ppt.Quit()
"""
    try:
        environment = os.environ.copy()
        environment["MUR_PPTX_SOURCE"] = str(path.resolve())
        environment["MUR_PREVIEW_DIR"] = str(PREVIEWS_DIR.resolve())
        subprocess.run(
            [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=240,
            env=environment,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {}
    rendered: dict[int, str] = {}
    for number in range(1, slide_count + 1):
        filename = f"{project_id}_slide_{number}.png"
        if (PREVIEWS_DIR / filename).exists():
            rendered[number] = filename
    return rendered


def render_pptx_shapes(path: Path, project_id: str, requests: list[tuple[int, int]]) -> dict[tuple[int, int], Path]:
    """Export individual PowerPoint shapes so overlapping page elements are not included."""
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    powerpoint = Path(r"C:\Program Files\office2016\Office16\POWERPNT.EXE")
    if not powershell or not powerpoint.exists() or not requests:
        return {}
    request_rows = []
    for slide_number, shape_id in sorted(set(requests)):
        target = CODEX_TEMP_DIR / f"{project_id}_shape_{slide_number}_{shape_id}.png"
        request_rows.append({"slide": slide_number, "shape_id": shape_id, "path": str(target)})
    script = r"""
$requests = $env:MUR_SHAPE_REQUESTS | ConvertFrom-Json
$ppt = New-Object -ComObject PowerPoint.Application
$presentation = $ppt.Presentations.Open($env:MUR_PPTX_SOURCE, $true, $true, $false)
foreach ($request in $requests) {
  $slide = $presentation.Slides.Item([int]$request.slide)
  for ($index = 1; $index -le $slide.Shapes.Count; $index++) {
    $shape = $slide.Shapes.Item($index)
    if ($shape.Id -eq [int]$request.shape_id) {
      $shape.Export([string]$request.path, 2)
      break
    }
  }
}
$presentation.Close()
$ppt.Quit()
"""
    try:
        environment = os.environ.copy()
        environment["MUR_PPTX_SOURCE"] = str(path.resolve())
        environment["MUR_SHAPE_REQUESTS"] = json.dumps(request_rows, ensure_ascii=False)
        subprocess.run(
            [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=240,
            env=environment,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {}
    return {
        (int(row["slide"]), int(row["shape_id"])): Path(row["path"])
        for row in request_rows
        if Path(row["path"]).exists()
    }


def iter_pptx_shapes(shapes, slide_index: int, parent_path: tuple[int, ...] = (), inherited_context: dict | None = None):
    """Walk nested PowerPoint groups while retaining each picture's group identity."""
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    inherited_context = inherited_context or {}
    for shape in shapes:
        if shape.shape_type != MSO_SHAPE_TYPE.GROUP:
            yield shape, inherited_context
            continue
        group_path = parent_path + (int(getattr(shape, "shape_id", 0) or 0),)
        group_id = f"slide-{slide_index}-group-{'-'.join(str(value) for value in group_path)}"
        group_name = str(getattr(shape, "name", "组合") or "组合")[:120]
        direct_pictures = [child for child in shape.shapes if child.shape_type == MSO_SHAPE_TYPE.PICTURE]
        group_context = {
            "group_id": group_id,
            "group_name": group_name,
            "group_member_count": len(direct_pictures),
        }
        member_index = 0
        for child in shape.shapes:
            if child.shape_type == MSO_SHAPE_TYPE.PICTURE:
                child_context = dict(group_context)
                child_context["group_member_index"] = member_index
                child_context["group_member_key"] = f"{group_id}:member-{member_index}"
                member_index += 1
                yield child, child_context
            elif child.shape_type == MSO_SHAPE_TYPE.GROUP:
                yield from iter_pptx_shapes((child,), slide_index, group_path, group_context)
            else:
                yield child, group_context


def save_pptx_picture_asset(shape, path: Path, project_id: str, style: str, slide_index: int, context: dict, canvas_width: int, canvas_height: int) -> tuple[dict, Path]:
    from PIL import Image

    image_blob = shape.image.blob
    grouped = bool(context.get("group_id"))
    asset_id = uuid.uuid4().hex
    destination = ASSETS_DIR / f"{asset_id}.png" if grouped else ASSETS_DIR / f"{asset_id}{extension_for_image(shape.image.ext, '.png')}"
    if grouped:
        with Image.open(io.BytesIO(image_blob)) as source:
            source.convert("RGBA").save(destination, format="PNG", optimize=True)
        stored_blob = destination.read_bytes()
    else:
        destination.write_bytes(image_blob)
        stored_blob = image_blob
    slide_area = (shape.width * shape.height) / max(1, canvas_width * canvas_height)
    left = shape.left / max(1, canvas_width)
    top = shape.top / max(1, canvas_height)
    right = (shape.left + shape.width) / max(1, canvas_width)
    bottom = (shape.top + shape.height) / max(1, canvas_height)
    asset = {
        "id": asset_id,
        "project_id": project_id,
        "filename": destination.name,
        "url": f"/media/assets/{destination.name}",
        "source_page": slide_index,
        "source_name": path.name,
        "style": style,
        "category": "待确认",
        "category_confidence": 0,
        "classification_source": "stored-group" if grouped else "stored",
        "excluded": False,
        "manual_target": False,
        "content_hash": hashlib.sha256(stored_blob).hexdigest(),
        "perceptual_hash": compute_dhash(destination),
        "slide_area": round(slide_area, 6),
        "near_edge": left < 0.08 or top < 0.08 or right > 0.92 or bottom > 0.92,
        "off_canvas": right <= 0.01 or left >= 0.99 or bottom <= 0.01 or top >= 0.99,
        "tags": [],
    }
    if grouped:
        asset.update({
            "grouped_asset": True,
            "group_id": context.get("group_id"),
            "group_name": context.get("group_name"),
            "group_member_index": int(context.get("group_member_index", 0)),
            "group_member_count": int(context.get("group_member_count", 0)),
            "group_member_key": context.get("group_member_key"),
        })
    return asset, destination


def count_picture_shapes(shape) -> int:
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
        return 1
    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        return sum(count_picture_shapes(child) for child in shape.shapes)
    return 0


def shape_has_embedded_image(shape) -> bool:
    try:
        return bool(shape._element.xpath(".//a:blip"))
    except Exception:
        return False


def save_pptx_filled_shape_asset(shape, preview_path: Path | None, path: Path, project_id: str, style: str, slide_index: int, canvas_width: int, canvas_height: int, shape_export_path: Path | None = None) -> tuple[dict, Path] | None:
    from PIL import Image
    from pptx.oxml.ns import qn

    if not shape_has_embedded_image(shape):
        return None
    asset_id = uuid.uuid4().hex
    destination = ASSETS_DIR / f"{asset_id}.png"
    try:
        if shape_export_path is not None and shape_export_path.exists():
            shutil.copyfile(shape_export_path, destination)
        elif preview_path is not None and preview_path.exists():
            with Image.open(preview_path) as source:
                left = max(0, round(shape.left / max(1, canvas_width) * source.width))
                top = max(0, round(shape.top / max(1, canvas_height) * source.height))
                right = min(source.width, max(left + 1, round((shape.left + shape.width) / max(1, canvas_width) * source.width)))
                bottom = min(source.height, max(top + 1, round((shape.top + shape.height) / max(1, canvas_height) * source.height)))
                source.convert("RGBA").crop((left, top, right, bottom)).save(destination, format="PNG", optimize=True)
        else:
            blip = shape._element.xpath(".//a:blip")[0]
            relationship_id = blip.get(qn("r:embed"))
            related_part = shape.part.related_part(relationship_id)
            with Image.open(io.BytesIO(related_part.blob)) as source:
                source.convert("RGBA").save(destination, format="PNG", optimize=True)
    except Exception:
        destination.unlink(missing_ok=True)
        return None
    stored_blob = destination.read_bytes()
    left = shape.left / max(1, canvas_width)
    top = shape.top / max(1, canvas_height)
    right = (shape.left + shape.width) / max(1, canvas_width)
    bottom = (shape.top + shape.height) / max(1, canvas_height)
    asset = {
        "id": asset_id,
        "project_id": project_id,
        "filename": destination.name,
        "url": f"/media/assets/{destination.name}",
        "source_page": slide_index,
        "source_name": path.name,
        "style": style,
        "category": "待确认",
        "category_confidence": 0,
        "classification_source": "stored-shape",
        "excluded": False,
        "manual_target": False,
        "content_hash": hashlib.sha256(stored_blob).hexdigest(),
        "slide_area": round((shape.width * shape.height) / max(1, canvas_width * canvas_height), 6),
        "near_edge": left < 0.08 or top < 0.08 or right > 0.92 or bottom > 0.92,
        "tags": [],
        "filled_shape_asset": True,
        "source_shape_key": f"slide-{slide_index}-shape-{int(getattr(shape, 'shape_id', 0) or 0)}",
        "source_shape_name": str(getattr(shape, "name", "装饰图片") or "装饰图片")[:120],
    }
    if getattr(shape, "has_text_frame", False) and str(getattr(shape, "text", "") or "").strip():
        asset["content_kind"] = "text-overlay"
    return asset, destination


def save_pptx_group_asset(group, preview_path: Path | None, path: Path, project_id: str, style: str, slide_index: int, canvas_width: int, canvas_height: int, shape_export_path: Path | None = None) -> tuple[dict, Path] | None:
    from PIL import Image
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    member_count = count_picture_shapes(group)
    if member_count < 1:
        return None
    asset_id = uuid.uuid4().hex
    destination = ASSETS_DIR / f"{asset_id}.png"
    try:
        if shape_export_path is not None and shape_export_path.exists():
            shutil.copyfile(shape_export_path, destination)
        elif preview_path is not None and preview_path.exists():
            with Image.open(preview_path) as source:
                left = max(0, round(group.left / max(1, canvas_width) * source.width))
                top = max(0, round(group.top / max(1, canvas_height) * source.height))
                right = min(source.width, max(left + 1, round((group.left + group.width) / max(1, canvas_width) * source.width)))
                bottom = min(source.height, max(top + 1, round((group.top + group.height) / max(1, canvas_height) * source.height)))
                source.convert("RGBA").crop((left, top, right, bottom)).save(destination, format="PNG", optimize=True)
        else:
            canvas = Image.new("RGBA", (max(1, int(group.width)), max(1, int(group.height))), "white")
            for shape, _ in iter_pptx_shapes(group.shapes, slide_index):
                if getattr(shape, "shape_type", None) != MSO_SHAPE_TYPE.PICTURE:
                    continue
                with Image.open(io.BytesIO(shape.image.blob)) as image:
                    image = image.convert("RGBA")
                    left = max(0, int(shape.left - group.left))
                    top = max(0, int(shape.top - group.top))
                    canvas.alpha_composite(image.resize((max(1, int(shape.width)), max(1, int(shape.height)))), (left, top))
            canvas.save(destination, format="PNG", optimize=True)
    except Exception:
        destination.unlink(missing_ok=True)
        return None
    stored_blob = destination.read_bytes()
    left = group.left / max(1, canvas_width)
    top = group.top / max(1, canvas_height)
    right = (group.left + group.width) / max(1, canvas_width)
    bottom = (group.top + group.height) / max(1, canvas_height)
    asset = {
        "id": asset_id,
        "project_id": project_id,
        "filename": destination.name,
        "url": f"/media/assets/{destination.name}",
        "source_page": slide_index,
        "source_name": path.name,
        "style": style,
        "category": "待确认",
        "category_confidence": 0,
        "classification_source": "stored-group",
        "excluded": False,
        "manual_target": False,
        "content_hash": hashlib.sha256(stored_blob).hexdigest(),
        "slide_area": round((group.width * group.height) / max(1, canvas_width * canvas_height), 6),
        "near_edge": left < 0.08 or top < 0.08 or right > 0.92 or bottom > 0.92,
        "tags": [],
        "grouped_asset": True,
        "is_composite": True,
        "group_id": f"slide-{slide_index}-group-{int(getattr(group, 'shape_id', 0) or 0)}",
        "group_name": str(getattr(group, "name", "组合") or "组合")[:120],
        "group_member_count": member_count,
    }
    return asset, destination


def extract_group_assets(path: Path, project_id: str, style: str, slide_number: int | None = None, target_group_id: str | None = None) -> list[dict]:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    presentation = Presentation(str(path))
    extracted: list[dict] = []
    slide_numbers = [slide_number] if slide_number is not None else list(range(1, len(presentation.slides) + 1))
    for number in slide_numbers:
        if number < 1 or number > len(presentation.slides):
            continue
        slide = presentation.slides[number - 1]
        for shape, context in iter_pptx_shapes(slide.shapes, number):
            if shape.shape_type != MSO_SHAPE_TYPE.PICTURE or not context.get("group_id"):
                continue
            if target_group_id:
                if not (context.get("group_id") == target_group_id or str(context.get("group_id")).startswith(f"{target_group_id}-")):
                    continue
            elif int(context.get("group_member_count", 0)) < 2:
                continue
            asset, _ = save_pptx_picture_asset(shape, path, project_id, style, number, context, presentation.slide_width, presentation.slide_height)
            extracted.append(asset)
    return extracted


def extract_composite_group_assets(path: Path, project_id: str, style: str) -> list[dict]:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    presentation = Presentation(str(path))
    previews = render_pptx_slides(path, project_id, len(presentation.slides))
    shape_requests = [
        (number, int(getattr(shape, "shape_id", 0) or 0))
        for number, slide in enumerate(presentation.slides, start=1)
        for shape in slide.shapes
        if (shape.shape_type == MSO_SHAPE_TYPE.GROUP and count_picture_shapes(shape) >= 1)
        or (shape.shape_type != MSO_SHAPE_TYPE.PICTURE and shape.shape_type != MSO_SHAPE_TYPE.GROUP and shape_has_embedded_image(shape))
    ]
    shape_exports = render_pptx_shapes(path, project_id, shape_requests)
    extracted: list[dict] = []
    for number, slide in enumerate(presentation.slides, start=1):
        preview_filename = previews.get(number)
        preview_path = PREVIEWS_DIR / preview_filename if preview_filename else None
        for shape in slide.shapes:
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                result = save_pptx_group_asset(
                    shape,
                    preview_path,
                    path,
                    project_id,
                    style,
                    number,
                    presentation.slide_width,
                    presentation.slide_height,
                    shape_exports.get((number, int(getattr(shape, "shape_id", 0) or 0))),
                )
            elif shape.shape_type != MSO_SHAPE_TYPE.PICTURE and shape_has_embedded_image(shape):
                result = save_pptx_filled_shape_asset(
                    shape,
                    preview_path,
                    path,
                    project_id,
                    style,
                    number,
                    presentation.slide_width,
                    presentation.slide_height,
                    shape_exports.get((number, int(getattr(shape, "shape_id", 0) or 0))),
                )
            else:
                result = None
            if result:
                extracted.append(result[0])
    for exported in shape_exports.values():
        exported.unlink(missing_ok=True)
    return extracted


def extract_pptx(path: Path, project_id: str, style: str) -> tuple[list[dict], list[dict], list[str], list[str], int]:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    presentation = Presentation(str(path))
    slides: list[dict] = []
    assets: list[dict] = []
    asset_paths: list[Path] = []
    fonts: list[str] = []
    original_previews = render_pptx_slides(path, project_id, len(presentation.slides))
    shape_requests = [
        (number, int(getattr(shape, "shape_id", 0) or 0))
        for number, slide in enumerate(presentation.slides, start=1)
        for shape in slide.shapes
        if (shape.shape_type == MSO_SHAPE_TYPE.GROUP and count_picture_shapes(shape) >= 1)
        or (shape.shape_type != MSO_SHAPE_TYPE.PICTURE and shape.shape_type != MSO_SHAPE_TYPE.GROUP and shape_has_embedded_image(shape))
    ]
    shape_exports = render_pptx_shapes(path, project_id, shape_requests)

    def collect_text(shape) -> None:
        if getattr(shape, "has_text_frame", False):
            value = shape.text.strip()
            if value:
                texts.append(value)
            for paragraph in shape.text_frame.paragraphs:
                for run in paragraph.runs:
                    name = run.font.name
                    if name and name not in fonts:
                        fonts.append(name)
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            for child in shape.shapes:
                collect_text(child)

    for slide_index, slide in enumerate(presentation.slides, start=1):
        texts: list[str] = []
        slide_images: list[Path] = []
        layout_elements: list[dict] = []
        preview_filename = original_previews.get(slide_index)
        preview_path = PREVIEWS_DIR / preview_filename if preview_filename else None
        for shape in slide.shapes:
            is_picture = shape.shape_type == MSO_SHAPE_TYPE.PICTURE
            is_group = shape.shape_type == MSO_SHAPE_TYPE.GROUP
            is_filled_shape = not is_picture and not is_group and shape_has_embedded_image(shape)
            layout_elements.append(template_shape_layout(
                shape,
                presentation.slide_width,
                presentation.slide_height,
                len(slide_images) if is_picture or (is_group and count_picture_shapes(shape) >= 1) or is_filled_shape else None,
            ))
            collect_text(shape)
            if is_group:
                try:
                    group_result = save_pptx_group_asset(
                        shape,
                        preview_path,
                        path,
                        project_id,
                        style,
                        slide_index,
                        presentation.slide_width,
                        presentation.slide_height,
                        shape_exports.get((slide_index, int(getattr(shape, "shape_id", 0) or 0))),
                    )
                    if group_result:
                        asset, destination = group_result
                        assets.append(asset)
                        asset_paths.append(destination)
                        slide_images.append(destination)
                except Exception:
                    pass
            elif is_picture:
                try:
                    asset, destination = save_pptx_picture_asset(
                        shape,
                        path,
                        project_id,
                        style,
                        slide_index,
                        {},
                        presentation.slide_width,
                        presentation.slide_height,
                    )
                    assets.append(asset)
                    asset_paths.append(destination)
                    slide_images.append(destination)
                except Exception:
                    continue
            elif is_filled_shape:
                try:
                    filled_result = save_pptx_filled_shape_asset(
                        shape,
                        preview_path,
                        path,
                        project_id,
                        style,
                        slide_index,
                        presentation.slide_width,
                        presentation.slide_height,
                        shape_exports.get((slide_index, int(getattr(shape, "shape_id", 0) or 0))),
                    )
                    if filled_result:
                        asset, destination = filled_result
                        assets.append(asset)
                        asset_paths.append(destination)
                        slide_images.append(destination)
                except Exception:
                    continue
        text = "\n".join(texts)
        classification = classify_slide(text, len(slide_images))
        excluded_image_count = apply_slide_asset_policy(assets, slide_index, slide_images, classification)
        preview = create_preview(project_id, slide_index, text, slide_images)
        slides.append({
            "number": slide_index,
            "text": text[:3000],
            "image_count": len(slide_images),
            "excluded_image_count": excluded_image_count,
            "classification": classification,
            "preview_url": f"/media/previews/{preview}" if preview else None,
            "template_layout": {
                "canvas": {"width": int(presentation.slide_width), "height": int(presentation.slide_height)},
                "elements": layout_elements,
            },
        })
    for slide in slides:
        filename = original_previews.get(int(slide.get("number", 0)))
        if filename:
            slide["preview_url"] = f"/media/previews/{filename}"
            slide["preview_kind"] = "original"
        else:
            slide["preview_kind"] = "approximate"
    excluded_logo_count = remove_repeated_logos(assets)
    quarantine_junk_assets(assets, ASSETS_DIR)
    for exported in shape_exports.values():
        exported.unlink(missing_ok=True)
    return slides, assets, fonts, dominant_colors(asset_paths), excluded_logo_count


def extract_pdf(path: Path, project_id: str, style: str) -> tuple[list[dict], list[dict], list[str], list[str], int]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    slides: list[dict] = []
    assets: list[dict] = []
    asset_paths: list[Path] = []
    renderer = None
    try:
        import pypdfium2
        renderer = pypdfium2.PdfDocument(str(path))
    except Exception:
        renderer = None

    for slide_index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        slide_images: list[Path] = []
        layout_elements: list[dict] = [{"kind": "text", "left": 0, "top": 0, "width": 1, "height": 1, "text_sample": text[:160]}]
        try:
            page_width = float(page.mediabox.width)
            page_height = float(page.mediabox.height)
        except Exception:
            page_width, page_height = 1.0, 1.0
        try:
            for image_slot, image in enumerate(page.images):
                asset_id = uuid.uuid4().hex
                extension = extension_for_image(image.name, ".png")
                filename = f"{asset_id}{extension}"
                destination = ASSETS_DIR / filename
                destination.write_bytes(image.data)
                assets.append({
                    "id": asset_id,
                    "project_id": project_id,
                    "filename": filename,
                    "url": f"/media/assets/{filename}",
                    "source_page": slide_index,
                    "source_name": path.name,
                    "style": style,
                    "category": "待确认",
                    "category_confidence": 0,
                    "classification_source": "stored",
                    "excluded": False,
                    "manual_target": False,
                    "content_hash": hashlib.sha256(image.data).hexdigest(),
                    "perceptual_hash": compute_dhash(destination),
                    "tags": [],
                })
                asset_paths.append(destination)
                slide_images.append(destination)
                layout_elements.append({"kind": "image", "slot": image_slot, "left": 0, "top": 0, "width": 1, "height": 1})
        except Exception:
            pass
        preview_filename = None
        rendered_original = False
        if renderer is not None:
            try:
                rendered = renderer[slide_index - 1].render(scale=1.2).to_pil()
                preview_filename = f"{project_id}_slide_{slide_index}.jpg"
                rendered.convert("RGB").save(PREVIEWS_DIR / preview_filename, quality=86)
                rendered_original = True
            except Exception:
                preview_filename = None
        if not preview_filename:
            preview_filename = create_preview(project_id, slide_index, text, slide_images)
        classification = classify_slide(text, len(slide_images))
        excluded_image_count = apply_slide_asset_policy(assets, slide_index, slide_images, classification)
        slides.append({
            "number": slide_index,
            "text": text[:3000],
            "image_count": len(slide_images),
            "excluded_image_count": excluded_image_count,
            "classification": classification,
            "preview_url": f"/media/previews/{preview_filename}" if preview_filename else None,
            "preview_kind": "original" if rendered_original else "approximate",
            "template_layout": {
                "canvas": {"width": page_width, "height": page_height},
                "elements": layout_elements,
            },
        })
    if renderer is not None:
        try:
            renderer.close()
        except Exception:
            pass
    excluded_logo_count = remove_repeated_logos(assets)
    quarantine_junk_assets(assets, ASSETS_DIR)
    return slides, assets, [], dominant_colors(asset_paths), excluded_logo_count


def process_file(path: Path, project_id: str, style: str) -> dict:
    suffix = path.suffix.lower()
    if suffix in {".pptx", ".pptm"}:
        slides, assets, fonts, colors, excluded_logo_count = extract_pptx(path, project_id, style)
    elif suffix == ".pdf":
        slides, assets, fonts, colors, excluded_logo_count = extract_pdf(path, project_id, style)
    else:
        raise ValueError("第一版支持 .pptx、.pptm 和 .pdf 文件")
    template_profile = {
        "version": 1,
        "source": suffix.lstrip(".") or "unknown",
        "slide_count": len(slides),
        "slides": [
            {
                "number": slide.get("number"),
                "layout": slide.get("template_layout") or {"canvas": {"width": 1, "height": 1}, "elements": []},
            }
            for slide in slides
        ],
    }
    return {
        "slides": slides,
        "assets": assets,
        "excluded_logo_count": excluded_logo_count,
        "style_profile": {
            "style": style,
            "fonts": fonts[:12],
            "colors": colors,
            "note": "方案已储存；请在方案储存页选择学习模板或保存图片并分类。",
        },
        "template_profile": template_profile,
    }


MAX_UPLOAD_BYTES = 400 * 1024 * 1024


def validate_upload_size(content_length: int) -> None:
    if int(content_length or 0) > MAX_UPLOAD_BYTES:
        raise ValueError("单个文件不能超过 400 MB")


def cleanup_upload_artifacts(paths: list[Path] | tuple[Path, ...]) -> None:
    for path in paths:
        try:
            Path(path).unlink(missing_ok=True)
        except OSError:
            pass


def normalized_storage_mode(project: dict, project_assets: list[dict] | None = None) -> str:
    mode = str(project.get("storage_mode") or "").strip().lower()
    if mode in {"pending", "assets", "template"}:
        return mode
    if project_assets is not None and not project_assets:
        return "template"
    return "assets"


def build_template_profile(project: dict) -> dict:
    existing = project.get("template_profile")
    if isinstance(existing, dict) and isinstance(existing.get("slides"), list):
        for slide in existing.get("slides", []):
            if not isinstance(slide, dict) or not isinstance(slide.get("layout"), dict):
                continue
            layout = slide["layout"]
            if not isinstance(layout.get("perspective"), dict):
                layout["perspective"] = derive_template_perspective_metadata(layout)
        return existing
    profile = {
        "version": 1,
        "source": Path(str(project.get("source_url", ""))).suffix.lstrip(".") or "unknown",
        "slide_count": len(project.get("slides", [])),
        "slides": [
            {
                "number": slide.get("number"),
                "layout": slide.get("template_layout") or {"canvas": {"width": 1, "height": 1}, "elements": []},
            }
            for slide in project.get("slides", [])
        ],
    }
    for slide in profile["slides"]:
        slide["layout"]["perspective"] = derive_template_perspective_metadata(slide["layout"])
    return profile


def extract_template_profile(path: Path, slide_numbers: list[int] | set[int] | tuple[int, ...] | None = None, assets: list[dict] | None = None) -> dict:
    suffix = path.suffix.lower()
    profiles: list[dict] = []
    selected_numbers = {int(number) for number in slide_numbers or [] if str(number).isdigit()}
    assets = list(assets or [])
    if suffix in {".pptx", ".pptm"}:
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE

        presentation = Presentation(str(path))
        for slide_number, slide in enumerate(presentation.slides, start=1):
            if selected_numbers and slide_number not in selected_numbers:
                continue
            elements: list[dict] = []
            image_slot = 0
            for shape, shape_path, layer_path, group_member_key, absolute_box in iter_template_shapes(slide.shapes, slide_number):
                is_picture = shape.shape_type == MSO_SHAPE_TYPE.PICTURE or shape_has_embedded_image(shape)
                if is_picture and not template_box_intersects_canvas(
                    absolute_box,
                    presentation.slide_width,
                    presentation.slide_height,
                ):
                    continue
                record = template_shape_layout(
                    shape,
                    presentation.slide_width,
                    presentation.slide_height,
                    image_slot if is_picture else None,
                    shape_path,
                    layer_path[0] if layer_path else 0,
                    layer_path,
                    absolute_box,
                )
                if is_picture:
                    asset = template_asset_for_shape(
                        shape,
                        slide_number,
                        assets,
                        group_member_key,
                        slot_area=float(record.get("width", 0) or 0) * float(record.get("height", 0) or 0),
                    )
                    record["source_asset_id"] = str((asset or {}).get("id") or "")
                    record.update(infer_template_slot_role(record, asset))
                    if group_member_key:
                        record["group_member_key"] = group_member_key
                    image_slot += 1
                elements.append(record)
            layout = {
                "canvas": {"width": int(presentation.slide_width), "height": int(presentation.slide_height)},
                "elements": elements,
            }
            layout["perspective"] = derive_template_perspective_metadata(layout)
            profiles.append({"number": slide_number, "layout": layout})
        source = "pptx"
    elif suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        for slide_number, page in enumerate(reader.pages, start=1):
            if selected_numbers and slide_number not in selected_numbers:
                continue
            try:
                width = float(page.mediabox.width)
                height = float(page.mediabox.height)
            except Exception:
                width, height = 1.0, 1.0
            image_count = len(getattr(page, "images", []) or [])
            elements = [{"kind": "text", "left": 0, "top": 0, "width": 1, "height": 1}]
            canvas_aspect_ratio = round(width / height, 6) if width > 0 and height > 0 else 0.0
            elements.extend(
                {
                    "kind": "image",
                    "slot": slot,
                    "left": 0,
                    "top": 0,
                    "width": 1,
                    "height": 1,
                    "aspect_ratio": canvas_aspect_ratio,
                    "shape_path": [slot],
                    "layer_index": slot,
                    "layer_path": [slot],
                    "rotation": 0,
                }
                for slot in range(image_count)
            )
            layout = {"canvas": {"width": width, "height": height}, "elements": elements}
            layout["perspective"] = derive_template_perspective_metadata(layout)
            profiles.append({"number": slide_number, "layout": layout})
        source = "pdf"
    else:
        source = suffix.lstrip(".") or "unknown"
    return {"version": 1, "source": source, "slide_count": len(profiles), "slides": profiles}


def remove_project_assets(library: dict, project: dict) -> int:
    project_id = project.get("id")
    targets = [asset for asset in library.get("assets", []) if asset.get("project_id") == project_id]
    remaining_names = {Path(str(asset.get("filename", ""))).name for asset in library.get("assets", []) if asset.get("project_id") != project_id}
    for asset in targets:
        filename = Path(str(asset.get("filename", ""))).name
        if filename and filename not in remaining_names:
            try:
                (ASSETS_DIR / filename).unlink(missing_ok=True)
            except OSError:
                pass
    library["assets"] = [asset for asset in library.get("assets", []) if asset.get("project_id") != project_id]
    return len(targets)


def restore_project_assets(library: dict, project: dict) -> list[dict]:
    source_name = Path(str(project.get("source_url", "")).removeprefix("/media/originals/")).name
    source_path = ORIGINALS_DIR / source_name
    if not source_path.exists():
        raise ValueError("原方案文件不存在，无法重新提取图片；请重新上传方案")
    result = process_file(source_path, str(project.get("id")), str(project.get("style") or "未指定风格"))
    current_slides = {slide.get("number"): slide for slide in project.get("slides", [])}
    for slide in result["slides"]:
        previous = current_slides.get(slide.get("number"), {})
        if previous.get("manual_classification"):
            slide["classification"] = previous.get("classification", slide.get("classification"))
            slide["manual_classification"] = True
    library["assets"] = result["assets"] + [asset for asset in library.get("assets", []) if asset.get("project_id") != project.get("id")]
    project["slides"] = result["slides"]
    project["template_profile"] = result.get("template_profile", build_template_profile(project))
    project["recognition"] = {"status": "stored", "provider": None, "completed": 0, "total": len(result["assets"])}
    return result["assets"]


def normalize_project_slide_numbers(project: dict, raw_numbers: object) -> list[int]:
    valid = {int(slide.get("number")) for slide in project.get("slides", []) if slide.get("number") is not None and not slide.get("deleted")}
    if raw_numbers is None:
        return sorted(valid)
    if not isinstance(raw_numbers, list):
        raise ValueError("请选择要处理的方案页面")
    numbers = sorted({int(number) for number in raw_numbers if str(number).isdigit() and int(number) in valid})
    if not numbers:
        raise ValueError("请至少勾选一个方案页面")
    return numbers


def page_role_allows_asset_storage(slide: dict | None) -> bool:
    """Only named material pages and effect pages contribute reusable assets."""
    return page_classification_role(slide) not in {"cover", "project-info"}


def eligible_asset_page_numbers(project: dict, numbers: list[int] | None = None) -> list[int]:
    slides = [slide for slide in project.get("slides", []) if isinstance(slide, dict) and not slide.get("deleted")]
    valid = {int(slide.get("number", 0) or 0) for slide in slides if int(slide.get("number", 0) or 0) > 0}
    selected = valid if numbers is None else {int(number) for number in numbers if str(number).isdigit() and int(number) in valid}
    return sorted(
        number
        for number in selected
        if page_role_allows_asset_storage(next((slide for slide in slides if int(slide.get("number", 0) or 0) == number), None))
    )


def prune_asset_page_numbers_for_roles(project: dict) -> bool:
    current = project.get("asset_page_numbers")
    if not isinstance(current, list):
        return False
    filtered = eligible_asset_page_numbers(project, current)
    normalized_current = sorted({int(number) for number in current if str(number).isdigit()})
    if filtered == normalized_current:
        return False
    project["asset_page_numbers"] = filtered
    return True


def set_project_storage_mode(library: dict, project: dict, mode: str, slide_numbers: object = None) -> list[dict]:
    if mode not in {"assets", "template"}:
        raise ValueError("储存方式只能选择学习模板或保存图片并分类")
    project_assets = [asset for asset in library.get("assets", []) if asset.get("project_id") == project.get("id")]
    current_mode = normalized_storage_mode(project, project_assets)
    numbers = normalize_project_slide_numbers(project, slide_numbers)
    if mode == "template":
        project["template_page_numbers"] = numbers
        project["template_original_image_count"] = len(project_assets) or int(project.get("template_original_image_count", 0) or 0)
        project["template_learned"] = True
        project["template_saved"] = True
        template_profile = project.get("template_profile")
        if not isinstance(template_profile, dict):
            template_profile = build_template_profile(project)
        selected_numbers = set(numbers)
        learned_slides = [
            slide for slide in template_profile.get("slides", [])
            if isinstance(slide, dict) and int(slide.get("number", 0) or 0) in selected_numbers
        ]
        template_profile["slides"] = learned_slides
        template_profile["slide_count"] = len(learned_slides)
        project["template_profile"] = template_profile
        project["storage_mode"] = "template"
        previous_template_recognition = project.get("template_recognition") or {}
        if previous_template_recognition.get("status") != "completed":
            project["template_recognition"] = {
                "status": "ready",
                "provider": "layout",
                "completed": 0,
                "total": len(numbers),
            }
        project["recognition"] = {"status": "template", "provider": None, "completed": 0, "total": 0}
        refresh_project_counts(project, library.get("assets", []))
        return project_assets
    if current_mode == "template" and not project_assets:
        assets = restore_project_assets(library, project)
    else:
        assets = project_assets
    project["asset_page_numbers"] = eligible_asset_page_numbers(project, numbers)
    project["assets_saved"] = True
    project["storage_mode"] = "assets"
    stored_numbers = set(project["asset_page_numbers"])
    project["recognition"] = {"status": "stored", "provider": None, "completed": 0, "total": sum(1 for asset in assets if asset_source_pages(asset) & stored_numbers)}
    refresh_project_counts(project, library.get("assets", []))
    return assets


def recover_missing_assets() -> int:
    library = read_library()
    missing_by_project: dict[str, dict[str, list[dict]]] = {}
    for asset in library.get("assets", []):
        destination = ASSETS_DIR / Path(asset.get("filename", "")).name
        digest = asset.get("content_hash")
        if digest and not destination.exists():
            missing_by_project.setdefault(asset.get("project_id", ""), {}).setdefault(digest, []).append(asset)
    if not missing_by_project:
        return 0
    try:
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE
    except ImportError:
        return 0
    recovered = 0
    for project in library.get("projects", []):
        targets = missing_by_project.get(project.get("id", ""))
        if not targets:
            continue
        source_name = Path(str(project.get("source_url", "")).removeprefix("/media/originals/")).name
        source_path = ORIGINALS_DIR / source_name
        if source_path.suffix.lower() not in {".pptx", ".pptm"} or not source_path.exists():
            continue
        try:
            presentation = Presentation(str(source_path))
            for slide in presentation.slides:
                for shape in slide.shapes:
                    if shape.shape_type != MSO_SHAPE_TYPE.PICTURE:
                        continue
                    blob = shape.image.blob
                    matches = targets.get(hashlib.sha256(blob).hexdigest(), [])
                    for asset in matches:
                        destination = ASSETS_DIR / Path(asset["filename"]).name
                        if not destination.exists():
                            destination.write_bytes(blob)
                            recovered += 1
        except Exception:
            traceback.print_exc()
    return recovered


def json_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def parse_multipart(content_type: str, body: bytes) -> tuple[dict[str, str], dict[str, dict[str, bytes | str]]]:
    match = re.search(r"boundary=(?:\"([^\"]+)\"|([^;]+))", content_type, flags=re.IGNORECASE)
    if not match:
        raise ValueError("上传请求缺少 multipart 边界")
    boundary = (match.group(1) or match.group(2)).encode("utf-8")
    fields: dict[str, str] = {}
    files: dict[str, dict[str, bytes | str]] = {}
    for raw_part in body.split(b"--" + boundary):
        part = raw_part
        if part.startswith(b"--"):
            continue
        if part.startswith(b"\r\n"):
            part = part[2:]
        if part.endswith(b"\r\n"):
            part = part[:-2]
        if not part or b"\r\n\r\n" not in part:
            continue
        header_blob, data = part.split(b"\r\n\r\n", 1)
        headers = header_blob.decode("utf-8", "replace")
        disposition = re.search(r"Content-Disposition:.*?name=\"([^\"]+)\"(?:.*?filename=\"([^\"]*)\")?", headers, flags=re.IGNORECASE | re.DOTALL)
        if not disposition:
            continue
        name = disposition.group(1)
        filename = disposition.group(2)
        if filename is not None:
            files[name] = {"filename": filename, "data": data}
        else:
            fields[name] = data.decode("utf-8", "replace")
    return fields, files


def get_local_vision_status() -> dict:
    if not LOCAL_VISION_ENABLED:
        return {
            "available": False,
            "service_running": False,
            "provider": "local",
            "model": "Qwen3-VL-4B-Instruct",
            "reason": "本地视觉识别已由配置停用。",
        }
    try:
        with urlopen(f"{COMFY_VISION_URL}/health", timeout=2) as response:
            worker = json.loads(response.read().decode("utf-8"))
        if worker.get("model_available"):
            return {
                "available": True,
                "service_running": True,
                "provider": "local",
                "model": worker.get("model", "Qwen3-VL-4B-Instruct"),
                "loaded": worker.get("loaded", False),
                "loading": worker.get("loading", False),
                "quantization": worker.get("quantization", "4bit-nf4"),
                "gpu_allocated_gb": worker.get("gpu_allocated_gb", 0),
                "safety_mode": True,
                "reason": None,
            }
    except (OSError, URLError, TimeoutError, json.JSONDecodeError):
        pass
    available = COMFY_PYTHON.exists() and VISION_WORKER_SCRIPT.exists() and (LOCAL_MODEL_PATH / "config.json").exists()
    return {
        "available": available,
        "service_running": False,
        "provider": "local",
        "model": LOCAL_MODEL_PATH.name,
        "loaded": False,
        "loading": False,
        "quantization": "4bit-nf4",
        "gpu_allocated_gb": 0,
        "safety_mode": True,
        "reason": None if available else "K 盘本地模型或 ComfyUI Python 不完整。",
    }


def get_cloud_vision_status() -> dict:
    configured = {
        "dashscope": bool(os.environ.get("DASHSCOPE_API_KEY")),
        "openai": bool(os.environ.get("OPENAI_API_KEY")),
    }
    return {
        "available": True,
        "provider": "cloud",
        "configured": configured,
        "providers": [
            {"id": "dashscope", "name": "阿里云百炼", "model": CLOUD_MODELS["dashscope"]},
            {"id": "openai", "name": "OpenAI", "model": CLOUD_MODELS["openai"]},
        ],
        "reason": None,
    }


def get_recognition_status() -> dict:
    with VISION_LOCK:
        jobs = [
            public_job_payload(job)
            for job in VISION_JOBS.values()
            if job.get("status") in {"queued", "running", "paused"}
        ]
    return {"local": get_local_vision_status(), "cloud": get_cloud_vision_status(), "jobs": jobs}


def get_vision_status() -> dict:
    return get_local_vision_status()


def ensure_local_worker() -> dict:
    global LOCAL_WORKER_PROCESS
    status = get_local_vision_status()
    if status.get("service_running"):
        return status
    if not status.get("available"):
        raise RuntimeError(status.get("reason") or "本地视觉模型不可用")
    with LOCAL_WORKER_LOCK:
        status = get_local_vision_status()
        if status.get("service_running"):
            return status
        output = open(DATA_DIR / "vision.log", "ab")
        errors = open(DATA_DIR / "vision-error.log", "ab")
        try:
            LOCAL_WORKER_PROCESS = subprocess.Popen(
                [str(COMFY_PYTHON), str(VISION_WORKER_SCRIPT)],
                cwd=str(BASE_DIR),
                stdout=output,
                stderr=errors,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        finally:
            output.close()
            errors.close()
        for _ in range(40):
            time.sleep(0.5)
            status = get_local_vision_status()
            if status.get("service_running"):
                return status
            if LOCAL_WORKER_PROCESS.poll() is not None:
                break
    raise RuntimeError("本地视觉服务启动失败，请查看 workspace_data/vision-error.log")


def stop_local_worker() -> None:
    global LOCAL_WORKER_PROCESS
    try:
        request = Request(f"{COMFY_VISION_URL}/shutdown", data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=5):
            pass
    except (OSError, URLError, TimeoutError):
        pass
    process = LOCAL_WORKER_PROCESS
    if process is not None:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
        LOCAL_WORKER_PROCESS = None


def encode_image_for_vision(path: Path) -> str:
    from PIL import Image

    with Image.open(path) as source:
        rgba = source.convert("RGBA")
        canvas = Image.new("RGBA", rgba.size, "white")
        canvas.alpha_composite(rgba)
        image = canvas.convert("RGB")
        image.thumbnail((640, 640))
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=86, optimize=True)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def parse_model_json(value: str) -> dict:
    value = str(value or "").strip()
    if not value:
        raise ValueError("本地模型没有返回 JSON")
    candidates = [value]
    candidates.extend(match.group(1).strip() for match in re.finditer(r"```(?:json)?\s*(.*?)```", value, flags=re.DOTALL | re.IGNORECASE))
    decoder = json.JSONDecoder()
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except (TypeError, json.JSONDecodeError):
            pass
        for match in re.finditer(r"\{", candidate):
            try:
                parsed, _ = decoder.raw_decode(candidate[match.start():])
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                continue
    raise ValueError("本地模型没有返回 JSON")


RECOGNITION_CONTEXT_HINT = (
    "以下内容只用于本次图片识别阶段的判断，不是 Mur Design 的长期固定分类规则；"
    "不把任何示例名称当成固定类别，也不能据此自动创建或恢复分类。"
    "先识别目标图中的真实主物品，再判断它是单件抠图/透明背景产品图，"
    "还是包含空间、家具、陈设和生活方式语境的场景意向图。"
    "单件图保留真实物品的现有子分类；场景图按现有 taxonomy 中与真实主物品对应的意向/场景子类归类。"
    "如果现有分类没有对应子类，使用“其他”，不能自动新增类别。"
    "不要把场景中的沙发或其他家具当成目标图片。"
)


def normalize_vision_result(result: dict) -> dict:
    category = str(result.get("category", "待确认"))
    category = VISION_CATEGORY_ALIASES.get(category, category)
    if category in VISION_CATEGORIES:
        category = category_label_for(category)
    subcategory = str(result.get("subcategory", ""))[:120]
    reason = str(result.get("reason", ""))[:300]
    try:
        confidence = max(0.0, min(1.0, float(result.get("confidence", 0))))
    except (TypeError, ValueError):
        confidence = 0.0

    logo_evidence = f"{subcategory} {reason}".lower()
    logo_markers = ("logo", "品牌标识", "公司标识", "设计机构标识", "hwcd")
    unknown_category = False
    if confidence >= 0.75 and any(marker in logo_evidence for marker in logo_markers):
        category = category_label_for("公司Logo")
    elif category not in runtime_taxonomy().get("categories", VISION_CATEGORIES):
        category = "待确认"
        unknown_category = True
    if unknown_category:
        subcategory = "其他"
        object_type = ""
    else:
        raw_object_type = str(result.get("object_type") or "").strip()
        object_type = normalize_object_type(category, raw_object_type)
        if not object_type:
            object_type = normalize_object_type(category, subcategory)
        conflict_value = raw_object_type or subcategory
        if not object_type and object_type_conflict_category(category, conflict_value):
            category = "待确认"
            subcategory = "其他"
            object_type = ""
        elif not object_type:
            subcategory = "其他"
            object_type = next(
                (
                    option
                    for option in runtime_taxonomy().get("object_types", {}).get(category, ())
                    if str(option).startswith("其他")
                ),
                "",
            )
    page_types = normalize_asset_page_types(result.get("page_types"), category, object_type)

    return {
        "category": category,
        "subcategory": subcategory,
        "object_type": object_type,
        "page_types": page_types,
        "confidence": confidence,
        "reason": reason,
    }


def build_classification_prompt(asset: dict, project: dict, slide: dict, library: dict | None = None) -> str:
    page_label = slide.get("classification", {}).get("label", "待确认")
    page_text = re.sub(r"\s+", " ", slide.get("text", ""))[:800]
    taxonomy = runtime_taxonomy()
    categories = "、".join(taxonomy.get("categories", VISION_CATEGORIES))
    page_types = "、".join(label for _, label in runtime_page_type_catalog())
    object_types = "；".join(f"{category}：{'、'.join(values)}" for category, values in taxonomy.get("object_types", OBJECT_TYPE_TAXONOMY).items())
    manual_hint = "先独立识别第一张目标图片本身，再看完整方案页确认它在页面中的位置、面积和作用；页面中其他物品不能反向改变目标图片的实际类别。"
    if library is None:
        try:
            library = read_library()
        except Exception:
            library = None
    memory_hint = format_memory_prompt_hints(library, page_label=page_label)
    memory_line = f"\n{memory_hint}" if memory_hint else ""
    slide_area = round(float(asset.get("slide_area", 0) or 0), 3)
    grouped = bool(asset.get("grouped_asset") or asset.get("is_composite"))
    return f"""你是软装设计方案的图片资料分类器。必须先识别第一张目标图片本身，再用第二张完整方案页做位置和作用校验；不能把页面中的其他物品当成目标图片。

方案风格：{project.get('style', '未指定')}
来源页：第 {asset.get('source_page')} 页
页面类型：{page_label}
页面文字：{page_text or '无'}
人工提示：{manual_hint}{memory_line}
待分类图片在本页占比：{slide_area}
待分类图片是否贴近页面边缘：{'是' if asset.get('near_edge') else '否'}
待分类图片是否来自组合：{'是' if grouped else '否'}
识别顺序（必须严格遵守）：
1. 第一张输入图是唯一的待分类目标图片。先只看它，判断图片中实际可见的主体、物品类别、是否为组合 PNG、是否为底图或氛围图；不要参考第二张图中的物品。
2. 第二张输入图（如提供）才是完整方案页。只用它确认目标图片在页面中的位置、面积、边缘关系、页面表达和适用页面，不得用页面中其他图片替代目标图片。
3. 如果目标图片本身与完整方案页信息冲突，以目标图片本身的内容为准；页面信息只能修正“页面作用”和“适用页面”，不能把目标图片改判成旁边出现的沙发、灯具或其他物品。

只能从这些一级类别中选择一个：{categories}

判断规则：
1. “空间效果图”只允许出现在人工确认的“效果图页”，并且通常必须是单张、明显占据页面主体的大图；其他页面绝不能因为看起来像室内空间就归为“空间效果图”。
2. 带蒙版、渐变遮罩、半透明白层、文字留白过渡或明显作为页面底图的图片，优先归为“方案背景/氛围”，不要归为“空间效果图”；组合图也遵循此规则。
3. 公司名称、品牌标志、设计机构标识归为“公司Logo”。
4. 沙发、椅子、桌、床、柜、屏风等单品归为“家具”；灯具单独归为“灯具”。
5. 摆件、器皿、装饰物归为“饰品”；绘画、雕塑、艺术装置归为“艺术品”。
6. 花、树、盆栽归为“花艺绿植”；石材、木材、金属、面料色卡归为“材质/面料”。
7. 人物、艺术家、品牌历史资料归为“人物/品牌故事”。
 8. 无法可靠判断时必须选择“待确认”，不要凭页面类型硬猜；如果图片不对应任何现有一级类别，category 必须写“待确认”，subcategory 写“其他”，不能创造新的类别名称。

母分类 page_types 表示图片允许出现的页面，可多选，只能使用这些原方案页面标签：{page_types}
子分类 category 是一级物品分类；object_type 是具体物品类型。家具、灯具等优先从以下类型中选择：
{object_types}

页面用途必须严格遵循原方案页面标签：家具和灯具只能进入“软装方案拼贴-*”或“家具品牌分析与细节-*”；饰品、艺术品和花艺绿植只能进入“软装方案拼贴-*”或“饰品分析-*”；故事线资料只能进入“故事线-*”；空间效果图只能进入“效果图页”。例如单人沙发绝不能进入“故事线-音乐分析”。

    只返回 JSON：{{"page_types":["页面类型键"],"category":"一级物品分类","object_type":"具体物品类型","subcategory":"补充说明","confidence":0到1之间的小数,"reason":"一句简短理由"}}"""


def build_compact_classification_prompt(asset: dict, project: dict, slide: dict) -> str:
    page_label = slide.get("classification", {}).get("label", "待确认")
    source_labels = source_page_type_labels(asset, project=project) or [page_label]
    categories = "、".join(runtime_taxonomy().get("categories", VISION_CATEGORIES))
    return f"""只返回一行 JSON，不要解释，不要 Markdown。先识别第一张目标图，再用第二张原方案页确认作用。方案风格：{project.get('style', '未指定')}；来源页：第 {asset.get('source_page')} 页；页面：{page_label}；适用页面只能是：{'、'.join(source_labels)}；一级类别只能从：{categories} 中选择，无法判断就用“待确认”，子类用“其他”。格式：{{\"page_types\":[\"页面标签\"],\"category\":\"一级类别\",\"object_type\":\"具体物品\",\"subcategory\":\"子类\",\"confidence\":0.0,\"reason\":\"简短理由\"}}"""


def slide_preview_path(slide: dict) -> Path | None:
    preview_name = Path(str(slide.get("preview_url") or "")).name
    if not preview_name:
        return None
    preview_path = PREVIEWS_DIR / preview_name
    return preview_path if preview_path.exists() else None


def classify_asset_locally(asset: dict, project: dict, slide: dict) -> dict:
    image_path = ASSETS_DIR / Path(asset["filename"]).name
    if not image_path.exists():
        raise FileNotFoundError(f"找不到图片：{asset['filename']}")
    request_payload = {
        "image_path": str(image_path),
        "context_image_path": str(slide_preview_path(slide)) if slide_preview_path(slide) else "",
        "prompt": f"{build_classification_prompt(asset, project, slide)}\n\n{RECOGNITION_CONTEXT_HINT}",
        "system": "你是严谨的软装设计图片分类器。先识别第一张目标图，再用第二张完整页面校验；严格输出 JSON，不要添加 Markdown。",
    }

    def request_result(payload: dict) -> dict:
        request_body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = Request(f"{COMFY_VISION_URL}/classify", data=request_body, headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=300) as response:
            response_payload = json.loads(response.read().decode("utf-8"))
        return normalize_vision_result(parse_model_json(response_payload.get("text", "")))

    try:
        return request_result(request_payload)
    except ValueError:
        retry_payload = dict(request_payload)
        retry_payload["prompt"] = f"{build_compact_classification_prompt(asset, project, slide)}\n\n{RECOGNITION_CONTEXT_HINT}"
        retry_payload["system"] = "只输出一行 JSON；不要思考过程、解释或 Markdown。"
        try:
            return request_result(retry_payload)
        except ValueError:
            return fallback_vision_result(source_page_type_labels(asset, project=project))


def resolve_cloud_options(options: dict) -> dict:
    provider = str(options.get("provider", "dashscope"))
    if provider not in CLOUD_ENDPOINTS:
        raise ValueError("不支持的云端服务")
    environment_key = "DASHSCOPE_API_KEY" if provider == "dashscope" else "OPENAI_API_KEY"
    api_key = str(options.get("api_key") or os.environ.get(environment_key, "")).strip()
    if not api_key:
        raise ValueError("请先填写云端 API Key")
    model = str(options.get("model") or CLOUD_MODELS[provider]).strip()[:120]
    return {"provider": provider, "api_key": api_key, "model": model, "endpoint": CLOUD_ENDPOINTS[provider]}


def classify_asset_in_cloud(asset: dict, project: dict, slide: dict, options: dict) -> dict:
    image_path = ASSETS_DIR / Path(asset["filename"]).name
    if not image_path.exists():
        raise FileNotFoundError(f"找不到图片：{asset['filename']}")
    cloud = resolve_cloud_options(options)
    image_data = encode_image_for_vision(image_path)
    context_path = slide_preview_path(slide)
    content = [
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_data}"}},
        {"type": "text", "text": "第 1 张图是唯一待分类目标图片。先独立识别它本身，不能把后面的完整页面中的其他物品当成目标。"},
    ]
    if context_path is not None:
        context_data = encode_image_for_vision(context_path)
        content.extend([
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{context_data}"}},
            {"type": "text", "text": "第 2 张图是完整原方案页，只用于校验目标图的位置、作用和适用页面。"},
        ])
    content.append({"type": "text", "text": f"{build_classification_prompt(asset, project, slide)}\n\n{RECOGNITION_CONTEXT_HINT}"})
    request_body = json.dumps({
        "model": cloud["model"],
        "messages": [
            {"role": "system", "content": "你是严谨的软装设计图片分类器。先识别第 1 张目标图，再用第 2 张完整页面校验；严格输出 JSON，不要添加 Markdown。"},
            {"role": "user", "content": content},
        ],
        "temperature": 0.1,
        "max_tokens": 128,
    }, ensure_ascii=False).encode("utf-8")
    request = Request(
        cloud["endpoint"],
        data=request_body,
        headers={"Authorization": f"Bearer {cloud['api_key']}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:400]
        raise RuntimeError(f"云端接口返回 {error.code}：{detail}") from error
    content = payload.get("choices", [{}])[0].get("message", {}).get("content", "")
    if isinstance(content, list):
        content = "".join(str(item.get("text", "")) for item in content if isinstance(item, dict))
    result = normalize_vision_result(parse_model_json(str(content)))
    result["usage"] = payload.get("usage", {})
    return result


def set_job_values(job_id: str, **values) -> None:
    with VISION_LOCK:
        if job_id in VISION_JOBS:
            VISION_JOBS[job_id].update(values)


def public_job_payload(job: dict) -> dict:
    return {key: value for key, value in job.items() if not key.startswith("_")}


def job_stop_requested(job_id: str) -> tuple[bool, bool]:
    with VISION_LOCK:
        job = VISION_JOBS.get(job_id, {})
        return bool(job.get("cancel_requested")), bool(job.get("pause_requested"))


def recognition_candidates(
    library: dict,
    project: dict,
    slide_number: int | None = None,
    pending_only: bool = False,
    include_review_pending: bool = False,
) -> list[dict]:
    project_id = project.get("id")
    selected_pages = {int(number) for number in (project.get("asset_page_numbers") or []) if str(number).isdigit()}
    active_pages = {
        int(slide.get("number", 0) or 0)
        for slide in project.get("slides", [])
        if not slide.get("deleted")
    }
    slides_by_number = {
        int(slide.get("number", 0) or 0): slide
        for slide in project.get("slides", [])
        if int(slide.get("number", 0) or 0) > 0
    }

    def asset_page_is_reusable(asset: dict) -> bool:
        source_pages = asset_source_pages(asset)
        matched = [slides_by_number[page] for page in source_pages if page in slides_by_number]
        return not matched or any(page_role_allows_asset_storage(slide) for slide in matched)

    def is_hidden_duplicate(asset: dict) -> bool:
        if is_manual_priority_asset(asset):
            return False
        duplicate_of = str(asset.get("duplicate_of") or "").strip()
        if not duplicate_of:
            return False
        return any(
            str(candidate.get("id") or "") == duplicate_of and not candidate.get("excluded")
            for candidate in library.get("assets", [])
        )

    return [
        asset
        for asset in library.get("assets", [])
        if asset.get("project_id") == project_id
        and not asset.get("excluded")
        and remembered_asset_exclusion(library, asset) is None
        and not is_style_reference_asset(asset)
        and not is_manual_saved_asset(asset)
        and not is_hidden_duplicate(asset)
        and (include_review_pending or asset.get("review_state") != "pending")
        and (not selected_pages or bool(asset_source_pages(asset) & selected_pages))
        and (not active_pages or bool(asset_source_pages(asset) & active_pages))
        and asset_page_is_reusable(asset)
        and (slide_number is None or slide_number in asset_source_pages(asset))
        and (not pending_only or asset.get("category") == "待确认")
    ]


def recognition_progress_state(library: dict, project: dict, status: str, provider: str, model: str, batch_completed: int, batch_total: int, errors: int, input_tokens: int = 0, output_tokens: int = 0) -> dict:
    all_candidates = recognition_candidates(library, project, include_review_pending=True)
    pending = sum(1 for asset in all_candidates if asset.get("category") == "待确认" and asset.get("review_state") != "pending")
    return {
        "status": status,
        "provider": provider,
        "model": model,
        "completed": len(all_candidates) - pending,
        "total": len(all_candidates),
        "pending": pending,
        "batch_completed": batch_completed,
        "batch_total": batch_total,
        "errors": errors,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "updated_at": now_iso(),
    }


def save_recognition_progress(library: dict, project: dict, slide_number: int | None, status: str, provider: str, model: str, batch_completed: int, batch_total: int, errors: int, input_tokens: int = 0, output_tokens: int = 0) -> None:
    if slide_number is None:
        project["recognition"] = recognition_progress_state(
            library,
            project,
            status,
            provider,
            model,
            batch_completed,
            batch_total,
            errors,
            input_tokens,
            output_tokens,
        )
        return
    slide_states = project.setdefault("slide_recognition", {})
    slide_states[str(slide_number)] = {
        "status": status,
        "provider": provider,
        "model": model,
        "completed": batch_completed,
        "total": batch_total,
        "errors": errors,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "updated_at": now_iso(),
    }


def refresh_project_counts(project: dict, assets: list[dict]) -> None:
    project_assets = [asset for asset in assets if asset.get("project_id") == project.get("id")]
    assets_saved = bool(project.get("assets_saved", normalized_storage_mode(project, project_assets) == "assets"))
    selected_pages = {int(number) for number in (project.get("asset_page_numbers") or []) if str(number).isdigit()}
    if not selected_pages and project_assets and normalized_storage_mode(project, project_assets) == "assets":
        selected_pages = {page for asset in project_assets for page in asset_source_pages(asset)}
    stored_assets = [asset for asset in project_assets if assets_saved and bool(asset_source_pages(asset) & selected_pages)]
    style_assets = [asset for asset in stored_assets if is_style_reference_asset(asset) and not asset.get("excluded")]
    library_assets = [asset for asset in stored_assets if not is_style_reference_asset(asset)]
    legacy_logos = int(project.get("legacy_excluded_logo_count", 0) or 0)
    project["asset_count"] = sum(1 for asset in library_assets if not asset.get("excluded"))
    project["total_asset_count"] = len(library_assets) + legacy_logos
    project["style_reference_count"] = len(style_assets)
    project["excluded_asset_count"] = sum(1 for asset in library_assets if asset.get("excluded") and asset.get("category") != "公司Logo")
    project["excluded_logo_count"] = legacy_logos + sum(1 for asset in library_assets if asset.get("excluded") and asset.get("category") == "公司Logo")


def apply_recognition_result(
    asset: dict,
    result: dict,
    provider: str,
    project: dict | None = None,
    slide: dict | None = None,
    source_override: str | None = None,
) -> bool:
    draft = asset.get("recognition_draft") if isinstance(asset.get("recognition_draft"), dict) else {}
    manual_pending_draft = asset.get("review_state") == "pending" and draft.get("classification_source") == "manual-draft"
    if is_manual_saved_asset(asset) or manual_pending_draft:
        return False
    result = dict(result)
    if project is not None and slide is not None:
        result = enforce_effect_page_policy(result, asset, project, slide)
    if apply_non_material_asset_policy(asset, result):
        return True
    source_labels = source_page_type_labels(asset, project=project)
    if source_labels:
        result["page_types"] = source_labels
    excluded = canonical_category(str(result.get("category") or "")) == "公司Logo" and result["confidence"] >= 0.75
    asset["recognition_draft"] = {
        "category": result["category"],
        "subcategory": result["subcategory"],
        "object_type": result["object_type"],
        "page_types": result["page_types"],
        "category_confidence": result["confidence"],
        "classification_reason": result["reason"],
        "classification_source": source_override or f"{provider}-vision",
        "classified_at": now_iso(),
        "excluded": excluded,
        "fallback": bool(result.get("fallback")),
    }
    asset["review_state"] = "pending"
    asset.pop("classification_error", None)
    return excluded


def commit_recognition_draft(asset: dict, library: dict, project: dict) -> bool:
    draft = asset.get("recognition_draft")
    if not isinstance(draft, dict):
        return False
    slide = next(
        (
            item
            for item in project.get("slides", [])
            if int(item.get("number", 0) or 0) == int(asset.get("source_page", 0) or 0)
        ),
        None,
    )
    result = {
        "category": str(draft.get("category") or "待确认"),
        "subcategory": str(draft.get("subcategory") or "")[:120],
        "object_type": str(draft.get("object_type") or "")[:80],
        "page_types": list(draft.get("page_types") or []),
        "confidence": float(draft.get("category_confidence", 0) or 0),
        "reason": str(draft.get("classification_reason") or "")[:300],
    }
    if slide is not None:
        result = enforce_effect_page_policy(result, asset, project, slide)
    if apply_non_material_asset_policy(asset, result):
        return True
    asset.update({
        "category": result["category"],
        "subcategory": result["subcategory"],
        "object_type": result["object_type"],
        "page_types": result["page_types"],
        "category_confidence": result["confidence"],
        "classification_reason": result["reason"],
        "classification_source": "manual-review",
        "classified_at": now_iso(),
        "excluded": bool(draft.get("excluded")) or canonical_category(result["category"]) == "公司Logo" and result["confidence"] >= 0.75,
    })
    asset.pop("recognition_draft", None)
    asset.pop("review_state", None)
    ensure_asset_taxonomy(asset, library=library, project=project)
    sync_asset_library_scope(asset)
    asset.pop("classification_error", None)
    remember_manual_asset_classification(library, project, asset)
    return True


def run_recognition_job(job_id: str) -> None:
    local_started = False
    provider = "local"
    library = None
    project = None
    slide_number = None
    model_name = ""
    batch_total = 0
    completed_count = 0
    error_count = 0
    excluded_count = 0
    input_tokens = 0
    output_tokens = 0
    try:
        with VISION_LOCK:
            job = VISION_JOBS.get(job_id)
            options = dict(VISION_JOB_OPTIONS.get(job_id, {}))
            job_snapshot = dict(job) if job else None
        if job_snapshot is None:
            return
        project_id = str(job_snapshot.get("project_id") or "")
        provider = str(job_snapshot.get("provider") or "local")
        slide_number = job_snapshot.get("slide_number")
        candidate_ids = list(job_snapshot.get("_candidate_ids") or [])
        completed_ids = set(job_snapshot.get("_completed_ids") or [])
        pending_only = bool(job_snapshot.get("pending_only", False))
        batch_total = len(candidate_ids)
        error_count = int(job_snapshot.get("errors", 0) or 0)
        excluded_count = int(job_snapshot.get("excluded", 0) or 0)
        input_tokens = int(job_snapshot.get("input_tokens", 0) or 0)
        output_tokens = int(job_snapshot.get("output_tokens", 0) or 0)
        cancelled, paused = job_stop_requested(job_id)
        if cancelled or paused:
            set_job_values(job_id, status="cancelled" if cancelled else "paused", current=None)
            if cancelled:
                with VISION_LOCK:
                    VISION_JOB_OPTIONS.pop(job_id, None)
            return
        if provider == "local":
            ensure_local_worker()
            local_started = True
            model_name = LOCAL_MODEL_PATH.name
        else:
            cloud = resolve_cloud_options(options)
            model_name = cloud["model"]
        library = read_library()
        project = next((item for item in library.get("projects", []) if item.get("id") == project_id), None)
        if project is None:
            raise ValueError("没有找到方案")
        slides = {int(slide["number"]): slide for slide in project.get("slides", []) if slide.get("number") is not None}
        eligible_ids = {
            asset.get("id")
            for asset in recognition_candidates(library, project, slide_number, pending_only)
        }
        skipped_ids = [asset_id for asset_id in candidate_ids if asset_id not in completed_ids and asset_id not in eligible_ids]
        completed_ids.update(skipped_ids)
        assets_by_id = {asset.get("id"): asset for asset in library.get("assets", [])}
        candidates = [
            assets_by_id[asset_id]
            for asset_id in candidate_ids
            if asset_id not in completed_ids and asset_id in assets_by_id
        ]
        completed_count = len(completed_ids)
        set_job_values(
            job_id,
            status="running",
            total=batch_total,
            completed=completed_count,
            model=model_name,
            _completed_ids=list(completed_ids),
        )
        save_recognition_progress(
            library,
            project,
            slide_number,
            "running",
            provider,
            model_name,
            completed_count,
            batch_total,
            error_count,
            input_tokens,
            output_tokens,
        )
        write_library(library)

        def record(asset: dict, result: dict | None = None, error: Exception | None = None) -> None:
            nonlocal completed_count, excluded_count, error_count, input_tokens, output_tokens
            if asset.get("id") in completed_ids:
                return
            completed_ids.add(asset.get("id"))
            completed_count = len(completed_ids)
            if error is not None:
                error_count += 1
                asset["classification_error"] = str(error)[:300]
            elif result is not None:
                slide = slides.get(int(asset.get("source_page", 0) or 0), {})
                excluded_count += int(apply_recognition_result(asset, result, provider, project, slide))
                prune_composition_sources(library)
                usage = result.get("usage", {})
                input_tokens += int(usage.get("prompt_tokens", usage.get("input_tokens", 0)) or 0)
                output_tokens += int(usage.get("completion_tokens", usage.get("output_tokens", 0)) or 0)
            refresh_project_counts(project, library.get("assets", []))
            save_recognition_progress(
                library,
                project,
                slide_number,
                "running",
                provider,
                model_name,
                completed_count,
                batch_total,
                error_count,
                input_tokens,
                output_tokens,
            )
            write_library(library)
            set_job_values(
                job_id,
                completed=completed_count,
                errors=error_count,
                excluded=excluded_count,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                current=asset.get("filename"),
                _completed_ids=list(completed_ids),
            )

        remaining_candidates = []
        for asset in candidates:
            slide = slides.get(int(asset.get("source_page", 0) or 0), {})
            remembered = remembered_asset_result(library, asset, project, slide)
            if remembered is None:
                remaining_candidates.append(asset)
                continue
            excluded_count += int(apply_recognition_result(asset, remembered, "memory", project, slide, source_override="memory"))
            record(asset)
        candidates = remaining_candidates

        if provider == "local":
            for asset in candidates:
                cancelled, paused = job_stop_requested(job_id)
                if cancelled or paused:
                    break
                try:
                    result = classify_asset_locally(asset, project, slides.get(int(asset.get("source_page", 0) or 0), {}))
                    record(asset, result=result)
                except Exception as error:
                    record(asset, error=error)
        else:
            executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="cloud-vision")
            futures = {
                executor.submit(classify_asset_in_cloud, asset, project, slides.get(int(asset.get("source_page", 0) or 0), {}), options): asset
                for asset in candidates
            }
            processed_futures = set()
            try:
                for future in as_completed(futures):
                    asset = futures[future]
                    processed_futures.add(future)
                    try:
                        record(asset, result=future.result())
                    except Exception as error:
                        record(asset, error=error)
                    cancelled, paused = job_stop_requested(job_id)
                    if cancelled or paused:
                        break
            finally:
                cancelled, paused = job_stop_requested(job_id)
                executor.shutdown(wait=True, cancel_futures=cancelled or paused)
                if paused and not cancelled:
                    for future, asset in futures.items():
                        if future in processed_futures or future.cancelled() or not future.done():
                            continue
                        try:
                            record(asset, result=future.result())
                        except Exception as error:
                            record(asset, error=error)

        cancelled, paused = job_stop_requested(job_id)
        job_status = "cancelled" if cancelled else "paused" if paused else "completed"
        if slide_number is None and not cancelled and not paused:
            pending_count = len(recognition_candidates(library, project, pending_only=True))
            project_status = "completed" if pending_count == 0 else "partial"
        else:
            project_status = job_status
        refresh_project_counts(project, library.get("assets", []))
        save_recognition_progress(
            library,
            project,
            slide_number,
            project_status,
            provider,
            model_name,
            completed_count,
            batch_total,
            error_count,
            input_tokens,
            output_tokens,
        )
        write_library(library)
        set_job_values(
            job_id,
            status=job_status,
            completed=completed_count,
            errors=error_count,
            excluded=excluded_count,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            current=None,
            _completed_ids=list(completed_ids),
        )
        if job_status != "paused":
            with VISION_LOCK:
                VISION_JOB_OPTIONS.pop(job_id, None)
    except Exception as error:
        traceback.print_exc()
        cancelled, paused = job_stop_requested(job_id)
        final_status = "cancelled" if cancelled else "paused" if paused else "failed"
        set_job_values(job_id, status=final_status, error=None if final_status != "failed" else str(error), current=None)
        if library is not None and project is not None:
            save_recognition_progress(
                library,
                project,
                slide_number,
                final_status,
                provider,
                model_name,
                completed_count,
                batch_total,
                error_count + int(final_status == "failed"),
                input_tokens,
                output_tokens,
            )
            write_library(library)
        if final_status != "paused":
            with VISION_LOCK:
                VISION_JOB_OPTIONS.pop(job_id, None)
    finally:
        if provider == "local" and local_started:
            stop_local_worker()


def recover_grouped_assets() -> int:
    """Backfill composite PNG assets for projects uploaded before group support."""
    library = read_library()
    added = 0
    changed = False
    for project in library.get("projects", []):
        if int(project.get("embedded_asset_version", 0) or 0) >= EMBEDDED_ASSET_VERSION:
            continue
        source_name = Path(str(project.get("source_url", "")).removeprefix("/media/originals/")).name
        source_path = ORIGINALS_DIR / source_name
        if source_path.suffix.lower() not in {".pptx", ".pptm"} or not source_path.exists():
            continue
        project_assets = [asset for asset in library.get("assets", []) if asset.get("project_id") == project.get("id")]
        existing_by_key = {
            (("group", str(asset.get("group_id"))) if asset.get("is_composite") else ("shape", str(asset.get("source_shape_key")))): asset
            for asset in project_assets
            if (asset.get("is_composite") and asset.get("group_id")) or (asset.get("filled_shape_asset") and asset.get("source_shape_key"))
        }
        try:
            candidates = extract_composite_group_assets(source_path, str(project.get("id")), str(project.get("style") or ""))
        except Exception:
            traceback.print_exc()
            continue
        new_assets = []
        for asset in candidates:
            asset_key = ("group", str(asset.get("group_id"))) if asset.get("is_composite") else ("shape", str(asset.get("source_shape_key")))
            existing = existing_by_key.get(asset_key)
            if existing is not None:
                candidate_path = ASSETS_DIR / Path(str(asset.get("filename") or "")).name
                existing_path = ASSETS_DIR / Path(str(existing.get("filename") or "")).name
                if candidate_path.exists() and existing_path != candidate_path:
                    shutil.copyfile(candidate_path, existing_path)
                    candidate_path.unlink(missing_ok=True)
                for key in ("grouped_asset", "is_composite", "group_id", "group_name", "group_member_count", "filled_shape_asset", "source_shape_key", "source_shape_name", "content_hash", "slide_area", "near_edge"):
                    if key in asset:
                        existing[key] = asset[key]
                changed = True
                continue
            new_assets.append(asset)
            existing_by_key[asset_key] = asset
        if new_assets:
            library["assets"] = new_assets + library.get("assets", [])
            refresh_project_counts(project, library.get("assets", []))
            added += len(new_assets)
            changed = True
        project["embedded_asset_version"] = EMBEDDED_ASSET_VERSION
        changed = True
    if changed:
        write_library(library)
    return added


def recover_effect_page_assets() -> int:
    """Restore effect-page pictures that are present in the PPT but absent from the library."""
    try:
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE
    except ImportError:
        return 0

    library = read_library()
    added = 0
    changed = False
    for project in library.get("projects", []):
        project_id = str(project.get("id") or "")
        project_assets = [asset for asset in library.get("assets", []) if asset.get("project_id") == project_id]
        if not project_id or not project.get("assets_saved", normalized_storage_mode(project, project_assets) == "assets"):
            continue
        selected_pages = {
            int(number)
            for number in (project.get("asset_page_numbers") or [])
            if str(number).isdigit()
        }
        target_slides = [
            slide
            for slide in project.get("slides", [])
            if not slide.get("deleted")
            and slide_is_effect_page(slide)
            and int(slide.get("number", 0) or 0) in selected_pages
            and not any(
                int(slide.get("number", 0) or 0) in asset_source_pages(asset)
                for asset in project_assets
            )
        ]
        if not target_slides:
            continue
        source_name = Path(str(project.get("source_url", "")).removeprefix("/media/originals/")).name
        source_path = ORIGINALS_DIR / source_name
        if source_path.suffix.lower() not in {".pptx", ".pptm"} or not source_path.exists():
            continue
        try:
            presentation = Presentation(str(source_path))
        except Exception:
            traceback.print_exc()
            continue
        recovered_assets: list[dict] = []
        for slide_model in target_slides:
            slide_number = int(slide_model.get("number", 0) or 0)
            if slide_number < 1 or slide_number > len(presentation.slides):
                continue
            preview_name = Path(str(slide_model.get("preview_url") or "")).name
            preview_path = PREVIEWS_DIR / preview_name if preview_name else None
            if preview_path is not None and not preview_path.exists():
                preview_path = None
            for shape in presentation.slides[slide_number - 1].shapes:
                try:
                    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                        result = save_pptx_group_asset(
                            shape,
                            preview_path,
                            source_path,
                            project_id,
                            str(project.get("style") or ""),
                            slide_number,
                            presentation.slide_width,
                            presentation.slide_height,
                        )
                    elif shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                        result = save_pptx_picture_asset(
                            shape,
                            source_path,
                            project_id,
                            str(project.get("style") or ""),
                            slide_number,
                            {},
                            presentation.slide_width,
                            presentation.slide_height,
                        )
                    elif shape_has_embedded_image(shape):
                        result = save_pptx_filled_shape_asset(
                            shape,
                            preview_path,
                            source_path,
                            project_id,
                            str(project.get("style") or ""),
                            slide_number,
                            presentation.slide_width,
                            presentation.slide_height,
                        )
                    else:
                        result = None
                except Exception:
                    traceback.print_exc()
                    continue
                if result:
                    recovered_assets.append(result[0])
        if not recovered_assets:
            continue
        for slide_model in target_slides:
            route_effect_page_assets(project, slide_model, recovered_assets)
        library["assets"] = recovered_assets + library.get("assets", [])
        project_assets.extend(recovered_assets)
        refresh_project_counts(project, library.get("assets", []))
        added += len(recovered_assets)
        changed = True
    if changed:
        write_library(library)
    return added


def migrate_library() -> None:
    raw_taxonomy = None
    try:
        raw_data = json.loads(LIBRARY_FILE.read_text(encoding="utf-8")) if LIBRARY_FILE.exists() else {}
        raw_taxonomy = raw_data.get("taxonomy") if isinstance(raw_data, dict) else None
    except (OSError, json.JSONDecodeError):
        pass
    library = read_library()
    changed = raw_taxonomy != library.get("taxonomy")
    page_catalog = build_page_type_catalog(library)
    if int(library.get("page_type_schema_version", 0) or 0) != PAGE_TYPE_SCHEMA_VERSION:
        for asset in library.get("assets", []):
            if "legacy_page_types" not in asset:
                asset["legacy_page_types"] = list(asset.get("page_types") or [])
            if asset.get("review_state") == "pending" and isinstance(asset.get("recognition_draft"), dict):
                draft = asset["recognition_draft"]
                draft["page_types"] = infer_asset_page_types(
                    str(draft.get("category") or "待确认"),
                    str(draft.get("object_type") or ""),
                    page_catalog,
                    asset,
                    library,
                )
            else:
                ensure_asset_taxonomy(asset, reset_page_types=True, page_catalog=page_catalog, library=library)
        library["page_type_schema_version"] = PAGE_TYPE_SCHEMA_VERSION
        library["page_types"] = [{"key": key, "label": label} for key, label in page_catalog]
        changed = True
    if enforce_existing_effect_page_assets(library):
        changed = True
    if repair_effect_page_assets(library):
        changed = True
    if backfill_manual_asset_exclusion_memory(library):
        changed = True
    if apply_asset_exclusion_memory(library):
        changed = True
    if deduplicate_library_assets(library):
        changed = True
    for project in library.get("projects", []):
        project_assets = [asset for asset in library.get("assets", []) if asset.get("project_id") == project.get("id")]
        for asset in project_assets:
            if asset.get("manual_target"):
                asset["manual_target"] = False
                changed = True
            if apply_non_material_asset_policy(asset):
                changed = True
            if (
                canonical_category(str(asset.get("category") or "")) == STYLE_REFERENCE_CATEGORY
                and asset.get("excluded")
                and asset.get("classification_source") not in {"manual-delete", "manual-page-delete"}
            ):
                asset["excluded"] = False
                changed = True
            if sync_asset_library_scope(asset):
                changed = True
            if ensure_asset_taxonomy(asset, library=library, project=project):
                changed = True
        if "recognition" not in project:
            project["legacy_excluded_asset_count"] = int(project.get("excluded_asset_count", 0) or 0)
            project["legacy_excluded_logo_count"] = int(project.get("excluded_logo_count", 0) or 0)
            for asset in project_assets:
                if is_manual_priority_asset(asset) or str(asset.get("classification_source") or "") in {"manual-delete", "manual-page-delete"}:
                    sync_asset_library_scope(asset)
                    ensure_asset_taxonomy(asset, library=library, project=project)
                    continue
                asset.update({
                    "category": "待确认",
                    "subcategory": "",
                    "object_type": "",
                    "page_types": ["other"],
                    "category_confidence": 0,
                    "classification_source": "stored",
                    "excluded": False,
                })
                sync_asset_library_scope(asset)
                ensure_asset_taxonomy(asset, library=library, project=project)
                asset.pop("classification_reason", None)
                asset.pop("classification_error", None)
            project["recognition"] = {"status": "stored", "provider": None, "completed": 0, "total": len(project_assets)}
            changed = True
        mode = normalized_storage_mode(project, project_assets)
        if project.get("storage_mode") != mode:
            project["storage_mode"] = mode
            changed = True
        template_saved = bool(project.get("template_saved") or project.get("template_learned") or mode == "template")
        if project.get("template_saved") != template_saved:
            project["template_saved"] = template_saved
            changed = True
        if project.get("template_learned") != template_saved:
            project["template_learned"] = template_saved
            changed = True
        assets_saved = bool(project.get("assets_saved", mode == "assets"))
        if project.get("assets_saved") != assets_saved:
            project["assets_saved"] = assets_saved
            changed = True
        if not isinstance(project.get("template_profile"), dict):
            project["template_profile"] = build_template_profile(project)
            changed = True
        if "asset_page_numbers" not in project:
            project["asset_page_numbers"] = [int(slide.get("number")) for slide in project.get("slides", []) if slide.get("number") is not None and not slide.get("deleted")] if mode == "assets" else []
            changed = True
        if "template_page_numbers" not in project:
            profile_numbers = [int(item.get("number")) for item in project.get("template_profile", {}).get("slides", []) if item.get("number") is not None]
            project["template_page_numbers"] = profile_numbers
            changed = True
        if project.get("page_scope_version") != 1:
            all_pages = [int(slide.get("number")) for slide in project.get("slides", []) if slide.get("number") is not None and not slide.get("deleted")]
            if mode == "assets" and not project.get("asset_page_numbers"):
                project["asset_page_numbers"] = all_pages
            if not project.get("template_page_numbers"):
                project["template_page_numbers"] = all_pages
            project["page_scope_version"] = 1
            changed = True
        for slide in project.get("slides", []):
            if route_effect_page_assets(project, slide, library.get("assets", [])):
                changed = True
        if prune_asset_page_numbers_for_roles(project):
            changed = True
        count_keys = ("asset_count", "total_asset_count", "style_reference_count", "excluded_asset_count", "excluded_logo_count")
        previous_counts = tuple(project.get(key) for key in count_keys)
        refresh_project_counts(project, library.get("assets", []))
        if tuple(project.get(key) for key in count_keys) != previous_counts:
            changed = True
    if prune_composition_sources(library):
        changed = True
    if not library.get("composition_template_project_id"):
        legacy_ids = {str(page.get("project_id") or "").strip() for page in library.get("composition", []) if isinstance(page, dict) and page.get("project_id")}
        if len(legacy_ids) == 1:
            candidate_id = next(iter(legacy_ids))
            candidate = next((item for item in library.get("projects", []) if item.get("id") == candidate_id), None)
            candidate_assets = [asset for asset in library.get("assets", []) if asset.get("project_id") == candidate_id]
            if candidate is not None and candidate.get("template_saved"):
                library["composition_template_project_id"] = candidate_id
                changed = True
    if changed:
        write_library(library)


class AppHandler(BaseHTTPRequestHandler):
    server_version = "MurDesign/0.2"

    def log_message(self, format: str, *args) -> None:
        print("[%s] %s" % (self.log_date_time_string(), format % args))

    def send_json(self, value: object, status: int = 200) -> None:
        self.send_json_bytes(json_bytes(value), status)

    def send_json_bytes(self, payload: bytes, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Browsers may cancel a background request while navigating or closing a page.
            return

    def send_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Browsers may cancel an image request while navigating or closing a page.
            return

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except json.JSONDecodeError as error:
            raise ValueError("请求 JSON 格式错误") from error

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        route = unquote(parsed.path)
        if route == "/api/health":
            self.send_json({"ok": True, "version": "0.2", "name": "Mur Design"})
            return
        if route == "/api/library":
            self.send_json_bytes(library_response_bytes())
            return
        if route == "/api/taxonomy":
            self.send_json(read_library().get("taxonomy", default_taxonomy()))
            return
        if route == "/api/composition":
            library = read_library()
            self.send_json({
                "template_project_id": library.get("composition_template_project_id", ""),
                "pages": composition_pages_with_perspective(library),
            })
            return
        if route == "/api/vision/status":
            self.send_json(get_vision_status())
            return
        if route == "/api/recognition/status":
            self.send_json(get_recognition_status())
            return
        if route.startswith("/api/jobs/"):
            job_id = Path(route.removeprefix("/api/jobs/")).name
            with VISION_LOCK:
                job = VISION_JOBS.get(job_id)
                payload = public_job_payload(job) if job else None
            if payload is None:
                self.send_json({"error": "没有找到任务"}, 404)
            else:
                self.send_json(payload)
            return
        if route == "/":
            self.send_file(WEB_DIR / "index.html")
            return
        if route.startswith("/static/"):
            relative = Path(route.removeprefix("/static/"))
            target = (WEB_DIR / relative).resolve()
            if WEB_DIR.resolve() not in target.parents:
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            self.send_file(target)
            return
        if route.startswith("/media/assets/"):
            name = Path(route.removeprefix("/media/assets/")).name
            self.send_file(ASSETS_DIR / name)
            return
        if route.startswith("/media/previews/"):
            name = Path(route.removeprefix("/media/previews/")).name
            self.send_file(PREVIEWS_DIR / name)
            return
        if route.startswith("/media/originals/"):
            name = Path(route.removeprefix("/media/originals/")).name
            self.send_file(ORIGINALS_DIR / name)
            return
        if route.startswith("/media/exports/"):
            name = Path(route.removeprefix("/media/exports/")).name
            self.send_file(EXPORTS_DIR / name)
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/page-name-prefixes":
            try:
                payload = self.read_json()
                library = read_library()
                prefix = create_page_name_prefix(library, str(payload.get("name") or ""))
                write_library(library)
                self.send_json({"prefix": prefix, "page_name_prefixes": library.get("page_name_prefixes", [])})
            except (ValueError, OSError, json.JSONDecodeError) as error:
                self.send_json({"error": f"分页类目新增失败：{error}"}, 400)
            return
        if parsed.path == "/api/composition/preview":
            try:
                payload = self.read_json()
                pages = payload.get("pages", [])
                template_project_id = str(payload.get("template_project_id") or "").strip()[:80]
                library = read_library()
                normalized = normalize_composition_pages(library, template_project_id, pages, auto_suggest=True)
                preview_library = copy.deepcopy(library)
                preview_library["composition_template_project_id"] = template_project_id
                preview_library["composition"] = normalized
                rendered = render_composition_previews(preview_library) if normalized else []
                self.send_json({"template_project_id": template_project_id, "pages": rendered})
            except (ValueError, TypeError, json.JSONDecodeError, OSError, RuntimeError) as error:
                self.send_json({"error": f"预览生成失败：{error}"}, 400)
            return
        if parsed.path == "/api/composition/export":
            try:
                payload = self.read_json()
                if not composition_export_is_confirmed(payload):
                    self.send_json({"error": "请先确认方案预览，再导出 PPT"}, 409)
                    return
                library = read_library()
                timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                filename = f"Mur Design-方案生成-{timestamp}.pptx"
                output_path = EXPORTS_DIR / filename
                result = export_composition_pptx(library, output_path)
                self.send_json({
                    "ok": True,
                    "filename": filename,
                    "url": f"/media/exports/{filename}",
                    "slide_count": result["slide_count"],
                    "replaced_count": result["replaced_count"],
                    "delivery": {
                        "size": result["delivery"]["size"],
                        "slide_count": result["delivery"]["slide_count"],
                        "sha256": result["delivery"]["sha256"],
                    },
                })
            except (ValueError, FileNotFoundError, RuntimeError, OSError) as error:
                self.send_json({"error": f"生成 PPT 失败：{error}"}, 400)
            return
        page_name_recognition_match = re.fullmatch(r"/api/projects/([^/]+)/page-name-recognition", parsed.path)
        if page_name_recognition_match:
            project_id = page_name_recognition_match.group(1)
            with LIBRARY_WRITE_LOCK:
                library = read_library()
                project = next((item for item in library.get("projects", []) if item.get("id") == project_id), None)
                if project is None:
                    self.send_json({"error": "没有找到方案"}, 404)
                    return
                result = recognize_existing_project_page_names(library, project)
                write_library(library)
            self.send_json({"project": project, "result": result})
            return
        page_name_group_match = re.fullmatch(r"/api/projects/([^/]+)/page-name-groups/([^/]+)", parsed.path)
        if page_name_group_match:
            project_id, group_id = page_name_group_match.groups()
            try:
                payload = self.read_json()
                if not isinstance(payload, dict):
                    raise ValueError("请求体必须是对象")
                with LIBRARY_WRITE_LOCK:
                    library = read_library()
                    project = next((item for item in library.get("projects", []) if item.get("id") == project_id), None)
                    if project is None:
                        self.send_json({"error": "没有找到方案"}, 404)
                        return
                    result = save_page_name_group(library, project, group_id, payload)
                    write_library(library)
                self.send_json({"project": project, "result": result})
            except PageNameRecognitionConflict as error:
                self.send_json({"error": str(error)}, 409)
            except (ValueError, TypeError, AttributeError, OSError, json.JSONDecodeError) as error:
                self.send_json({"error": f"页面分组保存失败：{error}"}, 400)
            return
        if parsed.path == "/api/assets/save-classification":
            try:
                payload = self.read_json()
                raw_ids = payload.get("asset_ids")
                if raw_ids is not None and not isinstance(raw_ids, list):
                    raise ValueError("asset_ids 必须是数组")
                requested_ids = {str(item) for item in (raw_ids or []) if str(item).strip()}
                library = read_library()
                targets = [
                    asset
                    for asset in library.get("assets", [])
                    if asset.get("review_state") == "pending"
                    and (not requested_ids or str(asset.get("id")) in requested_ids)
                ]
                if not targets:
                    self.send_json({"error": "没有待保存的分类"}, 409)
                    return
                project_ids = {str(asset.get("project_id")) for asset in targets}
                with VISION_LOCK:
                    active = next(
                        (
                            job
                            for job in VISION_JOBS.values()
                            if str(job.get("project_id")) in project_ids
                            and job.get("status") in {"queued", "running", "paused"}
                        ),
                        None,
                    )
                if active is not None:
                    self.send_json({"error": "识别任务运行期间不能保存分类", "job_id": active["id"]}, 409)
                    return
                projects = {str(project.get("id")): project for project in library.get("projects", [])}
                saved = []
                for asset in targets:
                    project = projects.get(str(asset.get("project_id")))
                    if project is None:
                        continue
                    if commit_recognition_draft(asset, library, project):
                        saved.append(asset)
                for project in projects.values():
                    if project.get("id") in project_ids:
                        refresh_project_counts(project, library.get("assets", []))
                prune_composition_sources(library)
                write_library(library)
                self.send_json({"count": len(saved), "asset_ids": [asset.get("id") for asset in saved], "assets": saved})
            except (ValueError, TypeError, json.JSONDecodeError) as error:
                self.send_json({"error": f"保存分类失败：{error}"}, 400)
            return
        if parsed.path == "/api/taxonomy":
            try:
                with VISION_LOCK:
                    active = next((job for job in VISION_JOBS.values() if job.get("status") in {"queued", "running", "paused"}), None)
                if active is not None:
                    raise ValueError("识别任务运行期间不能修改分类选项")
                updates = self.read_json()
                library = read_library()
                taxonomy = update_taxonomy(library, updates)
                write_library(library)
                library = read_library()
                for asset in library.get("assets", []):
                    ensure_asset_taxonomy(asset, library=library)
                    sync_asset_library_scope(asset)
                taxonomy = library.get("taxonomy", taxonomy)
                write_library(library)
                self.send_json({"taxonomy": taxonomy})
            except (ValueError, OSError, json.JSONDecodeError) as error:
                self.send_json({"error": f"分类选项保存失败：{error}"}, 400)
            return
        split_match = re.fullmatch(r"/api/assets/([^/]+)/split", parsed.path)
        if split_match:
            asset_id = split_match.group(1)
            with VISION_LOCK:
                active = next((job for job in VISION_JOBS.values() if job.get("status") in {"queued", "running", "paused"}), None)
            if active is not None:
                self.send_json({"error": "识别任务运行期间不能拆散组合图片"}, 409)
                return
            library = read_library()
            target = next((asset for asset in library.get("assets", []) if asset.get("id") == asset_id), None)
            if target is None:
                self.send_json({"error": "没有找到这张图片"}, 404)
                return
            project = next((item for item in library.get("projects", []) if item.get("id") == target.get("project_id")), None)
            if project is None or normalized_storage_mode(project, [asset for asset in library.get("assets", []) if asset.get("project_id") == project.get("id")]) != "assets":
                self.send_json({"error": "请先选择保存图片并分类"}, 409)
                return
            source_path = ASSETS_DIR / Path(str(target.get("filename") or "")).name
            if not source_path.exists():
                self.send_json({"error": "原图片文件不存在"}, 404)
                return
            if target.get("group_id"):
                original_name = Path(str(project.get("source_url", "")).removeprefix("/media/originals/")).name
                original_path = ORIGINALS_DIR / original_name
                if original_path.suffix.lower() not in {".pptx", ".pptm"} or not original_path.exists():
                    self.send_json({"error": "找不到原始 PPT，无法按组合结构拆散"}, 404)
                    return
                try:
                    extracted = extract_group_assets(
                        original_path,
                        str(project.get("id")),
                        str(project.get("style") or ""),
                        int(target.get("source_page", 0) or 0),
                        str(target.get("group_id")),
                    )
                    existing_children = [asset for asset in library.get("assets", []) if asset.get("parent_asset_id") == asset_id]
                    existing_keys = {str(asset.get("group_member_key")) for asset in existing_children}
                    restored_ids = []
                    for child in existing_children:
                        if child.get("excluded"):
                            child["excluded"] = False
                            child["category"] = "待确认"
                            child["object_type"] = ""
                            child["page_types"] = ["other"]
                            child["category_confidence"] = 0
                            child["classification_source"] = "stored-group"
                            sync_asset_library_scope(child)
                            restored_ids.append(child["id"])
                    child_assets = []
                    for index, child in enumerate(extracted, start=1):
                        if child.get("group_member_key") in existing_keys:
                            (ASSETS_DIR / Path(str(child.get("filename") or "")).name).unlink(missing_ok=True)
                            continue
                        child.update({
                            "manual_split": True,
                            "manual_target": False,
                            "parent_asset_id": asset_id,
                            "split_index": index,
                        })
                        child_assets.append(child)
                    all_child_ids = [asset["id"] for asset in existing_children] + [asset["id"] for asset in child_assets]
                    target["split_child_ids"] = list(dict.fromkeys(all_child_ids))
                    target["is_split"] = bool(target["split_child_ids"])
                    if child_assets or restored_ids:
                        library["assets"] = child_assets + library.get("assets", [])
                        refresh_project_counts(project, library.get("assets", []))
                    write_library(library)
                    self.send_json({
                        "asset": target,
                        "assets": child_assets,
                        "count": len(child_assets),
                        "existing_count": len(existing_children),
                        "restored_asset_ids": restored_ids,
                    }, 201 if child_assets else 200)
                except Exception as error:
                    self.send_json({"error": f"按 PPT 组合拆散失败：{error}"}, 500)
                return
            self.send_json({"error": "这张图片不是 PPT 组合，不能拆散"}, 400)
            return
            try:
                from PIL import Image

                with Image.open(source_path) as source:
                    image = source.convert("RGB")
                    image_width, image_height = image.size
                    sample_width = min(420, image_width)
                    sample_height = min(420, image_height)
                    sample = image.copy()
                    sample.thumbnail((sample_width, sample_height))
                    pixels = sample.load()
                    sw, sh = sample.size

                    def white_ratio_at(axis: str, index: int) -> float:
                        total = sh if axis == "x" else sw
                        white = 0
                        for offset in range(total):
                            px = pixels[index, offset] if axis == "x" else pixels[offset, index]
                            if min(px) >= 232 and max(px) - min(px) <= 18:
                                white += 1
                        return white / max(1, total)

                    def runs(axis: str, length: int) -> list[tuple[int, int]]:
                        minimum = max(2, round(length * 0.008))
                        found: list[tuple[int, int]] = []
                        start = None
                        for index in range(length):
                            if white_ratio_at(axis, index) >= 0.86:
                                start = index if start is None else start
                            elif start is not None:
                                if index - start >= minimum:
                                    found.append((start, index))
                                start = None
                        if start is not None and length - start >= minimum:
                            found.append((start, length))
                        return found

                    x_gaps = runs("x", sw)
                    y_gaps = runs("y", sh)
                    x_cuts = [round(((start + end) / 2) / max(1, sw) * image_width) for start, end in x_gaps if start > sw * 0.05 and end < sw * 0.95]
                    y_cuts = [round(((start + end) / 2) / max(1, sh) * image_height) for start, end in y_gaps if start > sh * 0.05 and end < sh * 0.95]
                    x_boundaries = [0] + sorted(set(x_cuts)) + [image_width]
                    y_boundaries = [0] + sorted(set(y_cuts)) + [image_height]
                    boxes = []
                    for row in range(len(y_boundaries) - 1):
                        for column in range(len(x_boundaries) - 1):
                            left, right = x_boundaries[column], x_boundaries[column + 1]
                            top, bottom = y_boundaries[row], y_boundaries[row + 1]
                            if right - left >= image_width * 0.12 and bottom - top >= image_height * 0.12:
                                boxes.append((left, top, right, bottom))
                    if len(boxes) < 2:
                        self.send_json({"error": "没有检测到清晰的图片分隔线，请在大图上手动框选"}, 400)
                        return
                    child_assets = []
                    for index, (left, top, right, bottom) in enumerate(boxes, start=1):
                        child_id = uuid.uuid4().hex
                        filename = f"{child_id}.png"
                        destination = ASSETS_DIR / filename
                        image.crop((left, top, right, bottom)).save(destination, format="PNG", optimize=True)
                        child_assets.append({
                            "id": child_id,
                            "project_id": target.get("project_id"),
                            "filename": filename,
                            "url": f"/media/assets/{filename}",
                            "source_page": target.get("source_page"),
                            "source_name": target.get("source_name"),
                            "style": target.get("style", ""),
                            "category": "待确认",
                            "category_confidence": 0,
                            "classification_source": "manual-split",
                            "excluded": False,
                            "manual_target": False,
                            "manual_split": True,
                            "parent_asset_id": asset_id,
                            "split_index": index,
                            "region": {
                                "x": round(left / image_width, 6),
                                "y": round(top / image_height, 6),
                                "width": round((right - left) / image_width, 6),
                                "height": round((bottom - top) / image_height, 6),
                            },
                            "content_hash": hashlib.sha256(destination.read_bytes()).hexdigest(),
                            "tags": [],
                        })
                    target["split_child_ids"] = [asset["id"] for asset in child_assets]
                    target["is_composite"] = True
                    library["assets"] = child_assets + library.get("assets", [])
                    project_assets = library.get("assets", [])
                    refresh_project_counts(project, project_assets)
                    write_library(library)
            except Exception as error:
                self.send_json({"error": f"拆散组合图片失败：{error}"}, 500)
                return
            self.send_json({"asset": target, "assets": child_assets, "count": len(child_assets)}, 201)
            return
        region_match = re.fullmatch(r"/api/projects/([^/]+)/slides/(\d+)/regions", parsed.path)
        if region_match:
            project_id = region_match.group(1)
            slide_number = int(region_match.group(2))
            try:
                payload = self.read_json()
                x = float(payload.get("x"))
                y = float(payload.get("y"))
                width = float(payload.get("width"))
                height = float(payload.get("height"))
            except (TypeError, ValueError, OverflowError) as error:
                self.send_json({"error": f"区域坐标无效：{error}"}, 400)
                return
            if not all(isfinite(value) for value in (x, y, width, height)):
                self.send_json({"error": "区域坐标必须是有限数字"}, 400)
                return
            x = max(0.0, min(1.0, x))
            y = max(0.0, min(1.0, y))
            width = max(0.0, min(1.0 - x, width))
            height = max(0.0, min(1.0 - y, height))
            if width < 0.01 or height < 0.01:
                self.send_json({"error": "请框选更大的图片区域"}, 400)
                return
            with VISION_LOCK:
                active = next((job for job in VISION_JOBS.values() if job.get("project_id") == project_id and job.get("status") in {"queued", "running", "paused"}), None)
            if active is not None:
                self.send_json({"error": "识别任务运行期间不能新增标记区域"}, 409)
                return
            library = read_library()
            project = next((item for item in library.get("projects", []) if item.get("id") == project_id), None)
            slide = next((item for item in (project or {}).get("slides", []) if int(item.get("number", 0) or 0) == slide_number and not item.get("deleted")), None)
            project_assets = [asset for asset in library.get("assets", []) if asset.get("project_id") == project_id]
            if project is None or slide is None:
                self.send_json({"error": "没有找到方案页面"}, 404)
                return
            if normalized_storage_mode(project, project_assets) != "assets":
                self.send_json({"error": "请先选择保存图片并分类"}, 409)
                return
            preview_url = str(slide.get("preview_url") or "")
            if not preview_url.startswith("/media/previews/"):
                self.send_json({"error": "这一页没有可用的大图预览"}, 400)
                return
            preview_path = PREVIEWS_DIR / Path(urlparse(preview_url).path.removeprefix("/media/previews/")).name
            if not preview_path.exists():
                self.send_json({"error": "大图预览文件不存在"}, 404)
                return
            try:
                from PIL import Image

                with Image.open(preview_path) as source:
                    image = source.convert("RGB")
                    image_width, image_height = image.size
                    left = max(0, min(image_width - 1, round(x * image_width)))
                    top = max(0, min(image_height - 1, round(y * image_height)))
                    right = max(left + 1, min(image_width, round((x + width) * image_width)))
                    bottom = max(top + 1, min(image_height, round((y + height) * image_height)))
                    if right - left < 8 or bottom - top < 8:
                        self.send_json({"error": "框选区域太小，请重新标记"}, 400)
                        return
                    cropped = image.crop((left, top, right, bottom))
                    asset_id = uuid.uuid4().hex
                    region_id = uuid.uuid4().hex
                    filename = f"{asset_id}.png"
                    destination = ASSETS_DIR / filename
                    cropped.save(destination, format="PNG", optimize=True)
                    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
            except Exception as error:
                self.send_json({"error": f"裁剪大图区域失败：{error}"}, 500)
                return
            region = {
                "id": region_id,
                "asset_id": asset_id,
                "x": round(x, 6),
                "y": round(y, 6),
                "width": round(width, 6),
                "height": round(height, 6),
                "created_at": now_iso(),
            }
            regions = [item for item in (slide.get("manual_regions") or []) if isinstance(item, dict) and item.get("id")]
            regions.append(region)
            slide["manual_regions"] = regions
            slide["manual_region_count"] = len(regions)
            source_name = Path(str(project.get("source_url", ""))).name or str(project.get("name") or "方案")
            asset = {
                "id": asset_id,
                "project_id": project_id,
                "filename": filename,
                "url": f"/media/assets/{filename}",
                "source_page": slide_number,
                "source_name": source_name,
                "style": project.get("style", ""),
                "category": "待确认",
                "category_confidence": 0,
                "classification_source": "manual-region",
                "excluded": False,
                "manual_target": False,
                "manual_region": True,
                "region_id": region_id,
                "region": {key: region[key] for key in ("x", "y", "width", "height")},
                "content_hash": digest,
                "tags": [],
            }
            library.setdefault("assets", []).insert(0, asset)
            refresh_project_counts(project, library.get("assets", []))
            write_library(library)
            self.send_json({"project_id": project_id, "slide": slide, "asset": asset, "region": region}, 201)
            return
        if parsed.path == "/api/assets/bulk-delete":
            try:
                payload = self.read_json()
            except ValueError as error:
                self.send_json({"error": str(error)}, 400)
                return
            raw_ids = payload.get("asset_ids", [])
            if not isinstance(raw_ids, list):
                self.send_json({"error": "asset_ids 必须是数组"}, 400)
                return
            asset_ids = list(dict.fromkeys(str(asset_id) for asset_id in raw_ids if asset_id))
            if not asset_ids or len(asset_ids) > 500:
                self.send_json({"error": "一次请选择 1 到 500 张图片"}, 400)
                return
            library = read_library()
            selected_ids = set(asset_ids)
            targets = [asset for asset in library.get("assets", []) if asset.get("id") in selected_ids and not asset.get("excluded")]
            if not targets:
                self.send_json({"error": "没有找到可删除的图片"}, 404)
                return
            project_ids = {asset.get("project_id") for asset in targets}
            with VISION_LOCK:
                active = next((job for job in VISION_JOBS.values() if job.get("project_id") in project_ids and job.get("status") in {"queued", "running", "paused"}), None)
            if active is not None:
                self.send_json({"error": "识别任务运行期间不能批量删除图片"}, 409)
                return
            for asset in targets:
                asset.update({
                    "category": "待确认",
                    "subcategory": "",
                    "object_type": "",
                    "page_types": ["other"],
                    "category_confidence": 0,
                    "classification_source": "manual-delete",
                    "classification_reason": "手工批量删除",
                    "excluded": True,
                    "classified_at": now_iso(),
                })
                sync_asset_library_scope(asset)
                asset.pop("classification_error", None)
                remember_manual_asset_exclusion(library, asset)
            prune_composition_sources(library)
            for project in library.get("projects", []):
                if project.get("id") in project_ids:
                    refresh_project_counts(project, library.get("assets", []))
            write_library(library)
            self.send_json({"count": len(targets), "asset_ids": [asset["id"] for asset in targets], "recoverable": True})
            return
        reset_match = re.fullmatch(r"/api/projects/([^/]+)/recognition/reset", parsed.path)
        if reset_match:
            project_id = reset_match.group(1)
            with VISION_LOCK:
                active = next((job for job in VISION_JOBS.values() if job.get("project_id") == project_id and job.get("status") in {"queued", "running", "paused"}), None)
            if active is not None:
                self.send_json({"error": "请先取消正在运行的识别任务", "job_id": active["id"]}, 409)
                return
            library = read_library()
            project = next((item for item in library.get("projects", []) if item.get("id") == project_id), None)
            if project is None:
                self.send_json({"error": "没有找到方案"}, 404)
                return
            project_assets = [asset for asset in library.get("assets", []) if asset.get("project_id") == project_id]
            if normalized_storage_mode(project, project_assets) != "assets":
                self.send_json({"error": "这份方案当前没有保存图片，无需重置图片分类"}, 409)
                return
            for asset in project_assets:
                asset.update({
                    "category": "待确认",
                    "subcategory": "",
                    "object_type": "",
                    "page_types": ["other"],
                    "category_confidence": 0,
                    "classification_source": "stored",
                    "excluded": False,
                })
                sync_asset_library_scope(asset)
                for key in ("classification_reason", "classification_error", "classified_at", "recognition_draft", "review_state"):
                    asset.pop(key, None)
            for slide in project.get("slides", []):
                route_effect_page_assets(project, slide, library.get("assets", []))
            prune_composition_sources(library)
            pending_count = len(recognition_candidates(library, project, pending_only=True))
            project["recognition"] = {"status": "stored", "provider": None, "completed": 0, "total": pending_count, "pending": pending_count}
            refresh_project_counts(project, library.get("assets", []))
            write_library(library)
            self.send_json({"project": project})
            return
        if parsed.path.startswith("/api/jobs/") and parsed.path.endswith("/pause"):
            job_id = Path(parsed.path.removeprefix("/api/jobs/").removesuffix("/pause")).name
            with VISION_LOCK:
                job = VISION_JOBS.get(job_id)
                if job is not None and job.get("status") in {"queued", "running"}:
                    job["pause_requested"] = True
            if job is None:
                self.send_json({"error": "没有找到任务"}, 404)
            elif job.get("status") not in {"queued", "running"}:
                self.send_json({"error": "当前任务不能暂停"}, 409)
            else:
                self.send_json({"ok": True, "job_id": job_id, "status": "pausing"})
            return
        if parsed.path.startswith("/api/jobs/") and parsed.path.endswith("/resume"):
            job_id = Path(parsed.path.removeprefix("/api/jobs/").removesuffix("/resume")).name
            with VISION_LOCK:
                job = VISION_JOBS.get(job_id)
                options_available = job_id in VISION_JOB_OPTIONS
                active = next((item for item in VISION_JOBS.values() if item.get("id") != job_id and item.get("project_id") == (job or {}).get("project_id") and item.get("status") in {"queued", "running", "paused"}), None)
                if job is not None and job.get("status") == "paused" and options_available and active is None:
                    job.update({"status": "queued", "pause_requested": False, "cancel_requested": False, "error": None})
            if job is None:
                self.send_json({"error": "没有找到任务"}, 404)
            elif job.get("status") != "queued":
                if not options_available:
                    self.send_json({"error": "服务已重启，请重新开始这一批识别"}, 409)
                elif active is not None:
                    self.send_json({"error": "这个方案已有识别任务正在运行", "job_id": active["id"]}, 409)
                else:
                    self.send_json({"error": "当前任务不能继续"}, 409)
            else:
                threading.Thread(target=run_recognition_job, args=(job_id,), daemon=True).start()
                self.send_json({"ok": True, "job_id": job_id, "status": "queued"}, 202)
            return
        if parsed.path.startswith("/api/jobs/") and parsed.path.endswith("/cancel"):
            job_id = Path(parsed.path.removeprefix("/api/jobs/").removesuffix("/cancel")).name
            with VISION_LOCK:
                job = VISION_JOBS.get(job_id)
                if job is not None:
                    job["cancel_requested"] = True
                    if job.get("status") == "paused":
                        job["status"] = "cancelled"
                        VISION_JOB_OPTIONS.pop(job_id, None)
            if job is None:
                self.send_json({"error": "没有找到任务"}, 404)
            else:
                self.send_json({"ok": True, "job_id": job_id})
            return
        template_match = re.fullmatch(r"/api/projects/([^/]+)/template-recognition", parsed.path)
        if template_match:
            project_id = template_match.group(1)
            with VISION_LOCK:
                active = next((job for job in VISION_JOBS.values() if job.get("project_id") == project_id and job.get("status") in {"queued", "running", "paused"}), None)
            if active is not None:
                self.send_json({"error": "请先完成或取消当前识别任务", "job_id": active["id"]}, 409)
                return
            library = read_library()
            project = next((item for item in library.get("projects", []) if item.get("id") == project_id), None)
            if project is None:
                self.send_json({"error": "没有找到方案"}, 404)
                return
            project_assets = [asset for asset in library.get("assets", []) if asset.get("project_id") == project_id]
            if normalized_storage_mode(project, project_assets) != "template":
                self.send_json({"error": "请先选择保存方案模板"}, 409)
                return
            source_name = Path(str(project.get("source_url", "")).removeprefix("/media/originals/")).name
            source_path = ORIGINALS_DIR / source_name
            if not source_path.exists():
                self.send_json({"error": "原方案文件不存在，无法识别模板"}, 404)
                return
            try:
                selected_numbers = normalize_project_slide_numbers(project, project.get("template_page_numbers"))
                profile = extract_template_profile(source_path, slide_numbers=selected_numbers, assets=project_assets)
            except Exception as error:
                self.send_json({"error": f"模板识别失败：{error}"}, 500)
                return
            visible_numbers = {int(slide.get("number")) for slide in project.get("slides", []) if slide.get("number") is not None and not slide.get("deleted")}
            template_numbers = [int(item.get("number")) for item in profile.get("slides", []) if item.get("number") is not None and int(item.get("number")) in visible_numbers]
            labels_by_number = {
                int(slide.get("number")): str((slide.get("classification") or {}).get("label") or "待确认")
                for slide in project.get("slides", [])
                if slide.get("number") is not None
            }
            for slide_profile in profile.get("slides", []):
                slide_profile["page_label"] = labels_by_number.get(int(slide_profile.get("number", 0) or 0), "待确认")
            project["template_profile"] = profile
            project["template_page_numbers"] = template_numbers
            project["template_saved"] = True
            project["template_learned"] = True
            project["storage_mode"] = "template"
            project["template_recognition"] = {
                "status": "completed",
                "provider": "layout",
                "completed": len(template_numbers),
                "total": len(template_numbers),
                "source": profile.get("source"),
                "updated_at": now_iso(),
            }
            project["recognition"] = {"status": "template", "provider": None, "completed": 0, "total": 0}
            refresh_project_counts(project, library.get("assets", []))
            write_library(library)
            self.send_json({"project": project, "template_recognition": project["template_recognition"]})
            return
        slide_recognition_match = re.fullmatch(r"/api/projects/([^/]+)/slides/(\d+)/recognize/(local|cloud)", parsed.path)
        if slide_recognition_match:
            project_id = slide_recognition_match.group(1)
            slide_number = int(slide_recognition_match.group(2))
            provider = slide_recognition_match.group(3)
            library = read_library()
            project = next((item for item in library.get("projects", []) if item.get("id") == project_id), None)
            slide = next((item for item in (project or {}).get("slides", []) if int(item.get("number", 0) or 0) == slide_number and not item.get("deleted")), None)
            if project is None or slide is None:
                self.send_json({"error": "没有找到方案页面"}, 404)
                return
            all_project_assets = [asset for asset in library.get("assets", []) if asset.get("project_id") == project_id]
            if normalized_storage_mode(project, all_project_assets) != "assets":
                self.send_json({"error": "请先选择保存图片并分类"}, 409)
                return
            project_assets = recognition_candidates(library, project, slide_number)
            if not project_assets:
                message = "效果图页图片已归入风格档案，无需识别" if slide_is_effect_page(slide) else "这一页没有可识别的图片"
                self.send_json({"error": message}, 400)
                return
            try:
                options = self.read_json()
            except ValueError as error:
                self.send_json({"error": str(error)}, 400)
                return
            if provider == "local":
                status = get_local_vision_status()
                if not status["available"]:
                    self.send_json({"error": status["reason"], "local": status}, 503)
                    return
            else:
                try:
                    resolve_cloud_options(options)
                except ValueError as error:
                    self.send_json({"error": str(error)}, 400)
                    return
            with VISION_LOCK:
                active = next((job for job in VISION_JOBS.values() if job.get("project_id") == project_id and job.get("status") in {"queued", "running", "paused"}), None)
            if active is not None:
                self.send_json({"error": "这个方案已有识别任务正在运行", "job_id": active["id"]}, 409)
                return
            job_id = uuid.uuid4().hex
            with VISION_LOCK:
                VISION_JOBS[job_id] = {
                    "id": job_id,
                    "project_id": project_id,
                    "slide_number": slide_number,
                    "provider": provider,
                    "status": "queued",
                    "total": len(project_assets),
                    "completed": 0,
                    "errors": 0,
                    "excluded": 0,
                    "cancel_requested": False,
                    "pause_requested": False,
                    "pending_only": False,
                    "scope": "slide",
                    "_candidate_ids": [asset["id"] for asset in project_assets],
                    "_completed_ids": [],
                }
                VISION_JOB_OPTIONS[job_id] = dict(options)
            threading.Thread(target=run_recognition_job, args=(job_id,), daemon=True).start()
            self.send_json({"job_id": job_id, "provider": provider, "slide_number": slide_number, "total": len(project_assets)}, 202)
            return
        recognition_match = re.fullmatch(r"/api/projects/([^/]+)/recognize/(local|cloud)", parsed.path)
        legacy_match = re.fullmatch(r"/api/projects/([^/]+)/classify", parsed.path)
        if recognition_match or legacy_match:
            project_id = (recognition_match or legacy_match).group(1)
            provider = recognition_match.group(2) if recognition_match else "local"
            raw_limit = parse_qs(parsed.query).get("limit", [None])[0]
            try:
                limit = int(raw_limit) if raw_limit is not None else None
            except ValueError:
                self.send_json({"error": "limit 必须是整数"}, 400)
                return
            if limit is not None and not 1 <= limit <= 50:
                self.send_json({"error": "limit 必须在 1 到 50 之间"}, 400)
                return
            library = read_library()
            project = next((item for item in library.get("projects", []) if item.get("id") == project_id), None)
            if project is None:
                self.send_json({"error": "没有找到方案"}, 404)
                return
            project_assets = [asset for asset in library.get("assets", []) if asset.get("project_id") == project_id]
            if normalized_storage_mode(project, project_assets) != "assets":
                self.send_json({"error": "这份方案当前只学习排版，不保存图片，不能启动图片识别"}, 409)
                return
            try:
                options = self.read_json()
            except ValueError as error:
                self.send_json({"error": str(error)}, 400)
                return
            pending_only = options.get("pending_only", recognition_match is not None) is not False
            if provider == "local":
                status = get_local_vision_status()
                if not status["available"]:
                    self.send_json({"error": status["reason"], "local": status}, 503)
                    return
            else:
                try:
                    resolve_cloud_options(options)
                except ValueError as error:
                    self.send_json({"error": str(error)}, 400)
                    return
            with VISION_LOCK:
                active = next((job for job in VISION_JOBS.values() if job.get("project_id") == project_id and job.get("status") in {"queued", "running", "paused"}), None)
            if active is not None:
                self.send_json({"error": "这个方案已有识别任务正在运行", "job_id": active["id"]}, 409)
                return
            candidates = recognition_candidates(library, project, pending_only=pending_only)
            if limit is not None:
                candidates = candidates[:limit]
            if not candidates:
                message = "没有待确认图片" if pending_only else "这个方案没有可识别的图片"
                self.send_json({"error": message}, 409)
                return
            job_id = uuid.uuid4().hex
            with VISION_LOCK:
                VISION_JOBS[job_id] = {
                    "id": job_id,
                    "project_id": project_id,
                    "provider": provider,
                    "status": "queued",
                    "total": len(candidates),
                    "completed": 0,
                    "errors": 0,
                    "excluded": 0,
                    "cancel_requested": False,
                    "pause_requested": False,
                    "pending_only": pending_only,
                    "limit": limit,
                    "scope": "project",
                    "_candidate_ids": [asset["id"] for asset in candidates],
                    "_completed_ids": [],
                }
                VISION_JOB_OPTIONS[job_id] = dict(options)
            threading.Thread(target=run_recognition_job, args=(job_id,), daemon=True).start()
            self.send_json({"job_id": job_id, "provider": provider, "total": len(candidates), "pending_only": pending_only}, 202)
            return
        if parsed.path != "/api/upload":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        try:
            with VISION_LOCK:
                active = next((job for job in VISION_JOBS.values() if job.get("status") in {"queued", "running", "paused"}), None)
            if active is not None:
                self.send_json({"error": "识别任务运行期间不能导入新方案"}, 409)
                return
            content_length = int(self.headers.get("Content-Length", "0"))
            try:
                validate_upload_size(content_length)
            except ValueError as error:
                self.send_json({"error": str(error)}, 413)
                return
            fields, files = parse_multipart(self.headers.get("Content-Type", ""), self.rfile.read(content_length))
            if "file" not in files:
                self.send_json({"error": "没有收到文件"}, 400)
                return
            file_item = files["file"]
            style = str(fields.get("style", "未指定风格") or "未指定风格").strip()[:80]
            original_name = safe_name(str(file_item.get("filename") or "方案文件"))
            suffix = Path(original_name).suffix.lower()
            if suffix not in {".pptx", ".pptm", ".pdf"}:
                self.send_json({"error": "第一版支持 .pptx、.pptm 和 .pdf 文件"}, 400)
                return
            project_id = uuid.uuid4().hex
            saved_name = f"{project_id}_{original_name}"
            original_path = ORIGINALS_DIR / saved_name
            created_artifacts: list[Path] = [original_path]
            before_assets = set(ASSETS_DIR.glob("*")) if ASSETS_DIR.exists() else set()
            before_previews = set(PREVIEWS_DIR.glob("*")) if PREVIEWS_DIR.exists() else set()
            try:
                original_path.write_bytes(bytes(file_item["data"]))
                result = process_file(original_path, project_id, style)
                created_artifacts.extend(path for path in ASSETS_DIR.glob("*") if path not in before_assets)
                created_artifacts.extend(path for path in PREVIEWS_DIR.glob("*") if path not in before_previews)
                project = {
                "id": project_id,
                "name": original_name,
                "created_at": now_iso(),
                "style": style,
                "source_url": f"/media/originals/{saved_name}",
                "storage_mode": "pending",
                "assets_saved": False,
                "template_learned": False,
                "template_saved": False,
                "template_recognition": {"status": "idle", "provider": "layout", "completed": 0, "total": len(result["slides"])},
                "template_page_numbers": [slide.get("number") for slide in result["slides"]],
                "asset_page_numbers": [slide.get("number") for slide in result["slides"]],
                "page_scope_version": 1,
                "embedded_asset_version": EMBEDDED_ASSET_VERSION,
                "slide_count": len(result["slides"]),
                "asset_count": 0,
                "total_asset_count": 0,
                "excluded_asset_count": 0,
                "excluded_logo_count": 0,
                "recognition": {"status": "stored", "provider": None, "completed": 0, "total": 0},
                "style_profile": result["style_profile"],
                "template_profile": result.get("template_profile", build_template_profile({"slides": result["slides"], "source_url": saved_name})),
                "slides": result["slides"],
                }
                library = read_library()
                apply_import_page_naming(library, project)
                library["projects"].insert(0, project)
                library["assets"] = result["assets"] + library.get("assets", [])
                deduplicate_library_assets(library)
                write_library(library)
                self.send_json({"project": project, "assets": result["assets"]})
            except Exception:
                created_artifacts.extend(path for path in ASSETS_DIR.glob("*") if path not in before_assets)
                created_artifacts.extend(path for path in PREVIEWS_DIR.glob("*") if path not in before_previews)
                cleanup_upload_artifacts(created_artifacts)
                raise
        except Exception as error:
            traceback.print_exc()
            self.send_json({"error": f"处理失败：{error}"}, 500)

    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        prefix_match = re.fullmatch(r"/api/page-name-prefixes/([^/]+)", parsed.path)
        if prefix_match:
            try:
                payload = self.read_json()
                library = read_library()
                prefix = rename_page_name_prefix(library, prefix_match.group(1), str(payload.get("name") or ""))
                write_library(library)
                self.send_json({"prefix": prefix, "page_name_prefixes": library.get("page_name_prefixes", [])})
            except (ValueError, OSError, json.JSONDecodeError) as error:
                self.send_json({"error": f"分页类目修改失败：{error}"}, 400)
            return
        storage_match = re.fullmatch(r"/api/projects/([^/]+)/storage-mode", parsed.path)
        if storage_match:
            project_id = storage_match.group(1)
            try:
                updates = self.read_json()
                mode = str(updates.get("mode") or "").strip().lower()
                with VISION_LOCK:
                    active = next((job for job in VISION_JOBS.values() if job.get("project_id") == project_id and job.get("status") in {"queued", "running", "paused"}), None)
                if active is not None:
                    self.send_json({"error": "识别任务运行期间不能切换方案储存方式"}, 409)
                    return
                library = read_library()
                project = next((item for item in library.get("projects", []) if item.get("id") == project_id), None)
                if project is None:
                    self.send_json({"error": "没有找到方案"}, 404)
                    return
                assets = set_project_storage_mode(library, project, mode, updates.get("slide_numbers"))
                if mode == "template" and not library.get("composition_template_project_id"):
                    if any(page.get("project_id") == project_id for page in library.get("composition", [])):
                        library["composition_template_project_id"] = project_id
                write_library(library)
                self.send_json({"project": project, "assets": assets})
            except (ValueError, OSError) as error:
                self.send_json({"error": f"方案储存方式切换失败：{error}"}, 400)
            return
        slide_match = re.fullmatch(r"/api/projects/([^/]+)/slides/(\d+)", parsed.path)
        if slide_match:
            project_id = slide_match.group(1)
            slide_number = int(slide_match.group(2))
            try:
                updates = self.read_json()
                library = read_library()
                project = next((item for item in library.get("projects", []) if item.get("id") == project_id), None)
                slide = next((item for item in (project or {}).get("slides", []) if item.get("number") == slide_number), None)
                if project is None or slide is None:
                    self.send_json({"error": "没有找到页面"}, 404)
                    return
                if updates.get("restore"):
                    with VISION_LOCK:
                        active = next((job for job in VISION_JOBS.values() if job.get("project_id") == project_id and job.get("status") in {"queued", "running", "paused"}), None)
                    if active is not None:
                        self.send_json({"error": "识别任务运行期间不能恢复方案页面"}, 409)
                        return
                    restored = bool(slide.get("deleted"))
                    slide["deleted"] = False
                    slide.pop("deleted_at", None)
                    template_numbers = {
                        int(number)
                        for number in (project.get("template_page_numbers") or [])
                        if str(number).isdigit()
                    }
                    template_numbers.add(slide_number)
                    project["template_page_numbers"] = sorted(template_numbers)
                    project["slide_count"] = sum(1 for item in project.get("slides", []) if not item.get("deleted"))
                    refresh_project_counts(project, library.get("assets", []))
                    write_library(library)
                    self.send_json({"project": project, "slide": slide, "restored": restored})
                    return
                if slide.get("deleted"):
                    self.send_json({"error": "页面已删除，请先恢复页面"}, 409)
                    return
                candidate_action = str(updates.get("candidate_action") or "").strip()
                if candidate_action == "approve":
                    approve_page_name_candidate(library, project, slide, updates)
                elif candidate_action == "reject":
                    reject_page_name_candidate(slide)
                elif candidate_action:
                    raise ValueError("不支持的候选审核操作")
                else:
                    classification = updates.get("classification") or {}
                    if updates.get("label") and not classification.get("label"):
                        classification = {**classification, "label": updates.get("label")}
                    save_manual_page_name(library, project, slide, classification)
                if slide_is_effect_page(slide):
                    route_effect_page_assets(project, slide, library.get("assets", []))
                    repair_effect_page_assets(library)
                else:
                    unroute_effect_page_assets(project, slide, library.get("assets", []))
                prune_asset_page_numbers_for_roles(project)
                refresh_project_counts(project, library.get("assets", []))
                prune_composition_sources(library)
                write_library(library)
                self.send_json({"project_id": project_id, "slide": slide})
            except (ValueError, json.JSONDecodeError) as error:
                self.send_json({"error": f"页面分类保存失败：{error}"}, 400)
            return
        if not parsed.path.startswith("/api/assets/"):
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        asset_id = Path(parsed.path.removeprefix("/api/assets/")).name
        try:
            length = int(self.headers.get("Content-Length", "0"))
            updates = json.loads(self.rfile.read(length).decode("utf-8"))
            library = read_library()
            target = next((asset for asset in library.get("assets", []) if asset["id"] == asset_id), None)
            if target is None:
                self.send_json({"error": "没有找到图片"}, 404)
                return
            target_project = next((item for item in library.get("projects", []) if item.get("id") == target.get("project_id")), None)
            target_slide = next((item for item in (target_project or {}).get("slides", []) if int(item.get("number", 0) or 0) == int(target.get("source_page", 0) or 0)), None)
            requested_category = str(updates.get("category") or "").strip()
            if canonical_category(requested_category) == STYLE_REFERENCE_CATEGORY and not slide_is_effect_page(target_slide or {}):
                self.send_json({"error": "只有人工确认的效果图页才能分类为空间效果图"}, 409)
                return
            with VISION_LOCK:
                active = next((job for job in VISION_JOBS.values() if job.get("project_id") == target.get("project_id") and job.get("status") in {"queued", "running", "paused"}), None)
            if active is not None:
                self.send_json({"error": "识别任务运行期间不能修改图片"}, 409)
                return
            if updates.get("excluded"):
                excluded_category = str(updates.get("category") or target.get("category") or "")
                target["category"] = excluded_category or "待确认"
                target["object_type"] = ""
                target["page_types"] = ["other"]
                target["category_confidence"] = 0
                target["classification_source"] = "manual-delete"
                target["classification_reason"] = "手工删除图片"
                target["classified_at"] = now_iso()
                target["excluded"] = True
                target.pop("recognition_draft", None)
                target.pop("review_state", None)
                remember_manual_asset_exclusion(library, target)
                sync_asset_library_scope(target)
                project = next((item for item in library.get("projects", []) if item.get("id") == target.get("project_id")), None)
                if project is not None:
                    refresh_project_counts(project, library.get("assets", []))
                prune_composition_sources(library)
                write_library(library)
                self.send_json({"removed": True, "asset_id": asset_id, "asset": target})
                return
            taxonomy_changed = any(key in updates for key in ("category", "subcategory", "object_type", "page_types"))
            if target.get("review_state") == "pending" and taxonomy_changed:
                draft = dict(target.get("recognition_draft") or {})
                for key in ("category", "subcategory", "object_type", "page_types"):
                    if key in updates:
                        draft[key] = updates[key]
                draft_asset = dict(target)
                draft_asset.update(draft)
                ensure_asset_taxonomy(
                    draft_asset,
                    reset_page_types="page_types" not in updates,
                    library=library,
                    project=target_project,
                )
                draft.update({
                    "category": draft_asset.get("category") or "待确认",
                    "subcategory": str(draft_asset.get("subcategory") or "")[:120],
                    "object_type": draft_asset.get("object_type") or "",
                    "page_types": list(draft_asset.get("page_types") or []),
                    "category_confidence": float(draft.get("category_confidence", 0) or 0),
                    "classification_source": "manual-draft",
                    "classified_at": now_iso(),
                })
                if "category" in updates:
                    draft["excluded"] = canonical_category(str(draft["category"] or "")) == "公司Logo"
                target["recognition_draft"] = draft
                sync_asset_library_scope(target)
                write_library(library)
                self.send_json({"asset": target, "review_state": "pending"})
                return
            for key in ("category", "subcategory", "object_type", "page_types", "tags", "excluded"):
                if key in updates:
                    target[key] = updates[key]
            if updates.get("excluded") is False:
                target["category_confidence"] = 0
                target["classification_source"] = "stored"
                target.pop("classification_reason", None)
                target.pop("classified_at", None)
            if apply_non_material_asset_policy(target, updates):
                project = target_project
                if project is not None:
                    refresh_project_counts(project, library.get("assets", []))
                prune_composition_sources(library)
                write_library(library)
                self.send_json({"asset": target})
                return
            ensure_asset_taxonomy(
                target,
                reset_page_types=taxonomy_changed and "page_types" not in updates,
                library=library,
                project=target_project,
            )
            if taxonomy_changed:
                target["classification_source"] = "manual"
                target["classification_reason"] = "人工纠正图片分类"
                target["classified_at"] = now_iso()
                if target_project is not None:
                    remember_manual_asset_classification(library, target_project, target)
            sync_asset_library_scope(target)
            project = target_project
            if project is not None:
                refresh_project_counts(project, library.get("assets", []))
            prune_composition_sources(library)
            write_library(library)
            self.send_json({"asset": target})
        except Exception as error:
            self.send_json({"error": f"保存失败：{error}"}, 400)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        region_match = re.fullmatch(r"/api/projects/([^/]+)/slides/(\d+)/regions/([A-Za-z0-9_-]+)", parsed.path)
        if region_match:
            project_id = region_match.group(1)
            slide_number = int(region_match.group(2))
            region_id = region_match.group(3)
            with VISION_LOCK:
                active = next((job for job in VISION_JOBS.values() if job.get("project_id") == project_id and job.get("status") in {"queued", "running", "paused"}), None)
            if active is not None:
                self.send_json({"error": "识别任务运行期间不能删除标记区域"}, 409)
                return
            library = read_library()
            project = next((item for item in library.get("projects", []) if item.get("id") == project_id), None)
            slide = next((item for item in (project or {}).get("slides", []) if int(item.get("number", 0) or 0) == slide_number), None)
            if project is None or slide is None:
                self.send_json({"error": "没有找到方案页面"}, 404)
                return
            regions = [item for item in (slide.get("manual_regions") or []) if isinstance(item, dict)]
            region = next((item for item in regions if str(item.get("id")) == region_id), None)
            if region is None:
                self.send_json({"error": "没有找到这个标记区域"}, 404)
                return
            asset_id = str(region.get("asset_id") or "")
            target = next((asset for asset in library.get("assets", []) if asset.get("id") == asset_id and asset.get("project_id") == project_id), None)
            if target is not None:
                library["assets"] = [asset for asset in library.get("assets", []) if asset.get("id") != asset_id]
                filename = Path(str(target.get("filename") or "")).name
                if filename:
                    try:
                        (ASSETS_DIR / filename).unlink(missing_ok=True)
                    except OSError:
                        pass
            slide["manual_regions"] = [item for item in regions if str(item.get("id")) != region_id]
            slide["manual_region_count"] = len(slide["manual_regions"])
            refresh_project_counts(project, library.get("assets", []))
            write_library(library)
            self.send_json({"project_id": project_id, "slide": slide, "region_id": region_id, "asset_id": asset_id})
            return
        slide_match = re.fullmatch(r"/api/projects/([^/]+)/slides/(\d+)", parsed.path)
        if not slide_match:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        project_id = slide_match.group(1)
        slide_number = int(slide_match.group(2))
        try:
            with VISION_LOCK:
                active = next((job for job in VISION_JOBS.values() if job.get("project_id") == project_id and job.get("status") in {"queued", "running", "paused"}), None)
            if active is not None:
                self.send_json({"error": "识别任务运行期间不能删除方案页面"}, 409)
                return
            library = read_library()
            project = next((item for item in library.get("projects", []) if item.get("id") == project_id), None)
            slide = next((item for item in (project or {}).get("slides", []) if item.get("number") == slide_number and not item.get("deleted")), None)
            if project is None or slide is None:
                self.send_json({"error": "没有找到页面"}, 404)
                return
            slide["deleted"] = True
            slide["deleted_at"] = now_iso()
            for key in ("template_page_numbers", "asset_page_numbers"):
                project[key] = [number for number in project.get(key, []) if int(number) != slide_number]
            affected = 0
            for asset in library.get("assets", []):
                if asset.get("project_id") != project_id or slide_number not in asset_source_pages(asset):
                    continue
                if len(asset_source_pages(asset)) > 1:
                    affected += 1
                    continue
                asset.update({
                    "category": "待确认",
                    "object_type": "",
                    "page_types": ["other"],
                    "category_confidence": 0,
                    "classification_source": "manual-page-delete",
                    "classification_reason": "手工删除方案页面",
                    "excluded": True,
                    "classified_at": now_iso(),
                })
                sync_asset_library_scope(asset)
                remember_manual_asset_exclusion(library, asset)
                affected += 1
            project["slide_count"] = sum(1 for item in project.get("slides", []) if not item.get("deleted"))
            refresh_project_counts(project, library.get("assets", []))
            prune_composition_sources(library)
            write_library(library)
            self.send_json({"project": project, "slide_number": slide_number, "affected_assets": affected})
        except Exception as error:
            self.send_json({"error": f"删除方案页面失败：{error}"}, 400)

    def do_PUT(self) -> None:
        if self.path != "/api/composition":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        try:
            payload = self.read_json()
            pages = payload.get("pages", [])
            library = read_library()
            template_project_id = str(payload.get("template_project_id") or "").strip()[:80]
            if not template_project_id:
                legacy_ids = {str(page.get("project_id") or "").strip() for page in pages if isinstance(page, dict) and page.get("project_id")}
                if len(legacy_ids) == 1:
                    candidate_id = next(iter(legacy_ids))
                    candidate = next((item for item in library.get("projects", []) if item.get("id") == candidate_id), None)
                    candidate_assets = [asset for asset in library.get("assets", []) if asset.get("project_id") == candidate_id]
                    if candidate is not None and candidate.get("template_saved"):
                        template_project_id = candidate_id
            normalized = normalize_composition_pages(library, template_project_id, pages, auto_suggest=True)
            library["composition"] = normalized
            library["composition_template_project_id"] = template_project_id
            write_library(library)
            self.send_json({"template_project_id": template_project_id, "pages": normalized})
        except (ValueError, TypeError, json.JSONDecodeError) as error:
            self.send_json({"error": f"方案制作保存失败：{error}"}, 400)


def main() -> None:
    host = "127.0.0.1"
    port = 8765
    recovered = recover_missing_assets()
    if recovered:
        print(f"已从原方案恢复 {recovered} 张缺失图片")
    recovered_groups = recover_grouped_assets()
    if recovered_groups:
        print(f"已从原 PPT 组合恢复 {recovered_groups} 张组合 PNG")
    migrate_library()
    recovered_effects = recover_effect_page_assets()
    if recovered_effects:
        print(f"已为效果图页补回 {recovered_effects} 张原 PPT 图片")
    server = ThreadingHTTPServer((host, port), AppHandler)
    print(f"Mur Design 已启动：http://{host}:{port}")
    print(f"资料库位置：{DATA_DIR}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在关闭工作台")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
