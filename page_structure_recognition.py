from __future__ import annotations

import hashlib
import json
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
    "多功能室": ("多功能室", "多功能房", "multifunction room", "multi function room", "multipurpose room"),
    "次卧室": ("次卧", "次卧室", "second bedroom", "secondary bedroom"),
    "女孩房": ("女孩房", "女儿房", "girl's room", "girls room", "daughter room"),
    "衣帽间": ("衣帽间", "cloakroom", "walk in closet", "dressing room"),
    "长辈房": ("长辈房", "老人房", "elders room", "elder room", "senior room"),
    "青年房": ("青年房", "青年卧室", "youth room", "young adult room"),
}

SPACE_BOUNDARY_TERMS = {
    "玄关": ("玄关",),
    "入口": ("入口", "entrance"),
    "走道": ("走道", "hallway"),
    "过道": ("过道", "corridor"),
    "门厅": ("门厅",),
    "储物间": ("储物间", "storage"),
    "阳台": ("阳台", "balcony"),
}

ANALYSIS_ROLE_BY_KEY = {
    "accessory": "accessory",
    "back": "back",
    "background": "story",
    "brand": "brand",
    "collage": "collage",
    "cover": "cover",
    "furniture": "collage",
    "inspiration": "story",
    "moodboard": "collage",
    "plan": "plan",
    "render": "render",
    "rendering": "render",
    "story": "story",
    "theme": "story",
}

ANALYSIS_ROLE_MIN_CONFIDENCE = 0.8
TITLE_LINE_LIMIT = 3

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


def _priority_semantic_match(value: str, terms_by_key: dict[str, tuple[str, ...]]) -> str:
    normalized = normalize_page_text(value)
    matches = []
    for key, terms in terms_by_key.items():
        for term in terms:
            normalized_term = normalize_page_text(term)
            position = normalized.find(normalized_term) if normalized_term else -1
            if position >= 0:
                matches.append((position, -len(normalized_term), key))
    return min(matches, default=(0, 0, ""))[2]


def _space_terms_from_suffixes(suffixes: list[str]) -> dict[str, tuple[str, ...]]:
    aliases_by_space: dict[str, set[str]] = {
        space: set(aliases)
        for space, aliases in SPACE_TERMS.items()
    }
    for raw_suffix in suffixes:
        suffix = str(raw_suffix or "").strip()
        if not suffix:
            continue
        controlled_space = _semantic_match(suffix, SPACE_TERMS)
        space = controlled_space or suffix
        aliases = aliases_by_space.setdefault(space, set())
        aliases.add(suffix)
        if controlled_space:
            aliases.update(SPACE_TERMS[controlled_space])
    return {
        space: tuple(sorted(aliases, key=lambda item: (normalize_page_text(item), item)))
        for space, aliases in sorted(aliases_by_space.items())
    }


def _unknown_space_heading(value: str) -> str:
    first_line = next((line.strip() for line in str(value or "").splitlines() if line.strip()), "")
    normalized = normalize_page_text(first_line)
    if not normalized:
        return ""
    english_room = re.search(r"\b(?:room|bedroom|bathroom|closet|lounge|study)\b", normalized)
    chinese_room = re.search(r"(?:房|室|厅|间)$", first_line)
    return first_line[:80] if english_room or chinese_room else ""


def _title_space(value: str, terms_by_space: dict[str, tuple[str, ...]]) -> str:
    combined_terms = {
        space: tuple(terms)
        for space, terms in terms_by_space.items()
    }
    for space, terms in SPACE_BOUNDARY_TERMS.items():
        combined_terms[space] = tuple(dict.fromkeys((*combined_terms.get(space, ()), *terms)))

    lines = [line.strip() for line in str(value or "").splitlines() if line.strip()]
    for line in lines[:TITLE_LINE_LIMIT]:
        controlled_space = _priority_semantic_match(line, combined_terms)
        if controlled_space:
            return controlled_space
        unknown_space = _unknown_space_heading(line)
        if unknown_space:
            return unknown_space
    return ""


def _slide_title_context(slide: dict) -> str:
    lines = []
    title = str(slide.get("title") or "").strip()
    if title:
        lines.extend(line.strip() for line in title.splitlines() if line.strip())
    raw_title_lines = slide.get("title_lines")
    if isinstance(raw_title_lines, list):
        lines.extend(str(line or "").strip() for line in raw_title_lines if str(line or "").strip())
    if not lines:
        lines.extend(line.strip() for line in str(slide.get("text") or "").splitlines() if line.strip())
    return "\n".join(lines[:TITLE_LINE_LIMIT])


def _analysis_role(slide: dict) -> str:
    analysis = slide.get("classification_analysis")
    if not isinstance(analysis, dict):
        return ""
    try:
        confidence = float(analysis.get("confidence", 0) or 0)
    except (TypeError, ValueError):
        return ""
    if not confidence >= ANALYSIS_ROLE_MIN_CONFIDENCE:
        return ""
    return ANALYSIS_ROLE_BY_KEY.get(normalize_page_text(analysis.get("key")), "")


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
    ambiguous_role_spaces: set[tuple[str, str]] = set()
    fixed_labels_by_role: dict[str, str] = {}
    ambiguous_fixed_roles: set[str] = set()
    label_parts: dict[str, dict] = {}

    parsed_labels = []
    for raw_label in sorted({str(item or "").strip() for item in persisted_labels if str(item or "").strip()}):
        prefix, suffix = _split_existing_label(raw_label, valid_prefixes)
        if prefix is None:
            continue
        parsed_labels.append((raw_label, prefix, suffix))

    space_terms = _space_terms_from_suffixes([suffix for _, _, suffix in parsed_labels if suffix])
    for raw_label, prefix, suffix in parsed_labels:
        role = _semantic_match(str(prefix.get("name") or ""), ROLE_TERMS)
        space = _semantic_match(suffix, space_terms) if suffix else ""
        labels.append(raw_label)
        label_parts[raw_label] = {
            "prefix_id": str(prefix.get("id") or ""),
            "prefix": str(prefix.get("name") or ""),
            "suffix": suffix,
            "role": role,
            "space": space,
        }
        if role:
            role_space = (role, space)
            existing = labels_by_role_space.setdefault(role, {}).get(space)
            if existing and existing != raw_label:
                labels_by_role_space[role].pop(space, None)
                ambiguous_role_spaces.add(role_space)
            elif role_space not in ambiguous_role_spaces:
                labels_by_role_space[role][space] = raw_label
            if not suffix and bool(prefix.get("allow_without_suffix")):
                existing_fixed = fixed_labels_by_role.get(role)
                if existing_fixed and existing_fixed != raw_label:
                    fixed_labels_by_role.pop(role, None)
                    ambiguous_fixed_roles.add(role)
                elif role not in ambiguous_fixed_roles:
                    fixed_labels_by_role[role] = raw_label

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
        "fixed_labels_by_role": fixed_labels_by_role,
        "label_parts": label_parts,
        "manual_title_aliases": manual_title_aliases,
        "space_terms": space_terms,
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
        text = str(slide.get("text") or "")
        title_context = _slide_title_context(slide)
        normalized_title = normalize_page_text(title_context)
        alias_label = (catalog.get("manual_title_aliases") or {}).get(normalized_title, "")
        alias_parts = (catalog.get("label_parts") or {}).get(alias_label, {})
        title_role = _priority_semantic_match(title_context, ROLE_TERMS)
        analysis_role = _analysis_role(slide) if not title_role and not alias_parts.get("role") else ""
        role = str(alias_parts.get("role") or title_role or analysis_role or _semantic_match(text, ROLE_TERMS))
        explicit_space = str(
            alias_parts.get("space")
            or _title_space(title_context, catalog.get("space_terms") or {})
        )
        role_is_explicit = bool(alias_parts.get("role") or title_role)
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
        if not conflict and role and role_is_explicit:
            candidate_label = str((catalog.get("labels_by_role_space") or {}).get(role, {}).get(space, ""))
            if not candidate_label:
                candidate_label = str((catalog.get("fixed_labels_by_role") or {}).get(role, ""))

        evidence = []
        if title_role:
            evidence.append({"kind": "title_role", "value": role})
        elif analysis_role:
            evidence.append({"kind": "analysis_role", "value": role})
        elif role:
            evidence.append({"kind": "body_role", "value": role})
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


def _coarse_layout_signature(slide: dict) -> str:
    explicit = slide.get("layout_signature")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()
    if isinstance(explicit, (dict, list)):
        return json.dumps(explicit, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    layout_kinds = sorted({str(item).strip() for item in slide.get("layout_kinds", []) if str(item).strip()})
    signature = {
        "image_count": int(slide.get("image_count", 0) or 0),
        "layout_kinds": layout_kinds,
    }
    return json.dumps(signature, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def page_layout_signature(slide: dict) -> str:
    return _coarse_layout_signature(slide)


def build_pending_groups(slides: list[dict], decisions: list[dict]) -> list[dict]:
    slides_by_number = {
        int(slide.get("number", 0) or 0): slide
        for slide in slides
        if isinstance(slide, dict) and not slide.get("deleted")
    }
    grouped: dict[str, dict] = {}
    for decision in decisions:
        if not isinstance(decision, dict) or decision.get("confidence_tier") == "manual":
            continue
        slide_number = int(decision.get("slide_number", 0) or 0)
        slide = slides_by_number.get(slide_number)
        if slide is None:
            continue
        layout_signature = _coarse_layout_signature(slide)
        group_key = {
            "candidate_label": str(decision.get("candidate_label") or ""),
            "chapter": str(decision.get("chapter") or ""),
            "layout_signature": layout_signature,
            "role": str(decision.get("role") or ""),
            "space": str(decision.get("space") or ""),
        }
        canonical_key = json.dumps(group_key, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        group_id = f"page-group-{hashlib.sha256(canonical_key.encode('utf-8')).hexdigest()[:20]}"
        group = grouped.setdefault(
            group_id,
            {
                "group_id": group_id,
                "chapter": group_key["chapter"],
                "role": group_key["role"],
                "space": group_key["space"],
                "candidate_label": group_key["candidate_label"],
                "representative_slide_number": slide_number,
                "slide_numbers": [],
                "evidence_summary": {
                    "evidence_kinds": [],
                    "layout_signature": layout_signature,
                },
            },
        )
        group["slide_numbers"].append(slide_number)
        evidence_kinds = {
            str(item.get("kind") or "")
            for item in decision.get("evidence", [])
            if isinstance(item, dict) and str(item.get("kind") or "")
        }
        group["evidence_summary"]["evidence_kinds"] = sorted(
            set(group["evidence_summary"]["evidence_kinds"]) | evidence_kinds
        )

    groups = []
    for group in grouped.values():
        group["slide_numbers"] = sorted(set(group["slide_numbers"]))
        group["representative_slide_number"] = group["slide_numbers"][0]
        groups.append(group)
    return sorted(groups, key=lambda item: (item["representative_slide_number"], item["group_id"]))


def validated_manual_structure_evidence(memory: dict) -> dict:
    if not isinstance(memory, dict):
        return {}
    result = {}
    aliases = memory.get("title_aliases")
    if isinstance(aliases, list):
        validated_aliases = []
        seen = set()
        for alias in aliases:
            value = str(alias or "").strip()
            normalized = normalize_page_text(value)
            if not value or normalized in seen:
                continue
            seen.add(normalized)
            validated_aliases.append(value)
        if validated_aliases:
            result["title_aliases"] = validated_aliases
    chapter = str(memory.get("chapter") or "").strip()
    if chapter in CHAPTER_ORDER:
        result["chapter"] = chapter
    role = str(memory.get("role") or "").strip()
    if role in ROLE_TERMS:
        result["role"] = role
    space = str(memory.get("space") or "").strip()
    if space in SPACE_TERMS:
        result["space"] = space
    layout_signature = memory.get("layout_signature")
    if isinstance(layout_signature, str) and layout_signature.strip():
        result["layout_signature"] = layout_signature.strip()[:512]
    return result
