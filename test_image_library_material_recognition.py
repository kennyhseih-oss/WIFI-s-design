import copy
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

import server
from server import (
    apply_recognition_result,
    apply_non_material_asset_policy,
    deduplicate_library_assets,
    eligible_asset_page_numbers,
    fallback_vision_result,
    is_non_material_text_asset,
    is_manual_saved_asset,
    normalize_vision_result,
    page_role_allows_asset_storage,
    prune_asset_page_numbers_for_roles,
    recognition_candidates,
    remember_manual_asset_classification,
    remembered_asset_result,
    set_project_storage_mode,
)


class ImageLibraryMaterialRecognitionTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_library_file = server.LIBRARY_FILE
        self.original_library_cache = server.LIBRARY_CACHE
        self.original_library_cache_mtime = server.LIBRARY_CACHE_MTIME_NS
        self.original_library_response_cache = server.LIBRARY_RESPONSE_CACHE
        self.original_library_response_cache_mtime = server.LIBRARY_RESPONSE_CACHE_MTIME_NS
        self.original_taxonomy_cache = server.TAXONOMY_CACHE
        self.original_taxonomy_cache_mtime = server.TAXONOMY_CACHE_MTIME_NS
        self.original_assets_dir = server.ASSETS_DIR
        server.LIBRARY_FILE = Path(self.temp_dir.name) / "library.json"
        server.ASSETS_DIR = Path(self.temp_dir.name) / "assets"
        server.ASSETS_DIR.mkdir()
        server.LIBRARY_CACHE = None
        server.LIBRARY_CACHE_MTIME_NS = 0
        server.LIBRARY_RESPONSE_CACHE = None
        server.LIBRARY_RESPONSE_CACHE_MTIME_NS = 0
        server.TAXONOMY_CACHE = None
        server.TAXONOMY_CACHE_MTIME_NS = 0

    def tearDown(self):
        server.LIBRARY_FILE = self.original_library_file
        server.LIBRARY_CACHE = self.original_library_cache
        server.LIBRARY_CACHE_MTIME_NS = self.original_library_cache_mtime
        server.LIBRARY_RESPONSE_CACHE = self.original_library_response_cache
        server.LIBRARY_RESPONSE_CACHE_MTIME_NS = self.original_library_response_cache_mtime
        server.TAXONOMY_CACHE = self.original_taxonomy_cache
        server.TAXONOMY_CACHE_MTIME_NS = self.original_taxonomy_cache_mtime
        server.ASSETS_DIR = self.original_assets_dir
        self.temp_dir.cleanup()

    def test_carpet_subcategory_wins_over_cross_category_bed_prediction(self):
        result = normalize_vision_result({
            "category": "饰品",
            "object_type": "床",
            "subcategory": "地毯",
            "confidence": 0.97,
            "reason": "目标图是单件地毯产品图。",
        })

        self.assertEqual(result["category"], "饰品")
        self.assertEqual(result["object_type"], "地毯")
        self.assertNotEqual(result["object_type"], "床")

    def test_carpet_category_alias_is_normalized_to_accessory(self):
        result = normalize_vision_result({
            "category": "地毯",
            "object_type": "地毯",
            "subcategory": "地毯",
            "confidence": 0.96,
            "reason": "目标图是地毯产品图。",
        })

        self.assertEqual(result["category"], "饰品")
        self.assertEqual(result["object_type"], "地毯")

    def test_curtain_category_alias_is_normalized_to_material(self):
        result = normalize_vision_result({
            "category": "窗帘",
            "object_type": "窗帘",
            "subcategory": "窗帘",
            "confidence": 0.94,
            "reason": "目标图是窗帘产品图。",
        })

        self.assertEqual(result["category"], "材质/面料")
        self.assertEqual(result["object_type"], "窗帘")

    def test_conflicting_unknown_material_is_kept_as_pending_other(self):
        result = normalize_vision_result({
            "category": "饰品",
            "object_type": "床",
            "subcategory": "无法判断",
            "confidence": 0.97,
            "reason": "目标主体与返回的分类不一致。",
        })

        self.assertEqual(result["category"], "待确认")
        self.assertEqual(result["subcategory"], "其他")
        self.assertEqual(result["object_type"], "")

    def test_conflicting_subcategory_without_object_type_is_kept_as_pending_other(self):
        result = normalize_vision_result({
            "category": "饰品",
            "object_type": "",
            "subcategory": "床",
            "confidence": 0.97,
            "reason": "目标主体无法确认。",
        })

        self.assertEqual(result["category"], "待确认")
        self.assertEqual(result["subcategory"], "其他")
        self.assertEqual(result["object_type"], "")

    def test_curtain_is_a_supported_material_object_type(self):
        result = normalize_vision_result({
            "category": "材质/面料",
            "object_type": "窗帘",
            "subcategory": "窗帘",
            "confidence": 0.93,
            "reason": "目标图是窗帘面料产品图。",
        })

        self.assertEqual(result["category"], "材质/面料")
        self.assertEqual(result["object_type"], "窗帘")

    def test_manual_asset_cannot_be_overwritten_by_direct_recognition_call(self):
        asset = {
            "id": "asset-manual",
            "content_hash": "hash-manual",
            "category": "饰品",
            "subcategory": "地毯",
            "object_type": "地毯",
            "page_types": ["living-room"],
            "classification_source": "manual",
            "review_state": None,
        }
        before = copy.deepcopy(asset)
        project = {"id": "project", "style": "现代", "slides": [{"number": 1, "classification": {"label": "软装方案拼贴-客厅"}}]}

        changed = apply_recognition_result(
            asset,
            {
                "category": "家具",
                "subcategory": "床",
                "object_type": "床",
                "page_types": ["bedroom"],
                "confidence": 0.99,
                "reason": "模型结果",
            },
            "local",
            project,
            project["slides"][0],
        )

        self.assertFalse(changed)
        self.assertEqual(asset, before)
        self.assertTrue(is_manual_saved_asset(asset))

    def test_manual_pending_draft_cannot_be_overwritten_by_direct_recognition_call(self):
        asset = {
            "id": "asset-pending-manual",
            "content_hash": "hash-pending-manual",
            "category": "待确认",
            "subcategory": "其他",
            "object_type": "",
            "page_types": ["other"],
            "review_state": "pending",
            "recognition_draft": {
                "category": "饰品",
                "subcategory": "地毯",
                "object_type": "地毯",
                "classification_source": "manual-draft",
            },
        }
        before = copy.deepcopy(asset)
        project = {"id": "project", "style": "现代", "slides": [{"number": 1, "classification": {"label": "软装方案拼贴-客厅"}}]}

        changed = apply_recognition_result(
            asset,
            {
                "category": "家具",
                "subcategory": "床",
                "object_type": "床",
                "page_types": ["bedroom"],
                "confidence": 0.99,
                "reason": "模型结果",
            },
            "local",
            project,
            project["slides"][0],
        )

        self.assertFalse(changed)
        self.assertEqual(asset, before)

    def test_unresolved_result_keeps_original_asset_reference_and_waiting_draft(self):
        asset = {
            "id": "asset-unresolved",
            "filename": "asset-unresolved.png",
            "category": "待确认",
            "subcategory": "其他",
            "object_type": "",
            "page_types": ["other"],
            "classification_source": "stored",
        }
        project = {"id": "project", "style": "现代", "slides": [{"number": 1, "classification": {"label": "待确认"}}]}

        apply_recognition_result(
            asset,
            fallback_vision_result(["other"]),
            "local",
            project,
            project["slides"][0],
        )

        self.assertEqual(asset["filename"], "asset-unresolved.png")
        self.assertEqual(asset["review_state"], "pending")
        self.assertEqual(asset["recognition_draft"]["category"], "待确认")
        self.assertEqual(asset["recognition_draft"]["subcategory"], "其他")

    def test_manual_memory_replays_exact_category_without_touching_source_asset(self):
        project = {"id": "project", "style": "现代", "slides": [{"number": 1, "classification": {"label": "软装方案拼贴-客厅"}}]}
        asset = {
            "id": "asset-memory",
            "content_hash": "hash-memory",
            "project_id": project["id"],
            "source_page": 1,
            "category": "饰品",
            "subcategory": "地毯",
            "object_type": "地毯",
            "page_types": ["living-room"],
        }
        library = {"projects": [project], "assets": [], "asset_classification_memory": []}
        remember_manual_asset_classification(library, project, asset)

        remembered = remembered_asset_result(library, asset, project, project["slides"][0])

        self.assertEqual(remembered["category"], "饰品")
        self.assertEqual(remembered["subcategory"], "地毯")
        self.assertEqual(remembered["object_type"], "地毯")
        self.assertNotIn("classification_source", asset)

    def test_startup_migration_preserves_manual_saved_classification(self):
        manual_asset = {
            "id": "asset-manual-migration",
            "project_id": "project",
            "category": "饰品",
            "subcategory": "卧室饰品意向图",
            "object_type": "装饰画",
            "page_types": ["other"],
            "classification_source": "manual",
            "excluded": False,
        }
        manual_delete_asset = {
            "id": "asset-manual-delete-migration",
            "project_id": "project",
            "category": "待确认",
            "subcategory": "人物",
            "object_type": "人物",
            "page_types": ["other"],
            "classification_source": "manual-delete",
            "excluded": True,
        }
        library = {
            "projects": [{"id": "project", "slides": [], "recognition": {"status": "stored"}}],
            "assets": [manual_asset, manual_delete_asset],
            "composition": [],
            "composition_template_project_id": "",
            "classification_memory": [],
            "asset_classification_memory": [],
            "page_type_schema_version": server.PAGE_TYPE_SCHEMA_VERSION,
            "taxonomy": server.default_taxonomy(),
        }
        server.LIBRARY_FILE.write_text(json.dumps(library, ensure_ascii=False), encoding="utf-8")

        server.migrate_library()

        migrated_assets = {
            asset["id"]: asset
            for asset in json.loads(server.LIBRARY_FILE.read_text(encoding="utf-8"))["assets"]
        }
        migrated = migrated_assets[manual_asset["id"]]
        self.assertEqual(migrated["category"], manual_asset["category"])
        self.assertEqual(migrated["subcategory"], manual_asset["subcategory"])
        self.assertEqual(migrated["object_type"], manual_asset["object_type"])
        self.assertEqual(migrated["page_types"], manual_asset["page_types"])
        self.assertEqual(migrated["classification_source"], "manual")
        migrated_delete = migrated_assets[manual_delete_asset["id"]]
        self.assertEqual(migrated_delete["subcategory"], manual_delete_asset["subcategory"])
        self.assertEqual(migrated_delete["object_type"], manual_delete_asset["object_type"])
        self.assertEqual(migrated_delete["classification_source"], "manual-delete")
        self.assertTrue(migrated_delete["excluded"])

    def test_startup_migration_preserves_manual_delete_without_recognition_block(self):
        manual_delete_asset = {
            "id": "asset-manual-delete-legacy",
            "project_id": "project",
            "content_hash": "f" * 64,
            "category": "待确认",
            "classification_source": "manual-delete",
            "excluded": True,
        }
        library = {
            "projects": [{"id": "project", "slides": []}],
            "assets": [manual_delete_asset],
            "composition": [],
            "classification_memory": [],
            "asset_classification_memory": [],
            "asset_exclusion_memory": [],
            "taxonomy": server.default_taxonomy(),
        }
        server.LIBRARY_FILE.write_text(json.dumps(library, ensure_ascii=False), encoding="utf-8")

        server.migrate_library()

        migrated = json.loads(server.LIBRARY_FILE.read_text(encoding="utf-8"))["assets"][0]
        self.assertTrue(migrated["excluded"])
        self.assertEqual(migrated["classification_source"], "manual-delete")

    def test_startup_migration_backfills_manual_delete_memory_idempotently(self):
        digest = "1" * 64
        assets = [
            {
                "id": "legacy-delete-1",
                "project_id": "project",
                "source_page": 1,
                "content_hash": digest,
                "category": "待确认",
                "classification_source": "manual-delete",
                "excluded": True,
            },
            {
                "id": "legacy-delete-2",
                "project_id": "project",
                "source_page": 2,
                "content_hash": digest,
                "category": "待确认",
                "classification_source": "manual-page-delete",
                "excluded": True,
            },
        ]
        library = {
            "projects": [{
                "id": "project",
                "slides": [],
                "recognition": {"status": "stored"},
                "storage_mode": "assets",
                "assets_saved": True,
                "asset_page_numbers": [],
                "template_page_numbers": [],
                "page_scope_version": 1,
                "template_profile": {"slides": []},
                "template_saved": False,
                "template_learned": False,
            }],
            "assets": assets,
            "composition": [],
            "composition_template_project_id": "",
            "classification_memory": [],
            "asset_classification_memory": [],
            "asset_exclusion_memory": [],
            "page_type_schema_version": server.PAGE_TYPE_SCHEMA_VERSION,
            "page_types": [{"key": key, "label": label} for key, label in server.build_page_type_catalog({})],
            "taxonomy": server.default_taxonomy(),
        }
        server.LIBRARY_FILE.write_text(json.dumps(library, ensure_ascii=False), encoding="utf-8")

        server.migrate_library()
        first = json.loads(server.LIBRARY_FILE.read_text(encoding="utf-8"))
        first_bytes = server.LIBRARY_FILE.read_bytes()
        server.migrate_library()
        second = json.loads(server.LIBRARY_FILE.read_text(encoding="utf-8"))

        records = first["asset_exclusion_memory"]
        self.assertEqual(len(records), 1)
        self.assertEqual({event["asset_id"] for event in records[0]["events"]}, {"legacy-delete-1", "legacy-delete-2"})
        self.assertEqual(first_bytes, server.LIBRARY_FILE.read_bytes())
        self.assertEqual(first["asset_exclusion_memory"], second["asset_exclusion_memory"])

    def test_exact_dedup_counts_canonical_only_repair(self):
        digest = "2" * 64
        assets = [
            {"id": "canonical", "project_id": "project", "content_hash": digest},
            {
                "id": "duplicate",
                "project_id": "project",
                "content_hash": digest,
                "duplicate_of": "canonical",
                "duplicate_relation": "exact-content-hash",
            },
        ]

        changed = deduplicate_library_assets({"assets": assets, "composition": []})

        self.assertEqual(changed, 1)
        self.assertTrue(assets[0]["is_representative"])
        self.assertEqual(assets[0]["representative_id"], "canonical")
        self.assertEqual(assets[0]["representative_reason"], "exact-content-hash")

    def test_near_dedup_counts_canonical_only_repair(self):
        assets = [
            {"id": "canonical", "project_id": "project", "near_duplicate_group": "group", "near_duplicate_confidence": 0.995},
            {
                "id": "duplicate",
                "project_id": "project",
                "near_duplicate_group": "group",
                "near_duplicate_confidence": 0.995,
                "duplicate_of": "canonical",
                "duplicate_relation": "near-duplicate",
            },
        ]

        changed = deduplicate_library_assets({"assets": assets, "composition": []})

        self.assertEqual(changed, 1)
        self.assertTrue(assets[0]["is_representative"])
        self.assertEqual(assets[0]["representative_id"], "canonical")
        self.assertEqual(assets[0]["representative_reason"], "near-duplicate-high-confidence")

    def test_startup_migration_excludes_existing_text_shadow_assets_without_deleting_file_reference(self):
        text_asset = {
            "id": "text-shadow-migration",
            "project_id": "project",
            "source_page": 1,
            "filename": "text-shadow-migration.png",
            "category": "文字/版式元素",
            "object_type": "装饰文字",
            "page_types": ["story"],
            "excluded": False,
        }
        library = {
            "projects": [{"id": "project", "slides": [{"number": 1, "classification": {"label": "故事线"}}], "recognition": {"status": "stored"}}],
            "assets": [text_asset],
            "composition": [],
            "composition_template_project_id": "",
            "classification_memory": [],
            "asset_classification_memory": [],
            "page_type_schema_version": server.PAGE_TYPE_SCHEMA_VERSION,
            "taxonomy": server.default_taxonomy(),
        }
        server.LIBRARY_FILE.write_text(json.dumps(library, ensure_ascii=False), encoding="utf-8")

        server.migrate_library()

        first = json.loads(server.LIBRARY_FILE.read_text(encoding="utf-8"))
        migrated = first["assets"][0]
        self.assertTrue(migrated["excluded"])
        self.assertEqual(migrated["filename"], "text-shadow-migration.png")
        self.assertEqual(migrated["classification_source"], "content-rule")
        self.assertTrue(migrated["page_types"])
        first_bytes = server.LIBRARY_FILE.read_bytes()
        first_classified_at = migrated["classified_at"]

        original_now_iso = server.now_iso
        server.now_iso = lambda: "2099-01-01T00:00:00+00:00"
        try:
            server.migrate_library()
        finally:
            server.now_iso = original_now_iso

        second = json.loads(server.LIBRARY_FILE.read_text(encoding="utf-8"))
        self.assertEqual(second["assets"][0]["classified_at"], first_classified_at)
        self.assertEqual(server.LIBRARY_FILE.read_bytes(), first_bytes)

    def test_startup_migration_preserves_manual_text_asset_decision(self):
        manual_asset = {
            "id": "manual-text-migration",
            "project_id": "project",
            "filename": "manual-text-migration.png",
            "category": "文字/版式元素",
            "object_type": "装饰文字",
            "classification_source": "manual",
            "excluded": False,
        }
        library = {
            "projects": [{"id": "project", "slides": [], "recognition": {"status": "stored"}}],
            "assets": [manual_asset],
            "composition": [],
            "composition_template_project_id": "",
            "classification_memory": [],
            "asset_classification_memory": [],
            "page_type_schema_version": server.PAGE_TYPE_SCHEMA_VERSION,
            "taxonomy": server.default_taxonomy(),
        }
        server.LIBRARY_FILE.write_text(json.dumps(library, ensure_ascii=False), encoding="utf-8")

        server.migrate_library()

        migrated = json.loads(server.LIBRARY_FILE.read_text(encoding="utf-8"))["assets"][0]
        self.assertFalse(migrated["excluded"])
        self.assertEqual(migrated["classification_source"], "manual")

    def test_text_shadow_category_is_marked_non_material(self):
        self.assertTrue(is_non_material_text_asset({
            "category": "文字/版式元素",
            "object_type": "装饰文字",
        }))

    def test_text_shadow_shape_name_is_marked_non_material(self):
        self.assertTrue(is_non_material_text_asset({
            "filled_shape_asset": True,
            "source_shape_name": "Text Shadow Accent",
        }))

    def test_transparent_black_shape_render_is_marked_non_material(self):
        path = server.ASSETS_DIR / "text-render.png"
        image = Image.new("RGBA", (320, 96), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((50, 36, 80, 60), fill=(0, 0, 0, 110))
        draw.rectangle((120, 36, 150, 60), fill=(0, 0, 0, 110))
        image.save(path)

        self.assertTrue(is_non_material_text_asset({
            "filled_shape_asset": True,
            "filename": path.name,
            "slide_area": 0.01,
        }, image_path=path))

    def test_opaque_colored_shape_render_is_not_marked_non_material(self):
        path = server.ASSETS_DIR / "product-render.png"
        image = Image.new("RGBA", (320, 96), (180, 120, 80, 255))
        image.save(path)

        self.assertFalse(is_non_material_text_asset({
            "filled_shape_asset": True,
            "filename": path.name,
            "slide_area": 0.01,
        }, image_path=path))

    def test_single_continuous_black_shadow_is_not_marked_as_text(self):
        path = server.ASSETS_DIR / "shadow-render.png"
        image = Image.new("RGBA", (320, 96), (0, 0, 0, 0))
        ImageDraw.Draw(image).ellipse((20, 20, 300, 76), fill=(0, 0, 0, 102))
        image.save(path)

        self.assertFalse(is_non_material_text_asset({
            "filled_shape_asset": True,
            "filename": path.name,
            "slide_area": 0.01,
        }, image_path=path))

    def test_migration_excludes_transparent_black_shape_and_keeps_deleted_state(self):
        path = server.ASSETS_DIR / "existing-text-render.png"
        image = Image.new("RGBA", (320, 96), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((50, 36, 80, 60), fill=(0, 0, 0, 110))
        draw.rectangle((120, 36, 150, 60), fill=(0, 0, 0, 110))
        image.save(path)
        text_asset = {
            "id": "existing-transparent-text",
            "project_id": "project",
            "filename": path.name,
            "category": "待确认",
            "object_type": "",
            "classification_source": "stored-shape",
            "filled_shape_asset": True,
            "slide_area": 0.01,
            "excluded": False,
        }
        manual_delete = dict(text_asset, id="manual-deleted-text", classification_source="manual-delete", excluded=True)
        library = {
            "projects": [{"id": "project", "slides": [], "recognition": {"status": "stored"}}],
            "assets": [text_asset, manual_delete],
            "composition": [],
            "composition_template_project_id": "",
            "classification_memory": [],
            "asset_classification_memory": [],
            "page_type_schema_version": server.PAGE_TYPE_SCHEMA_VERSION,
            "taxonomy": server.default_taxonomy(),
        }
        server.LIBRARY_FILE.write_text(json.dumps(library, ensure_ascii=False), encoding="utf-8")

        server.migrate_library()

        migrated = {asset["id"]: asset for asset in json.loads(server.LIBRARY_FILE.read_text(encoding="utf-8"))["assets"]}
        self.assertTrue(migrated[text_asset["id"]]["excluded"])
        self.assertEqual(migrated[text_asset["id"]]["classification_source"], "content-rule")
        self.assertTrue(migrated[manual_delete["id"]]["excluded"])
        self.assertEqual(migrated[manual_delete["id"]]["classification_source"], "manual-delete")
        self.assertTrue(path.exists())

    def test_real_product_picture_is_not_marked_non_material(self):
        self.assertFalse(is_non_material_text_asset({
            "category": "家具",
            "object_type": "床",
            "source_shape_name": "Rectangle 12",
            "filled_shape_asset": True,
        }))

    def test_non_material_policy_keeps_asset_for_source_view_but_excludes_it(self):
        asset = {
            "id": "shadow-asset",
            "filename": "shadow-asset.png",
            "category": "待确认",
            "object_type": "",
            "excluded": False,
            "review_state": "pending",
            "recognition_draft": {"category": "文字/版式元素", "object_type": "装饰文字"},
        }

        changed = apply_non_material_asset_policy(asset)

        self.assertTrue(changed)
        self.assertTrue(asset["excluded"])
        self.assertEqual(asset["classification_source"], "content-rule")
        self.assertEqual(asset["category"], "文字/版式元素")
        self.assertNotIn("recognition_draft", asset)
        self.assertNotIn("review_state", asset)
        self.assertEqual(asset["filename"], "shadow-asset.png")

    def test_non_material_policy_does_not_rewrite_content_rule_timestamp_on_second_hit(self):
        asset = {
            "id": "shadow-idempotent",
            "filename": "shadow-idempotent.png",
            "category": "待确认",
            "excluded": False,
            "filled_shape_asset": True,
            "source_shape_name": "Text Shadow Accent",
            "slide_area": 0.01,
        }

        self.assertTrue(apply_non_material_asset_policy(asset))
        first = copy.deepcopy(asset)

        self.assertFalse(apply_non_material_asset_policy(asset))
        self.assertEqual(asset, first)

    def test_recognition_result_for_text_shadow_is_excluded_without_review_prompt(self):
        asset = {
            "id": "shadow-result",
            "filename": "shadow-result.png",
            "category": "待确认",
            "excluded": False,
        }

        changed = apply_recognition_result(asset, {
            "category": "文字/版式元素",
            "subcategory": "装饰文字",
            "object_type": "装饰文字",
            "page_types": [],
            "confidence": 0.91,
            "reason": "图片内容是字体阴影",
        }, "local")

        self.assertTrue(changed)
        self.assertTrue(asset["excluded"])
        self.assertNotIn("recognition_draft", asset)
        self.assertNotIn("review_state", asset)

    def test_only_named_and_effect_pages_are_confirmed_storage_pages(self):
        project = {
            "slides": [
                {"number": 1, "classification": {"key": "cover", "label": "封面"}},
                {"number": 2, "classification": {"key": "render", "label": "效果图页"}},
                {"number": 3, "classification": {"key": "manual", "label": "软装方案拼贴-客厅", "suffix": "客厅"}},
                {"number": 4, "classification": {"key": "plan", "label": "平面分析"}},
                {"number": 5, "classification": {"key": "unknown", "label": "待确认"}},
            ],
        }

        self.assertFalse(page_role_allows_asset_storage(project["slides"][0]))
        self.assertTrue(page_role_allows_asset_storage(project["slides"][1]))
        self.assertEqual(eligible_asset_page_numbers(project, [1, 2, 3, 4, 5]), [2, 3, 5])

    def test_page_role_pruning_removes_cover_and_project_info_after_classification(self):
        project = {
            "asset_page_numbers": [1, 2, 3, 4],
            "slides": [
                {"number": 1, "classification": {"key": "cover", "label": "封面"}},
                {"number": 2, "classification": {"key": "render", "label": "效果图页"}},
                {"number": 3, "classification": {"key": "manual", "label": "软装方案拼贴-客厅", "suffix": "客厅"}},
                {"number": 4, "classification": {"key": "plan", "label": "平面分析"}},
            ],
        }

        changed = prune_asset_page_numbers_for_roles(project)

        self.assertTrue(changed)
        self.assertEqual(project["asset_page_numbers"], [2, 3])

    def test_asset_storage_mode_applies_page_role_filter(self):
        project = {
            "id": "project",
            "storage_mode": "pending",
            "slides": [
                {"number": 1, "classification": {"key": "cover", "label": "封面"}},
                {"number": 2, "classification": {"key": "render", "label": "效果图页"}},
                {"number": 3, "classification": {"key": "manual", "label": "软装方案拼贴-客厅", "suffix": "客厅"}},
                {"number": 4, "classification": {"key": "plan", "label": "平面分析"}},
            ],
        }
        library = {
            "projects": [project],
            "assets": [
                {"id": "cover", "project_id": "project", "source_page": 1, "category": "待确认", "excluded": False},
                {"id": "effect", "project_id": "project", "source_page": 2, "category": "待确认", "excluded": False},
                {"id": "named", "project_id": "project", "source_page": 3, "category": "待确认", "excluded": False},
                {"id": "plan", "project_id": "project", "source_page": 4, "category": "待确认", "excluded": False},
            ],
        }

        set_project_storage_mode(library, project, "assets")

        self.assertEqual(project["asset_page_numbers"], [2, 3])

    def test_recognition_candidates_skip_project_info_pages(self):
        project = {
            "id": "project",
            "assets_saved": True,
            "asset_page_numbers": [1, 2, 3],
            "slides": [
                {"number": 1, "classification": {"key": "plan", "label": "平面分析"}},
                {"number": 2, "classification": {"key": "render", "label": "效果图页"}},
                {"number": 3, "classification": {"key": "manual", "label": "软装方案拼贴-客厅", "suffix": "客厅"}},
            ],
        }
        library = {
            "projects": [project],
            "assets": [
                {"id": "info", "project_id": "project", "source_page": 1, "category": "待确认", "excluded": False},
                {"id": "effect", "project_id": "project", "source_page": 2, "category": "待确认", "excluded": False},
                {"id": "named", "project_id": "project", "source_page": 3, "category": "待确认", "excluded": False},
            ],
        }

        candidates = recognition_candidates(library, project)

        self.assertEqual({asset["id"] for asset in candidates}, {"effect", "named"})

    def test_manual_delete_memory_excludes_same_hash_without_deleting_source(self):
        digest = "a" * 64
        project = {"id": "project", "slides": []}
        deleted = {
            "id": "deleted",
            "project_id": "project",
            "source_page": 1,
            "content_hash": digest,
            "classification_source": "manual-delete",
            "excluded": True,
        }
        replacement = {
            "id": "replacement",
            "project_id": "project",
            "source_page": 2,
            "content_hash": digest,
            "category": "待确认",
            "excluded": False,
        }
        library = {"projects": [project], "assets": [deleted, replacement], "asset_exclusion_memory": []}

        self.assertTrue(hasattr(server, "remember_manual_asset_exclusion"))
        self.assertTrue(hasattr(server, "apply_asset_exclusion_memory"))
        server.remember_manual_asset_exclusion(library, deleted)
        server.apply_asset_exclusion_memory(library)

        self.assertEqual(library["asset_exclusion_memory"][0]["source"], "manual-delete")
        self.assertTrue(replacement["excluded"])
        self.assertIsNotNone(server.remembered_asset_exclusion(library, replacement))
        self.assertEqual(recognition_candidates(library, project), [])

    def test_manual_saved_and_draft_assets_override_exclusion_memory(self):
        digest = "b" * 64
        project = {"id": "project", "slides": []}
        memory = [{"id": f"asset-exclusion:{digest}", "content_hash": digest, "source": "manual-delete"}]
        saved = {
            "id": "saved",
            "project_id": "project",
            "content_hash": digest,
            "classification_source": "manual",
            "excluded": False,
        }
        draft = {
            "id": "draft",
            "project_id": "project",
            "content_hash": digest,
            "classification_source": "manual-draft",
            "review_state": "pending",
            "recognition_draft": {"classification_source": "manual-draft"},
            "excluded": False,
        }
        library = {"projects": [project], "assets": [saved, draft], "asset_exclusion_memory": memory}

        self.assertTrue(hasattr(server, "apply_asset_exclusion_memory"))
        server.apply_asset_exclusion_memory(library)

        self.assertFalse(saved["excluded"])
        self.assertFalse(draft["excluded"])

    def test_exact_hash_dedup_keeps_all_pngs_and_records_representative(self):
        digest = "c" * 64
        first = self.temp_dir_path("first.png")
        second = self.temp_dir_path("second.png")
        first.write_bytes(b"same")
        second.write_bytes(b"same")
        assets = [
            {"id": "first", "project_id": "project", "filename": first.name, "content_hash": digest},
            {"id": "second", "project_id": "project", "filename": second.name, "content_hash": digest},
        ]

        composition = [{"sources": ["first", "second"]}]
        changed = deduplicate_library_assets({"assets": assets, "composition": composition})

        self.assertEqual(changed, 2)
        self.assertEqual(len(assets), 2)
        self.assertTrue(first.exists())
        self.assertTrue(second.exists())
        self.assertEqual(composition[0]["sources"], ["first", "second"])
        self.assertEqual(sum(1 for asset in assets if asset.get("is_representative")), 1)
        duplicate = next(asset for asset in assets if asset.get("duplicate_of"))
        self.assertEqual(duplicate["duplicate_relation"], "exact-content-hash")

    def test_exact_hash_candidates_use_one_representative(self):
        digest = "d" * 64
        project = {"id": "project", "slides": []}
        assets = [
            {"id": "first", "project_id": "project", "content_hash": digest, "excluded": False},
            {"id": "second", "project_id": "project", "content_hash": digest, "excluded": False},
        ]
        library = {"projects": [project], "assets": assets, "composition": []}

        deduplicate_library_assets(library)

        self.assertEqual([asset["id"] for asset in recognition_candidates(library, project)], ["first"])

    def test_high_confidence_near_duplicate_records_relation_without_deleting_file(self):
        first = self.temp_dir_path("near-first.png")
        second = self.temp_dir_path("near-second.png")
        first.write_bytes(b"first")
        second.write_bytes(b"second")
        assets = [
            {"id": "first", "project_id": "project", "filename": first.name, "near_duplicate_group": "g", "near_duplicate_confidence": 0.995},
            {"id": "second", "project_id": "project", "filename": second.name, "near_duplicate_group": "g", "near_duplicate_confidence": 0.995},
        ]

        deduplicate_library_assets({"assets": assets, "composition": []})

        self.assertEqual(sum(1 for asset in assets if asset.get("duplicate_of")), 1)
        self.assertTrue(first.exists())
        self.assertTrue(second.exists())

    def test_low_confidence_near_duplicate_stays_pending_and_keeps_files(self):
        first = self.temp_dir_path("uncertain-first.png")
        second = self.temp_dir_path("uncertain-second.png")
        first.write_bytes(b"first")
        second.write_bytes(b"second")
        assets = [
            {"id": "first", "project_id": "project", "filename": first.name, "near_duplicate_group": "g", "near_duplicate_confidence": 0.8},
            {"id": "second", "project_id": "project", "filename": second.name, "near_duplicate_group": "g", "near_duplicate_confidence": 0.8},
        ]

        deduplicate_library_assets({"assets": assets, "composition": []})

        self.assertTrue(all("duplicate_of" not in asset for asset in assets))
        self.assertTrue(all(asset.get("duplicate_relation") == "near-duplicate-pending" for asset in assets))
        self.assertTrue(first.exists())
        self.assertTrue(second.exists())

    def test_invalid_or_empty_hash_fails_closed_for_memory_and_dedup(self):
        project = {"id": "project", "slides": []}
        empty = {"id": "empty", "project_id": "project", "content_hash": "", "excluded": False}
        invalid = {"id": "invalid", "project_id": "project", "content_hash": "not-a-hash", "excluded": False}
        library = {"projects": [project], "assets": [empty, invalid], "asset_exclusion_memory": []}

        self.assertTrue(hasattr(server, "remember_manual_asset_exclusion"))
        self.assertTrue(hasattr(server, "apply_asset_exclusion_memory"))
        server.remember_manual_asset_exclusion(library, empty)
        server.remember_manual_asset_exclusion(library, invalid)
        deduplicate_library_assets(library)
        server.apply_asset_exclusion_memory(library)

        self.assertEqual(library["asset_exclusion_memory"], [])
        self.assertEqual({asset["id"] for asset in recognition_candidates(library, project)}, {"empty", "invalid"})

    def test_manual_page_delete_records_an_independent_memory_event(self):
        digest = "e" * 64
        asset = {
            "id": "page-deleted",
            "project_id": "project",
            "source_page": 4,
            "content_hash": digest,
            "classification_source": "manual-page-delete",
            "classification_reason": "manual page deletion",
            "excluded": True,
        }
        library = {"assets": [asset], "asset_exclusion_memory": []}

        server.remember_manual_asset_exclusion(library, asset)

        record = library["asset_exclusion_memory"][0]
        self.assertEqual(record["source"], "manual-page-delete")
        self.assertEqual(record["events"][0]["source_pages"], [4])

    def temp_dir_path(self, filename):
        return Path(self.temp_dir.name) / filename


if __name__ == "__main__":
    unittest.main()
