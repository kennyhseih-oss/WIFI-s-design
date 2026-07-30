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

ROLE_ORDER = {"render": 0, "collage": 1, "accessory": 2, "brand": 3}
CHAPTER_ORDER = {"cover": 0, "story": 1, "plan": 2, "spaces": 3, "back": 4}


def normalize_page_text(value: object) -> str:
    normalized = unicodedata.normalize("NFKC", str(value or "")).lower()
    normalized = "".join(character if character.isalnum() or character.isspace() else " " for character in normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def _semantic_match(value: str, terms_by_key: dict[str, tuple[str, ...]]) -> str:
    normalized = normalize_page_text(value)
    matches = [
        (len(normalized_term), key)
        for key, terms in terms_by_key.items()
        for term in terms
        if (normalized_term := normalize_page_text(term)) and normalized_term in normalized
    ]
    return max(matches, default=(0, ""))[1]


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


def _decision_chapter(role: str, current_chapter: str) -> str:
    if role in {"cover", "story", "plan", "back"}:
        return role
    if role in ROLE_ORDER:
        return "spaces"
    return current_chapter or "story"


def recognize_page_structure(slides: list[dict], catalog: dict) -> list[dict]:
    decisions = []
    current_chapter = ""
    current_space = ""
    current_role_order = -1

    for slide in slides:
        if not isinstance(slide, dict) or slide.get("deleted"):
            continue
        slide_number = int(slide.get("number", 0) or 0)
        text = str(slide.get("title") or slide.get("text") or "")
        normalized_text = normalize_page_text(text)
        alias_label = (catalog.get("manual_title_aliases") or {}).get(normalized_text, "")
        alias_parts = (catalog.get("label_parts") or {}).get(alias_label, {})
        role = str(alias_parts.get("role") or _semantic_match(text, ROLE_TERMS))
        explicit_space = str(alias_parts.get("space") or _semantic_match(text, SPACE_TERMS))
        proposed_chapter = _decision_chapter(role, current_chapter)
        conflict = False

        if current_chapter and CHAPTER_ORDER.get(proposed_chapter, 1) < CHAPTER_ORDER.get(current_chapter, 1):
            conflict = True
        elif proposed_chapter:
            current_chapter = proposed_chapter

        if current_chapter == "spaces":
            if explicit_space and explicit_space != current_space:
                current_space = explicit_space
                current_role_order = -1
            role_order = ROLE_ORDER.get(role)
            if role_order is not None:
                if not explicit_space and role_order < current_role_order:
                    conflict = True
                elif not conflict:
                    current_role_order = role_order
        elif proposed_chapter in {"back", "cover"}:
            current_space = ""
            current_role_order = -1

        space = current_space if current_chapter == "spaces" else ""
        candidate_label = ""
        if not conflict and role:
            candidate_label = str((catalog.get("labels_by_role_space") or {}).get(role, {}).get(space, ""))

        evidence = []
        if role:
            evidence.append({"kind": "title_role", "value": role})
        if explicit_space:
            evidence.append({"kind": "title_space", "value": explicit_space})
        elif space and role in ROLE_ORDER:
            evidence.append({"kind": "space_context", "value": space})
        if alias_label:
            evidence.append({"kind": "manual_alias", "value": alias_label})
        if conflict:
            evidence.append({"kind": "sequence_conflict", "value": role})

        confidence_tier = "exact" if candidate_label and not conflict else "pending"
        decisions.append(
            {
                "slide_number": slide_number,
                "chapter": current_chapter or "story",
                "space": space,
                "role": role,
                "candidate_label": candidate_label,
                "evidence": evidence,
                "confidence_tier": confidence_tier,
            }
        )

    return decisions
