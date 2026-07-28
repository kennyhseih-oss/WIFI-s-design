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

    def test_startup_migration_excludes_existing_text_shadow_assets_without_deleting_file_reference(self):
        text_asset = {
            "id": "text-shadow-migration",
            "project_id": "project",
            "filename": "text-shadow-migration.png",
            "category": "文字/版式元素",
            "object_type": "装饰文字",
            "excluded": False,
        }
        library = {
            "projects": [{"id": "project", "slides": [], "recognition": {"status": "stored"}}],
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

        migrated = json.loads(server.LIBRARY_FILE.read_text(encoding="utf-8"))["assets"][0]
        self.assertTrue(migrated["excluded"])
        self.assertEqual(migrated["filename"], "text-shadow-migration.png")
        self.assertEqual(migrated["classification_source"], "content-rule")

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


if __name__ == "__main__":
    unittest.main()
