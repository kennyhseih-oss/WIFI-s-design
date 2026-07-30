from __future__ import annotations

import re
import unicodedata


ROLE_TERMS = {
    "cover": ("封面", "cover"),
    "story": ("故事线", "story", "concept", "inspiration"),
    "plan": ("平面图", "平面分析", "floor plan", "layout analysis"),
    "render": ("效果图", "效果表现", "render", "visualization"),
    "collage": ("方案拼贴", "软装方案拼贴", "moodboard", "collage"),
    "accessory": ("饰品分析", "配饰分析", "accessory", "styling analysis"),
    "brand": ("家具品牌", "品牌分析", "furniture brand", "brand analysis"),
    "back": ("封底", "thanks", "thank you"),
}

SPACE_TERMS = {
    "客厅": ("客厅", "living room", "living space"),
    "餐厅": ("餐厅", "dining room", "dining space"),
    "主卧": ("主卧", "主卧室", "master bedroom", "primary bedroom"),
    "主卫": ("主卫", "主卧卫生间", "master bathroom", "primary bathroom"),
    "厨房": ("厨房", "kitchen"),
    "卫生间": ("卫生间", "bathroom", "washroom"),
}


def normalize_page_text(value: object) -> str:
    normalized = unicodedata.normalize("NFKC", str(value or "")).lower()
    normalized = "".join(character if character.isalnum() or character.isspace() else " " for character in normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def _semantic_match(value: str, terms_by_key: dict[str, tuple[str, ...]]) -> str:
    normalized = normalize_page_text(value)
    for key, terms in terms_by_key.items():
        if any(normalize_page_text(term) in normalized for term in terms):
            return key
    return ""


def _split_existing_label(label: str, prefixes: list[dict]) -> tuple[dict | None, str]:
    for prefix in sorted(prefixes, key=lambda item: len(str(item.get("name") or "")), reverse=True):
        name = str(prefix.get("name") or "").strip()
        if not name:
            continue
        if bool(prefix.get("allow_without_suffix")) and label == name:
            return prefix, ""
        if label.startswith(f"{name}-"):
            suffix = label[len(name) + 1 :].strip()
            if suffix:
                return prefix, suffix
    return None, ""


def build_page_name_catalog(
    prefixes: list[dict],
    memories: list[dict],
    persisted_labels: set[str],
) -> dict:
    valid_prefixes = [
        dict(item)
        for item in prefixes
        if isinstance(item, dict) and str(item.get("id") or "").strip() and str(item.get("name") or "").strip()
    ]
    prefixes_by_id = {str(item["id"]): item for item in valid_prefixes}
    labels = []
    labels_by_role_space: dict[str, dict[str, str]] = {}
    label_parts: dict[str, dict] = {}

    for raw_label in sorted({str(item or "").strip() for item in persisted_labels if str(item or "").strip()}):
        prefix, suffix = _split_existing_label(raw_label, valid_prefixes)
        if prefix is None:
            continue
        role = _semantic_match(str(prefix.get("name") or ""), ROLE_TERMS)
        space = _semantic_match(suffix, SPACE_TERMS) if suffix else ""
        labels.append(raw_label)
        label_parts[raw_label] = {
            "prefix_id": str(prefix.get("id") or ""),
            "prefix": str(prefix.get("name") or ""),
            "suffix": suffix,
            "role": role,
            "space": space,
        }
        if role:
            labels_by_role_space.setdefault(role, {})[space] = raw_label

    manual_title_aliases: dict[str, str] = {}
    label_set = set(labels)
    for memory in memories:
        if not isinstance(memory, dict):
            continue
        label = str(memory.get("label") or "").strip()
        if label not in label_set:
            continue
        aliases = memory.get("title_aliases")
        if not isinstance(aliases, list):
            continue
        for alias in aliases:
            normalized_alias = normalize_page_text(alias)
            if normalized_alias:
                manual_title_aliases[normalized_alias] = label

    return {
        "labels": labels,
        "prefixes_by_id": prefixes_by_id,
        "labels_by_role_space": labels_by_role_space,
        "label_parts": label_parts,
        "manual_title_aliases": manual_title_aliases,
    }
