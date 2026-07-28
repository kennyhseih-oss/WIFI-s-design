import copy
import json
import tempfile
import unittest
from pathlib import Path

import server
from server import (
    apply_recognition_result,
    fallback_vision_result,
    is_manual_saved_asset,
    normalize_vision_result,
    remember_manual_asset_classification,
    remembered_asset_result,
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
        server.LIBRARY_FILE = Path(self.temp_dir.name) / "library.json"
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


if __name__ == "__main__":
    unittest.main()
