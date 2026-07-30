import copy
import json
import unittest
from unittest.mock import patch

import server

from server import (
    approve_page_name_candidate,
    apply_controlled_page_naming,
    apply_page_classification_memory,
    create_page_name_prefix,
    default_taxonomy,
    ensure_asset_taxonomy,
    fallback_vision_result,
    is_manual_saved_asset,
    normalize_asset_category,
    normalize_page_name_prefixes,
    normalize_taxonomy,
    normalize_vision_result,
    page_classification_role,
    parse_model_json,
    PageNameRecognitionConflict,
    reject_page_name_candidate,
    rename_page_name_prefix,
    save_manual_page_name,
    save_page_name_group,
    update_taxonomy,
    validate_page_name,
)


def apply_import_page_naming(library, project):
    if not hasattr(server, "apply_import_page_naming"):
        raise AssertionError("apply_import_page_naming is not implemented")
    return server.apply_import_page_naming(library, project)


def recognize_existing_project_page_names(library, project):
    if not hasattr(server, "recognize_existing_project_page_names"):
        raise AssertionError("recognize_existing_project_page_names is not implemented")
    return server.recognize_existing_project_page_names(library, project)


def controlled_candidate_fixture():
    library = {
        "classification_memory": [],
        "page_name_prefixes": normalize_page_name_prefixes({}),
        "projects": [],
        "assets": [],
    }
    slide = {
        "number": 12,
        "text": "客厅\n饰品分析",
        "image_count": 6,
        "classification": {"key": "unknown", "label": "待确认", "confidence": 0.0, "source": "controlled"},
        "classification_candidate": {
            "prefix_id": "accessory-analysis",
            "prefix": "饰品分析",
            "suffix": "客厅",
            "label": "饰品分析-客厅",
            "confidence": 0.86,
            "reason": "页面文字包含“客厅”",
            "review_state": "pending",
            "source": "system-candidate",
        },
    }
    project = {"id": "new", "name": "new.pptx", "style": "现代", "slides": [slide]}
    library["projects"] = [project]
    return library, project, slide


def pending_group_fixture():
    slides = [
        {
            "number": 7,
            "text": "厨房 饰品分析",
            "image_count": 3,
            "classification": {"key": "unknown", "label": "待确认", "source": "controlled"},
            "pending_group_id": "pending-group-1",
        },
        {
            "number": 10,
            "text": "厨房 饰品分析",
            "image_count": 4,
            "classification": {"key": "unknown", "label": "待确认", "source": "controlled"},
            "pending_group_id": "pending-group-1",
        },
    ]
    project = {
        "id": "pending-project",
        "style": "现代",
        "slides": slides,
        "page_name_recognition": {
            "batch_id": "page-structure-batch-1",
            "groups": [{"group_id": "pending-group-1", "slide_numbers": [7, 10]}],
        },
    }
    library = {
        "classification_memory": [],
        "page_name_prefixes": normalize_page_name_prefixes({}),
        "projects": [project],
        "assets": [],
    }
    return library, project, slides


class RecognitionPipelineTests(unittest.TestCase):
    def test_page_classification_role_distinguishes_effect_info_and_named_pages(self):
        self.assertEqual(
            page_classification_role({"key": "render", "label": "效果图页"}),
            "effect",
        )
        self.assertEqual(
            page_classification_role({"key": "manual", "label": "封面"}),
            "cover",
        )
        self.assertEqual(
            page_classification_role({"key": "manual", "label": "封底"}),
            "cover",
        )
        self.assertEqual(
            page_classification_role({"key": "plan", "label": "平面分析页"}),
            "project-info",
        )
        self.assertEqual(
            page_classification_role({"key": "manual", "label": "故事线-客厅"}),
            "classified",
        )
        self.assertEqual(
            page_classification_role({"key": "unknown", "label": "待确认"}),
            "pending",
        )

    def test_legacy_memory_initializes_stable_page_name_prefixes(self):
        library = {
            "classification_memory": [
                {"label": "故事线-主题"},
                {"label": "软装方案拼贴-客厅"},
                {"label": "效果图页"},
            ]
        }

        prefixes = normalize_page_name_prefixes(library)

        self.assertEqual(
            {item["name"] for item in prefixes},
            {"故事线", "软装方案拼贴", "效果图页"},
        )
        self.assertTrue(next(item for item in prefixes if item["name"] == "效果图页")["allow_without_suffix"])
        self.assertTrue(all(item["id"] for item in prefixes))

    def test_page_name_requires_registered_prefix_and_suffix(self):
        library = {
            "page_name_prefixes": [
                {"id": "story", "name": "故事线", "allow_without_suffix": False},
                {"id": "render", "name": "效果图页", "allow_without_suffix": True},
            ]
        }

        parsed = validate_page_name(library, prefix_id="story", suffix="空间定位")

        self.assertEqual(parsed["label"], "故事线-空间定位")
        self.assertEqual(validate_page_name(library, prefix_id="render")["label"], "效果图页")
        with self.assertRaisesRegex(ValueError, "没有找到分页类目"):
            validate_page_name(library, prefix_id="new-system-prefix", suffix="空间定位")
        with self.assertRaisesRegex(ValueError, "具体名称"):
            validate_page_name(library, prefix_id="story", suffix="")

    def test_user_can_create_prefix_but_reserved_or_hyphenated_names_are_rejected(self):
        library = {"page_name_prefixes": []}

        created = create_page_name_prefix(library, "材料分析")

        self.assertEqual(created["name"], "材料分析")
        self.assertEqual(library["page_name_prefixes"], [created])
        with self.assertRaises(ValueError):
            create_page_name_prefix(library, "系统-新类")
        with self.assertRaises(ValueError):
            create_page_name_prefix(library, "待确认")

    def test_user_prefix_rename_synchronizes_pages_candidates_memory_and_assets(self):
        library = {
            "page_name_prefixes": [
                {"id": "story", "name": "故事线", "allow_without_suffix": False},
                {"id": "board", "name": "软装方案拼贴", "allow_without_suffix": False},
            ],
            "projects": [{
                "slides": [{
                    "classification": {"prefix_id": "story", "label": "故事线-主题", "suffix": "主题"},
                    "classification_candidate": {"prefix_id": "story", "label": "故事线-空间定位", "suffix": "空间定位"},
                }],
            }],
            "classification_memory": [{"prefix_id": "story", "label": "故事线-人物解析", "suffix": "人物解析"}],
            "assets": [{"page_types": ["故事线-主题", "软装方案拼贴-客厅"]}],
        }

        renamed = rename_page_name_prefix(library, "story", "叙事线")

        self.assertEqual(renamed["name"], "叙事线")
        slide = library["projects"][0]["slides"][0]
        self.assertEqual(slide["classification"]["label"], "叙事线-主题")
        self.assertEqual(slide["classification_candidate"]["label"], "叙事线-空间定位")
        self.assertEqual(library["classification_memory"][0]["label"], "叙事线-人物解析")
        self.assertEqual(library["assets"][0]["page_types"], ["叙事线-主题", "软装方案拼贴-客厅"])

    def test_rejected_prefix_rename_leaves_library_unchanged(self):
        library = {
            "page_name_prefixes": [
                {"id": "story", "name": "故事线", "allow_without_suffix": False},
                {"id": "board", "name": "软装方案拼贴", "allow_without_suffix": False},
            ],
            "projects": [],
            "classification_memory": [],
            "assets": [],
        }
        before = copy.deepcopy(library)

        with self.assertRaises(ValueError):
            rename_page_name_prefix(library, "story", "软装方案拼贴")

        self.assertEqual(library, before)

    def test_unmatched_import_never_keeps_generic_page_name(self):
        library = {
            "classification_memory": [],
            "page_name_prefixes": normalize_page_name_prefixes({}),
            "projects": [],
        }
        project = {
            "id": "new",
            "style": "现代",
            "slides": [{
                "number": 1,
                "text": "两张氛围图片",
                "image_count": 2,
                "classification": {"key": "inspiration", "label": "意向图片页", "confidence": 0.48},
            }],
        }

        result = apply_controlled_page_naming(library, project)

        slide = project["slides"][0]
        self.assertEqual(result["memory"], 0)
        self.assertEqual(slide["classification"]["label"], "待确认")
        self.assertNotIn("classification_candidate", slide)

    def test_import_reuses_only_existing_full_page_name(self):
        library = {
            "page_name_prefixes": [
                {"id": "story", "name": "故事线", "allow_without_suffix": False},
            ],
            "projects": [{
                "id": "source",
                "slide_count": 1,
                "slides": [{
                    "number": 1,
                    "text": "故事线 主题",
                    "image_count": 2,
                    "classification": {"key": "manual", "label": "故事线-主题", "source": "manual"},
                }],
            }],
            "classification_memory": [{
                "id": "source:1",
                "project_id": "source",
                "slide_number": 1,
                "key": "manual",
                "label": "故事线-主题",
                "features": {
                    "style": "现代",
                    "text_tokens": ["故事线", "主题"],
                    "image_count": 2,
                    "layout_kinds": [],
                },
            }],
            "assets": [],
        }
        project = {
            "id": "new",
            "slide_count": 1,
            "style": "现代",
            "slides": [{
                "number": 1,
                "text": "故事线 主题",
                "image_count": 2,
                "classification": {"key": "inspiration", "label": "模型新名称", "confidence": 0.99},
            }],
        }

        result = apply_import_page_naming(library, project)

        slide = project["slides"][0]
        self.assertEqual(result["memory"], 1)
        self.assertEqual(result["pending"], 0)
        self.assertFalse(result["automatic_saving_enabled"])
        self.assertEqual(project["page_name_recognition"]["batch_id"], result["batch_id"])
        self.assertEqual(slide["classification"]["label"], "故事线-主题")
        self.assertEqual(slide["classification"]["source"], "import-memory")
        self.assertNotIn("classification_candidate", slide)

    def test_import_keeps_new_suffix_pending_even_when_prefix_exists(self):
        library = {
            "page_name_prefixes": [
                {"id": "story", "name": "故事线", "allow_without_suffix": False},
            ],
            "projects": [],
            "classification_memory": [],
            "assets": [],
        }
        project = {
            "id": "new",
            "slide_count": 1,
            "style": "现代",
            "slides": [{
                "number": 1,
                "text": "故事线 全新空间",
                "image_count": 2,
                "classification": {"key": "story", "label": "故事线-全新空间", "confidence": 0.99},
            }],
        }

        result = apply_import_page_naming(library, project)

        slide = project["slides"][0]
        self.assertEqual(result["memory"], 0)
        self.assertEqual(result["pending"], 1)
        self.assertFalse(result["automatic_saving_enabled"])
        self.assertTrue(result["groups"])
        self.assertEqual(slide["classification"]["label"], "待确认")
        self.assertEqual(slide["classification"].get("source"), "import-controlled")
        self.assertEqual(slide["classification_reason"], "未匹配现有分页名称")
        self.assertNotIn("classification_candidate", slide)

    def test_import_does_not_turn_model_candidate_into_a_new_page_name(self):
        library = {
            "page_name_prefixes": normalize_page_name_prefixes({}),
            "projects": [],
            "classification_memory": [],
            "assets": [],
        }
        project = {
            "id": "new",
            "slide_count": 1,
            "style": "现代",
            "slides": [{
                "number": 1,
                "text": "客厅\n饰品分析",
                "image_count": 6,
                "classification": {"key": "accessory", "label": "饰品分析页", "confidence": 0.86},
            }],
        }

        result = apply_import_page_naming(library, project)

        slide = project["slides"][0]
        self.assertEqual(result["memory"], 0)
        self.assertEqual(result["pending"], 1)
        self.assertFalse(result["automatic_saving_enabled"])
        self.assertTrue(result["groups"])
        self.assertEqual(slide["classification"]["label"], "待确认")
        self.assertNotIn("classification_candidate", slide)

    def test_import_page_naming_groups_unknown_pages_and_is_byte_stable(self):
        library = {
            "page_name_prefixes": normalize_page_name_prefixes({}),
            "projects": [],
            "classification_memory": [],
            "assets": [],
        }
        project = {
            "id": "new",
            "slide_count": 2,
            "style": "现代",
            "slides": [
                {
                    "number": 1,
                    "text": "厨房 饰品分析",
                    "image_count": 3,
                    "classification": {"key": "accessory", "label": "饰品分析页", "confidence": 0.86},
                },
                {
                    "number": 2,
                    "text": "厨房 饰品分析",
                    "image_count": 3,
                    "classification": {"key": "accessory", "label": "饰品分析页", "confidence": 0.86},
                },
            ],
        }

        first = apply_import_page_naming(library, project)
        first_json = json.dumps(project, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        second = apply_import_page_naming(library, project)
        second_json = json.dumps(project, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

        self.assertEqual(first, second)
        self.assertEqual(first_json, second_json)
        self.assertEqual(first["pending"], 2)
        self.assertEqual(first["groups"][0]["slide_numbers"], [1, 2])
        self.assertFalse(first["automatic_saving_enabled"])

    def test_existing_project_page_recognition_reuses_existing_names_and_preserves_user_pages(self):
        library = {
            "page_name_prefixes": [
                {"id": "story", "name": "故事线", "allow_without_suffix": False},
                {"id": "accessory-analysis", "name": "饰品分析", "allow_without_suffix": False},
            ],
            "projects": [{"id": "source", "slide_count": 2, "slides": []}],
            "classification_memory": [{
                "id": "source:1",
                "project_id": "source",
                "slide_number": 1,
                "key": "manual",
                "label": "故事线-主题",
                "prefix_id": "story",
                "suffix": "主题",
                "features": {"style": "现代", "text_tokens": ["故事线", "主题"], "image_count": 2, "layout_kinds": []},
            }],
            "assets": [],
        }
        project = {
            "id": "existing",
            "slide_count": 5,
            "style": "现代",
            "slides": [
                {
                    "number": 1,
                    "text": "故事线 主题",
                    "image_count": 2,
                    "classification": {"key": "unknown", "label": "待确认", "source": "import-controlled"},
                    "classification_analysis": {"key": "story", "label": "故事线-主题", "confidence": 0.95},
                },
                {
                    "number": 2,
                    "text": "客厅 饰品分析",
                    "image_count": 4,
                    "classification": {"key": "unknown", "label": "待确认", "source": "import-controlled"},
                    "classification_analysis": {"key": "accessory", "label": "饰品分析页", "confidence": 0.92},
                },
                {
                    "number": 3,
                    "text": "普通图片",
                    "image_count": 1,
                    "classification": {"key": "unknown", "label": "待确认", "source": "import-controlled"},
                    "classification_analysis": {"key": "unknown", "label": "其他", "confidence": 0.98},
                },
                {
                    "number": 4,
                    "text": "人工修改",
                    "image_count": 1,
                    "manual_classification": True,
                    "classification": {"key": "manual", "label": "故事线-主题", "source": "manual", "confidence": 1.0},
                },
                {
                    "number": 5,
                    "deleted": True,
                    "text": "已删除页面",
                    "classification": {"key": "manual", "label": "故事线-主题", "source": "manual", "confidence": 1.0},
                },
            ],
        }
        memory_before = copy.deepcopy(library["classification_memory"])
        prefixes_before = copy.deepcopy(library["page_name_prefixes"])

        result = recognize_existing_project_page_names(library, project)

        slides = project["slides"]
        self.assertEqual(result["memory"], 1)
        self.assertEqual(result["candidate"], 0)
        self.assertEqual(result["pending"], 2)
        self.assertEqual(result["skipped"], 2)
        self.assertFalse(result["automatic_saving_enabled"])
        self.assertEqual(project["page_name_recognition"]["batch_id"], result["batch_id"])
        self.assertTrue(project["page_name_recognition"]["groups"])
        self.assertEqual(slides[0]["classification"]["label"], "故事线-主题")
        self.assertEqual(slides[0]["classification"]["source"], "memory-label")
        self.assertEqual(slides[1]["classification"]["label"], "待确认")
        self.assertNotIn("classification_candidate", slides[1])
        self.assertTrue(slides[1]["pending_group_id"])
        self.assertEqual(slides[2]["classification"]["label"], "待确认")
        self.assertNotIn("classification_candidate", slides[2])
        self.assertTrue(slides[2]["pending_group_id"])
        self.assertEqual(slides[3]["classification"]["label"], "故事线-主题")
        self.assertEqual(slides[4]["classification"]["label"], "故事线-主题")
        self.assertEqual(library["classification_memory"], memory_before)
        self.assertEqual(library["page_name_prefixes"], prefixes_before)

    def test_structured_page_recognition_only_suggests_persisted_labels_and_is_byte_stable(self):
        library = {
            "page_name_prefixes": [
                {"id": "render-page", "name": "效果图页", "allow_without_suffix": False},
            ],
            "projects": [{
                "id": "source",
                "slide_count": 1,
                "slides": [{
                    "number": 1,
                    "classification": {"label": "效果图页-客厅", "source": "manual"},
                    "manual_classification": True,
                }],
            }],
            "classification_memory": [],
            "assets": [],
        }
        project = {
            "id": "existing",
            "slide_count": 2,
            "style": "现代",
            "slides": [
                {
                    "number": 1,
                    "text": "LIVING ROOM RENDER",
                    "image_count": 1,
                    "classification": {"key": "unknown", "label": "待确认", "source": "import-controlled"},
                    "classification_analysis": {"key": "render", "label": "空间效果图", "confidence": 0.94},
                },
                {
                    "number": 2,
                    "text": "MASTER BEDROOM RENDER",
                    "image_count": 1,
                    "classification": {"key": "unknown", "label": "待确认", "source": "import-controlled"},
                    "classification_analysis": {"key": "render", "label": "空间效果图", "confidence": 0.94},
                },
            ],
        }

        first = recognize_existing_project_page_names(library, project)
        first_project_json = json.dumps(project, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        second = recognize_existing_project_page_names(library, project)
        second_project_json = json.dumps(project, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

        self.assertFalse(first["automatic_saving_enabled"])
        self.assertEqual(first, second)
        self.assertEqual(first_project_json, second_project_json)
        self.assertEqual(first["candidate"], 1)
        self.assertEqual(first["pending"], 1)
        self.assertEqual(project["slides"][0]["classification_candidate"]["label"], "效果图页-客厅")
        self.assertNotIn("classification_candidate", project["slides"][1])
        self.assertTrue(project["slides"][1]["pending_group_id"])

    def test_sanitized_deck_produces_candidate_groups_and_preserves_manual_pages(self):
        library = {
            "page_name_prefixes": [
                {"id": "render-page", "name": "效果图页", "allow_without_suffix": True},
                {"id": "collage", "name": "方案拼贴", "allow_without_suffix": False},
                {"id": "accessory-analysis", "name": "饰品分析", "allow_without_suffix": False},
            ],
            "projects": [{
                "id": "source",
                "slide_count": 3,
                "slides": [
                    {"number": 1, "classification": {"label": "效果图页", "source": "manual"}, "manual_classification": True},
                    {"number": 2, "classification": {"label": "方案拼贴-衣帽间", "source": "manual"}, "manual_classification": True},
                    {"number": 3, "classification": {"label": "饰品分析-衣帽间", "source": "manual"}, "manual_classification": True},
                ],
            }],
            "classification_memory": [],
            "assets": [],
        }
        manual_slide = {
            "number": 1,
            "text": "用户人工保存",
            "manual_classification": True,
            "classification": {"key": "manual", "label": "方案拼贴-衣帽间", "source": "manual", "confidence": 1.0},
        }
        project = {
            "id": "sanitized-target",
            "slide_count": 6,
            "style": "现代",
            "slides": [
                manual_slide,
                {"number": 2, "text": "LIVING ROOM RENDERINGS", "classification_analysis": {"key": "render", "confidence": 0.95}},
                {"number": 3, "text": "MASTER BEDROOM RENDERINGS", "classification_analysis": {"key": "render", "confidence": 0.95}},
                {"number": 4, "text": "CLOAKROOM\nWARDROBE STORAGE", "classification_analysis": {"key": "collage", "confidence": 0.92}},
                {"number": 5, "text": "CLOAKROOM\nACCESSORY NOTES", "classification_analysis": {"key": "accessory", "confidence": 0.92}},
                {"number": 6, "text": "STUDY ROOM\nMOODBOARD", "classification_analysis": {"key": "collage", "confidence": 0.92}},
            ],
        }
        manual_before = copy.deepcopy(manual_slide)

        result = recognize_existing_project_page_names(library, project)

        candidate_groups = [group for group in result["groups"] if group["candidate_label"]]
        self.assertGreater(len(candidate_groups), 0)
        self.assertIn("效果图页", {group["candidate_label"] for group in candidate_groups})
        self.assertIn("饰品分析-衣帽间", {group["candidate_label"] for group in candidate_groups})
        analysis_only_group = next(group for group in result["groups"] if 4 in group["slide_numbers"])
        self.assertEqual(analysis_only_group["role"], "collage")
        self.assertEqual(analysis_only_group["space"], "衣帽间")
        self.assertEqual(analysis_only_group["candidate_label"], "")
        self.assertEqual(project["slides"][5]["classification"]["label"], "待确认")
        self.assertNotIn("classification_candidate", project["slides"][5])
        self.assertEqual(manual_slide, manual_before)
        self.assertFalse(result["automatic_saving_enabled"])
        self.assertTrue(all(set(group) == {
            "group_id",
            "chapter",
            "role",
            "space",
            "candidate_label",
            "representative_slide_number",
            "slide_numbers",
            "evidence_summary",
        } for group in result["groups"]))

    def test_save_page_name_group_applies_one_name_to_all_unchanged_members(self):
        library, project, slides = pending_group_fixture()

        result = save_page_name_group(
            library,
            project,
            "pending-group-1",
            {"expected_batch_id": "page-structure-batch-1", "prefix_id": "accessory-analysis", "suffix": "厨房"},
        )

        self.assertEqual(result["saved_slide_numbers"], [7, 10])
        self.assertEqual(result["skipped_slide_numbers"], [])
        self.assertTrue(all(slide["manual_classification"] for slide in slides))
        self.assertTrue(all(slide["classification"]["label"] == "饰品分析-厨房" for slide in slides))
        self.assertEqual(project["page_name_recognition"]["groups"], [])

    def test_save_page_name_group_skips_members_changed_after_recognition(self):
        library, project, slides = pending_group_fixture()
        slides[1]["manual_classification"] = True
        slides[1]["classification"] = {"key": "manual", "label": "故事线-主题", "source": "manual"}

        result = save_page_name_group(
            library,
            project,
            "pending-group-1",
            {"expected_batch_id": "page-structure-batch-1", "prefix_id": "accessory-analysis", "suffix": "厨房"},
        )

        self.assertEqual(result["saved_slide_numbers"], [7])
        self.assertEqual(result["skipped_slide_numbers"], [10])
        self.assertEqual(slides[0]["classification"]["label"], "饰品分析-厨房")
        self.assertEqual(slides[1]["classification"]["label"], "故事线-主题")
        self.assertEqual(project["page_name_recognition"]["groups"][0]["slide_numbers"], [10])

    def test_save_page_name_group_rejects_stale_batch_and_unknown_group_without_mutation(self):
        library, project, _ = pending_group_fixture()
        before = json.dumps(library, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

        with self.assertRaises(PageNameRecognitionConflict):
            save_page_name_group(
                library,
                project,
                "pending-group-1",
                {"expected_batch_id": "stale", "prefix_id": "accessory-analysis", "suffix": "厨房"},
            )
        with self.assertRaises(PageNameRecognitionConflict):
            save_page_name_group(
                library,
                project,
                "missing-group",
                {"expected_batch_id": "page-structure-batch-1", "prefix_id": "accessory-analysis", "suffix": "厨房"},
            )

        self.assertEqual(json.dumps(library, ensure_ascii=False, sort_keys=True, separators=(",", ":")), before)

    def test_save_page_name_group_rejects_invalid_name_without_partial_save(self):
        library, project, slides = pending_group_fixture()
        before = json.dumps(library, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

        with self.assertRaises(ValueError):
            save_page_name_group(
                library,
                project,
                "pending-group-1",
                {"expected_batch_id": "page-structure-batch-1", "prefix_id": "system-created", "suffix": "厨房"},
            )

        self.assertEqual(json.dumps(library, ensure_ascii=False, sort_keys=True, separators=(",", ":")), before)
        self.assertTrue(all(not slide.get("manual_classification") for slide in slides))

    def test_save_page_name_group_skips_deleted_members(self):
        library, project, slides = pending_group_fixture()
        slides[1]["deleted"] = True

        result = save_page_name_group(
            library,
            project,
            "pending-group-1",
            {"expected_batch_id": "page-structure-batch-1", "prefix_id": "accessory-analysis", "suffix": "厨房"},
        )

        self.assertEqual(result["saved_slide_numbers"], [7])
        self.assertEqual(result["skipped_slide_numbers"], [10])
        self.assertEqual(slides[0]["classification"]["label"], "饰品分析-厨房")
        self.assertEqual(slides[1]["classification"]["label"], "待确认")

    def test_page_name_group_post_route_returns_atomic_save_result(self):
        library, project, _ = pending_group_fixture()
        handler = object.__new__(server.AppHandler)
        handler.path = "/api/projects/pending-project/page-name-groups/pending-group-1"
        handler.read_json = lambda: {
            "expected_batch_id": "page-structure-batch-1",
            "prefix_id": "accessory-analysis",
            "suffix": "厨房",
        }
        responses = []
        handler.send_json = lambda value, status=200: responses.append((value, status))

        with patch.object(server, "read_library", return_value=library), patch.object(server, "write_library") as write_library:
            server.AppHandler.do_POST(handler)

        self.assertEqual(len(responses), 1)
        self.assertEqual(responses[0][1], 200)
        self.assertEqual(responses[0][0]["result"]["saved_slide_numbers"], [7, 10])
        write_library.assert_called_once_with(library)

    def test_page_name_group_post_route_returns_404_for_missing_project(self):
        handler = object.__new__(server.AppHandler)
        handler.path = "/api/projects/missing/page-name-groups/pending-group-1"
        handler.read_json = lambda: {}
        responses = []
        handler.send_json = lambda value, status=200: responses.append((value, status))

        with patch.object(server, "read_library", return_value={"projects": []}), patch.object(server, "write_library") as write_library:
            server.AppHandler.do_POST(handler)

        self.assertEqual(responses[0][1], 404)
        write_library.assert_not_called()

    def test_page_name_group_post_route_returns_409_for_stale_batch(self):
        library, _, _ = pending_group_fixture()
        handler = object.__new__(server.AppHandler)
        handler.path = "/api/projects/pending-project/page-name-groups/pending-group-1"
        handler.read_json = lambda: {"expected_batch_id": "stale", "prefix_id": "accessory-analysis", "suffix": "厨房"}
        responses = []
        handler.send_json = lambda value, status=200: responses.append((value, status))

        with patch.object(server, "read_library", return_value=library), patch.object(server, "write_library") as write_library:
            server.AppHandler.do_POST(handler)

        self.assertEqual(responses[0][1], 409)
        write_library.assert_not_called()

    def test_page_name_group_post_route_returns_400_for_invalid_name(self):
        library, _, _ = pending_group_fixture()
        handler = object.__new__(server.AppHandler)
        handler.path = "/api/projects/pending-project/page-name-groups/pending-group-1"
        handler.read_json = lambda: {"expected_batch_id": "page-structure-batch-1", "prefix_id": "system-created", "suffix": "厨房"}
        responses = []
        handler.send_json = lambda value, status=200: responses.append((value, status))

        with patch.object(server, "read_library", return_value=library), patch.object(server, "write_library") as write_library:
            server.AppHandler.do_POST(handler)

        self.assertEqual(responses[0][1], 400)
        write_library.assert_not_called()

    def test_precise_unmatched_page_creates_pending_group_without_synthesized_name(self):
        library = {
            "classification_memory": [],
            "page_name_prefixes": normalize_page_name_prefixes({}),
            "projects": [],
        }
        project = {
            "id": "new",
            "style": "现代",
            "slides": [{
                "number": 12,
                "text": "客厅\n饰品分析",
                "image_count": 6,
                "classification": {"key": "accessory", "label": "饰品分析页", "confidence": 0.86},
            }],
        }

        result = apply_controlled_page_naming(library, project)

        slide = project["slides"][0]
        self.assertEqual(result["candidate"], 0)
        self.assertEqual(result["pending"], 1)
        self.assertFalse(result["automatic_saving_enabled"])
        self.assertEqual(slide["classification"]["label"], "待确认")
        self.assertNotIn("classification_candidate", slide)
        self.assertTrue(slide["pending_group_id"])
        self.assertEqual(library["classification_memory"], [])

    def test_generic_keyword_does_not_create_candidate_without_prefix_evidence(self):
        library = {
            "classification_memory": [],
            "page_name_prefixes": normalize_page_name_prefixes({}),
            "projects": [],
        }
        project = {
            "id": "new",
            "style": "现代",
            "slides": [{
                "number": 1,
                "text": "XXX湿地公园6#地块软装方案\nSOFT DECORATION SCHEME",
                "image_count": 2,
                "classification": {"key": "accessory", "label": "饰品分析页", "confidence": 0.86},
            }],
        }

        result = apply_controlled_page_naming(library, project)

        self.assertEqual(result["candidate"], 0)
        self.assertEqual(project["slides"][0]["classification"]["label"], "待确认")
        self.assertNotIn("classification_candidate", project["slides"][0])

    def test_story_candidate_rejects_room_name_without_explicit_story_prefix(self):
        library = {
            "classification_memory": [],
            "page_name_prefixes": normalize_page_name_prefixes({}),
            "projects": [],
        }
        project = {
            "id": "new",
            "style": "现代",
            "slides": [{
                "number": 42,
                "text": "衣帽间\n主题意向",
                "image_count": 4,
                "classification": {"key": "theme", "label": "主题页", "confidence": 0.88},
            }],
        }

        result = apply_controlled_page_naming(library, project)

        self.assertEqual(result["candidate"], 0)
        self.assertNotIn("classification_candidate", project["slides"][0])

    def test_accessory_candidate_requires_a_specific_space_suffix(self):
        library = {
            "classification_memory": [],
            "page_name_prefixes": normalize_page_name_prefixes({}),
            "projects": [],
        }
        project = {
            "id": "new",
            "style": "现代",
            "slides": [{
                "number": 11,
                "text": "软装提升策略\n饰品与材质",
                "image_count": 5,
                "classification": {"key": "accessory", "label": "饰品分析页", "confidence": 0.86},
            }],
        }

        result = apply_controlled_page_naming(library, project)

        self.assertEqual(result["candidate"], 0)
        self.assertNotIn("classification_candidate", project["slides"][0])

    def test_controlled_page_naming_never_overwrites_manual_page(self):
        library = {
            "classification_memory": [],
            "page_name_prefixes": normalize_page_name_prefixes({}),
            "projects": [],
        }
        project = {
            "id": "new",
            "style": "现代",
            "slides": [{
                "number": 3,
                "text": "新文字",
                "image_count": 5,
                "manual_classification": True,
                "classification": {"key": "manual", "label": "故事线-主题", "confidence": 1.0, "source": "manual"},
            }],
        }

        result = apply_controlled_page_naming(library, project)

        self.assertEqual(result["memory"], 0)
        self.assertEqual(result["candidate"], 0)
        self.assertEqual(result["pending"], 0)
        self.assertEqual(result["skipped"], 1)
        self.assertFalse(result["automatic_saving_enabled"])
        self.assertEqual(project["slides"][0]["classification"]["label"], "故事线-主题")

    def test_approve_candidate_writes_memory_only_after_review(self):
        library, project, slide = controlled_candidate_fixture()
        self.assertEqual(library["classification_memory"], [])

        approve_page_name_candidate(library, project, slide, {})

        self.assertEqual(slide["classification"]["label"], "饰品分析-客厅")
        self.assertTrue(slide["manual_classification"])
        self.assertNotIn("classification_candidate", slide)
        self.assertEqual(library["classification_memory"][0]["label"], "饰品分析-客厅")

    def test_reject_candidate_keeps_page_pending_and_does_not_write_memory(self):
        library, _, slide = controlled_candidate_fixture()

        reject_page_name_candidate(slide)

        self.assertEqual(slide["classification"]["label"], "待确认")
        self.assertNotIn("classification_candidate", slide)
        self.assertEqual(library["classification_memory"], [])

    def test_user_can_edit_candidate_with_registered_prefix_and_suffix(self):
        library, project, slide = controlled_candidate_fixture()

        save_manual_page_name(
            library,
            project,
            slide,
            {"prefix_id": "story", "suffix": "空间定位"},
        )

        self.assertEqual(slide["classification"]["label"], "故事线-空间定位")
        self.assertEqual(slide["classification"]["prefix_id"], "story")
        self.assertEqual(library["classification_memory"][0]["suffix"], "空间定位")
        self.assertEqual(library["classification_memory"][0]["role"], "story")
        self.assertTrue(library["classification_memory"][0]["title_aliases"])
        self.assertTrue(library["classification_memory"][0]["layout_signature"])
        with self.assertRaises(ValueError):
            save_manual_page_name(
                library,
                project,
                slide,
                {"prefix_id": "system-created", "suffix": "新名称"},
            )

    def test_same_length_import_inherits_manual_page_labels_by_position(self):
        library = {
            "projects": [{"id": "source", "slide_count": 2}],
            "classification_memory": [
                {
                    "id": "source:1",
                    "project_id": "source",
                    "slide_number": 1,
                    "key": "manual",
                    "label": "封面",
                    "features": {"style": "法式", "text_tokens": [], "image_count": 0, "layout_kinds": []},
                },
                {
                    "id": "source:2",
                    "project_id": "source",
                    "slide_number": 2,
                    "key": "manual",
                    "label": "软装方案拼贴-客厅",
                    "features": {"style": "法式", "text_tokens": [], "image_count": 1, "layout_kinds": []},
                },
            ],
        }
        project = {
            "id": "new",
            "slide_count": 2,
            "style": "现代",
            "slides": [
                {"number": 1, "text": "", "image_count": 0, "classification": {"key": "unknown", "label": "待确认"}},
                {"number": 2, "text": "", "image_count": 1, "classification": {"key": "unknown", "label": "待确认"}},
            ],
        }

        applied = apply_page_classification_memory(library, project)

        self.assertEqual(applied, 2)
        self.assertEqual([slide["classification"]["label"] for slide in project["slides"]], ["封面", "软装方案拼贴-客厅"])
        self.assertTrue(all(slide["classification"]["source"] == "memory" for slide in project["slides"]))
        self.assertTrue(all(slide["classification_memory_match"] == "position" for slide in project["slides"]))

    def test_content_memory_excludes_target_project_but_keeps_cross_project_memory(self):
        target_project = {"id": "target", "slide_count": 1, "style": "现代", "slides": []}
        source_project = {"id": "source", "slide_count": 2, "style": "现代", "slides": []}
        shared_features = {"style": "现代", "text_tokens": ["封面"], "image_count": 0, "layout_kinds": []}
        library = {
            "projects": [target_project, source_project],
            "classification_memory": [
                {
                    "id": "target:history",
                    "project_id": "target",
                    "slide_number": 9,
                    "key": "manual",
                    "label": "封底",
                    "features": copy.deepcopy(shared_features),
                },
                {
                    "id": "source:cover",
                    "project_id": "source",
                    "slide_number": 9,
                    "key": "manual",
                    "label": "故事线-主题",
                    "features": copy.deepcopy(shared_features),
                },
            ],
        }
        project = {
            "id": "target",
            "slide_count": 1,
            "style": "现代",
            "slides": [{
                "number": 1,
                "text": "封面",
                "image_count": 0,
                "classification": {"key": "unknown", "label": "待确认"},
            }],
        }

        applied = apply_page_classification_memory(library, project)

        self.assertEqual(applied, 1)
        self.assertEqual(project["slides"][0]["classification"]["label"], "故事线-主题")
        self.assertEqual(project["slides"][0]["classification_memory_id"], "source:cover")
        self.assertEqual(project["slides"][0]["classification_memory_match"], "content")

    def test_different_length_import_does_not_force_page_number_memory(self):
        library = {
            "projects": [{"id": "source", "slide_count": 2}],
            "classification_memory": [{
                "id": "source:1",
                "project_id": "source",
                "slide_number": 1,
                "key": "manual",
                "label": "封面",
                "features": {"style": "法式", "text_tokens": [], "image_count": 0, "layout_kinds": []},
            }],
        }
        project = {
            "id": "new",
            "slide_count": 3,
            "style": "现代",
            "slides": [{
                "number": 1,
                "text": "",
                "image_count": 5,
                "classification": {"key": "unknown", "label": "待确认"},
            }],
        }

        applied = apply_page_classification_memory(library, project)

        self.assertEqual(applied, 0)
        self.assertEqual(project["slides"][0]["classification"]["label"], "待确认")
        self.assertNotIn("classification_memory_match", project["slides"][0])

    def test_manual_saved_asset_is_protected_from_recognition(self):
        self.assertTrue(is_manual_saved_asset({"classification_source": "manual-review"}))
        self.assertTrue(is_manual_saved_asset({"classification_source": "manual"}))
        self.assertFalse(is_manual_saved_asset({"classification_source": "local-vision"}))
        self.assertFalse(is_manual_saved_asset({"classification_source": "manual", "review_state": "pending"}))

    def test_fallback_result_is_explicitly_waiting_for_confirmation(self):
        result = fallback_vision_result(["故事线-家具意向"])
        self.assertEqual(result["category"], "待确认")
        self.assertEqual(result["subcategory"], "其他")
        self.assertEqual(result["page_types"], ["故事线-家具意向"])
        self.assertTrue(result["fallback"])

    def test_parser_accepts_json_after_explanation_or_markdown_fence(self):
        result = parse_model_json("说明：```json\n{\"category\":\"家具\"}\n```")
        self.assertEqual(result["category"], "家具")

    def test_unknown_category_does_not_look_like_the_first_category(self):
        self.assertEqual(normalize_asset_category("???"), "待确认")
        self.assertEqual(normalize_asset_category("方案背景/氛围"), "方案背景/氛围")

    def test_unknown_asset_migration_leaves_specific_type_empty(self):
        asset = {"category": "???", "subcategory": "", "object_type": "其他", "page_types": []}
        ensure_asset_taxonomy(asset, page_catalog=[("other", "其他")], library={})
        self.assertEqual(asset["category"], "待确认")
        self.assertEqual(asset["subcategory"], "其他")
        self.assertEqual(asset["object_type"], "")

    def test_cutout_and_scene_examples_are_not_default_taxonomy(self):
        accessory_types = default_taxonomy()["object_types"]["饰品"]
        self.assertNotIn("抱枕", accessory_types)
        self.assertNotIn("饰品意向图", accessory_types)

    def test_accessory_scene_does_not_force_example_subcategory(self):
        result = normalize_vision_result({
            "category": "饰品",
            "object_type": "摆件",
            "subcategory": "摆件",
            "confidence": 0.92,
            "reason": "目标图是带沙发、窗帘、茶几和地毯的完整客厅场景，用于表达饰品搭配意向。",
        })
        self.assertEqual(result["category"], "饰品")
        self.assertEqual(result["object_type"], "摆件")
        self.assertEqual(result["subcategory"], "摆件")

    def test_accessory_cutout_keeps_model_selected_item(self):
        result = normalize_vision_result({
            "category": "饰品",
            "object_type": "摆件",
            "subcategory": "摆件",
            "confidence": 0.95,
            "reason": "透明背景的单件抠图摆件产品图。",
        })
        self.assertEqual(result["category"], "饰品")
        self.assertEqual(result["object_type"], "摆件")
        self.assertEqual(result["subcategory"], "摆件")

    def test_unused_system_category_can_be_deleted_without_reappearing(self):
        library = {"taxonomy": default_taxonomy(), "assets": [], "asset_classification_memory": []}
        update_taxonomy(library, {"action": "delete_category", "category": "花艺绿植"})
        self.assertNotIn("花艺绿植", library["taxonomy"]["categories"])
        self.assertNotIn("花艺绿植", normalize_taxonomy(library["taxonomy"])["categories"])

    def test_used_category_delete_migrates_assets_and_memory_to_pending(self):
        library = {
            "taxonomy": default_taxonomy(),
            "assets": [
                {
                    "category": "家具",
                    "subcategory": "沙发",
                    "object_type": "沙发",
                    "page_types": ["living-room"],
                    "recognition_draft": {
                        "category": "家具",
                        "subcategory": "沙发",
                        "object_type": "沙发",
                        "page_types": ["living-room"],
                    },
                }
            ],
            "asset_classification_memory": [{"category": "家具", "subcategory": "沙发", "object_type": "沙发"}],
        }
        update_taxonomy(library, {"action": "delete_category", "category": "家具"})
        self.assertNotIn("家具", library["taxonomy"]["categories"])
        self.assertEqual(library["assets"][0]["category"], "待确认")
        self.assertEqual(library["assets"][0]["subcategory"], "其他")
        self.assertEqual(library["assets"][0]["object_type"], "")
        self.assertEqual(library["assets"][0]["recognition_draft"]["category"], "待确认")
        self.assertEqual(library["assets"][0]["recognition_draft"]["subcategory"], "其他")
        self.assertEqual(library["assets"][0]["recognition_draft"]["object_type"], "")
        self.assertEqual(library["asset_classification_memory"][0]["category"], "待确认")
        self.assertEqual(library["asset_classification_memory"][0]["subcategory"], "其他")
        self.assertEqual(library["asset_classification_memory"][0]["object_type"], "")

    def test_pending_category_still_cannot_be_deleted(self):
        library = {"taxonomy": default_taxonomy(), "assets": [], "asset_classification_memory": []}
        with self.assertRaises(ValueError):
            update_taxonomy(library, {"action": "delete_category", "category": "待确认"})

    def test_memory_only_category_can_be_deleted_and_memory_is_neutralized(self):
        library = {
            "taxonomy": default_taxonomy(),
            "assets": [],
            "asset_classification_memory": [{"category": "花艺绿植", "subcategory": "花艺", "object_type": "花艺"}],
        }
        update_taxonomy(library, {"action": "delete_category", "category": "花艺绿植"})
        self.assertNotIn("花艺绿植", library["taxonomy"]["categories"])
        self.assertEqual(library["asset_classification_memory"][0]["category"], "待确认")
        self.assertEqual(library["asset_classification_memory"][0]["subcategory"], "其他")


if __name__ == "__main__":
    unittest.main()
