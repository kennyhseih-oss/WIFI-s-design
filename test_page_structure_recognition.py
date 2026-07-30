import copy
import unittest

from page_structure_recognition import (
    build_page_name_catalog,
    build_pending_groups,
    normalize_page_text,
    recognize_page_structure,
    validated_manual_structure_evidence,
)


class PageStructureRecognitionTests(unittest.TestCase):
    def setUp(self):
        self.prefixes = [
            {"id": "render-page", "name": "效果图页", "allow_without_suffix": False},
            {"id": "accessory-analysis", "name": "饰品分析", "allow_without_suffix": False},
        ]
        self.memories = [
            {"label": "效果图页-客厅", "prefix_id": "render-page", "suffix": "客厅"},
            {"label": "饰品分析-客厅", "prefix_id": "accessory-analysis", "suffix": "客厅"},
        ]

    def test_catalog_contains_only_persisted_full_labels(self):
        catalog = build_page_name_catalog(
            self.prefixes,
            self.memories,
            {"效果图页-客厅", "饰品分析-客厅"},
        )

        self.assertEqual(set(catalog["labels"]), {"效果图页-客厅", "饰品分析-客厅"})
        self.assertNotIn("效果图页-主卧", catalog["labels"])

    def test_fixed_render_label_is_safe_fallback_across_spaces(self):
        prefixes = [
            {"id": "render-page", "name": "效果图页", "allow_without_suffix": True},
            {"id": "collage", "name": "方案拼贴", "allow_without_suffix": False},
        ]
        labels = {
            "效果图页",
            "方案拼贴-客厅",
            "方案拼贴-餐厅",
            "方案拼贴-主卧",
            "方案拼贴-厨房",
            "方案拼贴-卫生间",
        }
        catalog = build_page_name_catalog(prefixes, [], labels)
        slides = [
            {"number": 1, "text": "LIVING ROOM RENDERINGS"},
            {"number": 2, "text": "DINING ROOM RENDERINGS"},
            {"number": 3, "text": "MASTER BEDROOM RENDERINGS"},
            {"number": 4, "text": "KITCHEN RENDERINGS"},
            {"number": 5, "text": "BATHROOM RENDERINGS"},
        ]

        decisions = recognize_page_structure(slides, catalog)

        self.assertEqual([item["space"] for item in decisions], ["客厅", "餐厅", "主卧", "厨房", "卫生间"])
        self.assertEqual([item["candidate_label"] for item in decisions], ["效果图页"] * 5)
        self.assertTrue(all(item["confidence_tier"] == "exact" for item in decisions))

    def test_persisted_suffixes_build_dynamic_space_catalog_with_controlled_aliases(self):
        prefixes = [
            {"id": "collage", "name": "方案拼贴", "allow_without_suffix": False},
            {"id": "accessory-analysis", "name": "饰品分析", "allow_without_suffix": False},
        ]
        labels = {
            "方案拼贴-多功能室",
            "方案拼贴-女孩房",
            "方案拼贴-衣帽间",
            "饰品分析-次卧室",
        }
        catalog = build_page_name_catalog(prefixes, [], labels)
        slides = [
            {"number": 1, "text": "MULTIFUNCTION ROOM\nMOODBOARD"},
            {"number": 2, "text": "SECOND BEDROOM\nSTYLING ANALYSIS"},
            {"number": 3, "text": "GIRL'S ROOM\nCOLLAGE"},
            {"number": 4, "text": "CLOAKROOM\nMOODBOARD"},
        ]

        decisions = recognize_page_structure(slides, catalog)

        self.assertEqual(
            [(item["space"], item["candidate_label"]) for item in decisions],
            [
                ("多功能室", "方案拼贴-多功能室"),
                ("次卧室", "饰品分析-次卧室"),
                ("女孩房", "方案拼贴-女孩房"),
                ("衣帽间", "方案拼贴-衣帽间"),
            ],
        )

    def test_analysis_role_is_pending_hint_and_cannot_nominate_without_explicit_role(self):
        prefixes = [{"id": "accessory-analysis", "name": "饰品分析", "allow_without_suffix": False}]
        labels = {"饰品分析-客厅"}
        catalog = build_page_name_catalog(prefixes, [], labels)
        slides = [
            {
                "number": 1,
                "text": "LIVING ROOM\nDESCRIPTION\nFurniture and lifestyle notes",
                "classification_analysis": {"key": "accessory", "confidence": 0.86},
            },
        ]

        decisions = recognize_page_structure(slides, catalog)

        self.assertEqual(decisions[0]["space"], "客厅")
        self.assertEqual(decisions[0]["role"], "accessory")
        self.assertEqual(decisions[0]["candidate_label"], "")
        self.assertEqual(decisions[0]["confidence_tier"], "pending")
        self.assertIn("analysis_role", {evidence["kind"] for evidence in decisions[0]["evidence"]})

    def test_explicit_unregistered_space_boundary_clears_inherited_space(self):
        prefixes = [{"id": "accessory-analysis", "name": "饰品分析", "allow_without_suffix": False}]
        catalog = build_page_name_catalog(prefixes, [], {"饰品分析-厨房"})
        slides = [
            {"number": 1, "text": "KITCHEN\n饰品分析"},
            {
                "number": 2,
                "text": "SOFT DECORATION\n走道\nMaterial description",
                "classification_analysis": {"key": "accessory", "confidence": 0.86},
            },
        ]

        decisions = recognize_page_structure(slides, catalog)

        self.assertEqual(decisions[0]["candidate_label"], "饰品分析-厨房")
        self.assertEqual(decisions[1]["space"], "走道")
        self.assertEqual(decisions[1]["candidate_label"], "")
        self.assertEqual(decisions[1]["confidence_tier"], "pending")

    def test_all_controlled_space_boundaries_clear_inherited_space(self):
        prefixes = [{"id": "accessory-analysis", "name": "饰品分析", "allow_without_suffix": False}]
        catalog = build_page_name_catalog(prefixes, [], {"饰品分析-厨房"})
        boundaries = {
            "玄关": "玄关",
            "入口": "入口",
            "走道": "走道",
            "过道": "过道",
            "门厅": "门厅",
            "储物间": "储物间",
            "阳台": "阳台",
            "entrance": "入口",
            "hallway": "走道",
            "corridor": "过道",
            "storage": "储物间",
            "balcony": "阳台",
        }

        for heading, expected_space in boundaries.items():
            with self.subTest(heading=heading):
                decisions = recognize_page_structure(
                    [
                        {"number": 1, "text": "KITCHEN\n饰品分析"},
                        {"number": 2, "text": f"饰品分析\n{heading}"},
                    ],
                    catalog,
                )

                self.assertEqual(decisions[1]["space"], expected_space)
                self.assertNotEqual(decisions[1]["space"], "厨房")
                self.assertEqual(decisions[1]["candidate_label"], "")
                self.assertEqual(decisions[1]["confidence_tier"], "pending")

    def test_unregistered_space_or_low_confidence_analysis_stays_pending(self):
        prefixes = [{"id": "collage", "name": "方案拼贴", "allow_without_suffix": False}]
        catalog = build_page_name_catalog(prefixes, [], {"方案拼贴-客厅"})
        slides = [
            {"number": 1, "text": "LIVING ROOM\nMOODBOARD"},
            {"number": 2, "text": "STUDY ROOM\nMOODBOARD"},
            {
                "number": 3,
                "text": "LIVING ROOM\nDESIGN NOTES",
                "classification_analysis": {"key": "collage", "confidence": 0.45},
            },
        ]

        decisions = recognize_page_structure(slides, catalog)

        self.assertEqual(decisions[0]["candidate_label"], "方案拼贴-客厅")
        self.assertEqual(decisions[1]["candidate_label"], "")
        self.assertEqual(decisions[1]["confidence_tier"], "pending")
        self.assertEqual(decisions[2]["candidate_label"], "")
        self.assertEqual(decisions[2]["confidence_tier"], "pending")

    def test_text_normalization_is_stable_for_chinese_and_english(self):
        self.assertEqual(normalize_page_text(" LIVING  ROOM / Render "), "living room render")
        self.assertEqual(normalize_page_text("客厅｜效果表现"), "客厅 效果表现")

    def _whole_deck_catalog(self):
        prefixes = [
            {"id": "cover", "name": "封面", "allow_without_suffix": True},
            {"id": "story", "name": "故事线", "allow_without_suffix": False},
            {"id": "plan", "name": "平面图分析", "allow_without_suffix": False},
            {"id": "render-page", "name": "效果图页", "allow_without_suffix": False},
            {"id": "collage", "name": "方案拼贴", "allow_without_suffix": False},
            {"id": "accessory-analysis", "name": "饰品分析", "allow_without_suffix": False},
            {"id": "brand", "name": "家具品牌分析", "allow_without_suffix": False},
            {"id": "back", "name": "封底", "allow_without_suffix": True},
        ]
        labels = {
            "封面",
            "效果图页-客厅",
            "方案拼贴-客厅",
            "饰品分析-客厅",
            "家具品牌分析-客厅",
            "效果图页-厨房",
            "饰品分析-厨房",
            "家具品牌分析-厨房",
            "效果图页-主卧",
            "方案拼贴-主卧",
            "饰品分析-主卧",
            "效果图页-主卫",
            "饰品分析-主卫",
            "封底",
        }
        memories = [{"label": label} for label in labels]
        return build_page_name_catalog(prefixes, memories, labels)

    def test_recognizes_whole_deck_chapters_and_variable_space_groups(self):
        slides = [
            {"number": 1, "text": "COVER"},
            {"number": 2, "text": "故事线\n项目概念"},
            {"number": 3, "text": "INSPIRATION"},
            {"number": 4, "text": "FLOOR PLAN / LAYOUT ANALYSIS"},
            {"number": 5, "text": "LIVING ROOM RENDER"},
            {"number": 6, "text": "方案拼贴"},
            {"number": 7, "text": "饰品分析"},
            {"number": 8, "text": "FURNITURE BRAND ANALYSIS"},
            {"number": 9, "text": "KITCHEN VISUALIZATION"},
            {"number": 10, "text": "配饰分析"},
            {"number": 11, "text": "MASTER BEDROOM RENDER"},
            {"number": 12, "text": "MOODBOARD"},
            {"number": 13, "text": "STYLING ANALYSIS"},
            {"number": 14, "text": "THANK YOU"},
        ]

        decisions = recognize_page_structure(slides, self._whole_deck_catalog())

        by_number = {item["slide_number"]: item for item in decisions}
        self.assertEqual(by_number[1]["chapter"], "cover")
        self.assertEqual(by_number[4]["chapter"], "plan")
        self.assertEqual(by_number[7]["space"], "客厅")
        self.assertEqual(by_number[7]["role"], "accessory")
        self.assertEqual(by_number[10]["space"], "厨房")
        self.assertEqual(by_number[10]["role"], "accessory")
        self.assertEqual(by_number[13]["space"], "主卧")
        self.assertEqual(by_number[14]["chapter"], "back")

    def test_structure_boundaries_fail_closed(self):
        slides = [
            {"number": 1, "text": "封面"},
            {"number": 2, "text": "MASTER BATHROOM RENDER"},
            {"number": 3, "text": "饰品分析"},
            {"number": 4, "text": "KITCHEN BAR STOOL FURNITURE BRAND ANALYSIS"},
            {"number": 5, "text": ""},
            {"number": 6, "text": "方案拼贴"},
            {"number": 7, "text": "无需参与", "deleted": True},
        ]

        decisions = recognize_page_structure(slides, self._whole_deck_catalog())

        by_number = {item["slide_number"]: item for item in decisions}
        self.assertEqual(by_number[2]["space"], "主卫")
        self.assertEqual(by_number[3]["space"], "主卫")
        self.assertEqual(by_number[3]["role"], "accessory")
        self.assertEqual(by_number[4]["space"], "厨房")
        self.assertEqual(by_number[4]["role"], "brand")
        self.assertEqual(by_number[5]["confidence_tier"], "pending")
        self.assertEqual(by_number[6]["confidence_tier"], "pending")
        self.assertNotIn(7, by_number)

    def test_pending_groups_are_stable_and_keep_different_roles_separate(self):
        slides = [
            {"number": 2, "text": "故事线新内容", "image_count": 2, "layout_signature": "story-two-up"},
            {"number": 3, "text": "另一个故事线", "image_count": 2, "layout_signature": "story-two-up"},
            {"number": 7, "text": "饰品分析", "image_count": 4, "layout_signature": "analysis-grid"},
        ]
        decisions = [
            {"slide_number": 2, "chapter": "story", "role": "story", "space": "", "candidate_label": "", "evidence": [], "confidence_tier": "pending"},
            {"slide_number": 3, "chapter": "story", "role": "story", "space": "", "candidate_label": "", "evidence": [], "confidence_tier": "pending"},
            {"slide_number": 7, "chapter": "spaces", "role": "accessory", "space": "客厅", "candidate_label": "饰品分析-客厅", "evidence": [], "confidence_tier": "exact"},
        ]

        first = build_pending_groups(slides, decisions)
        second = build_pending_groups(slides, decisions)

        self.assertEqual(first, second)
        self.assertEqual(first[0]["slide_numbers"], [2, 3])
        self.assertEqual(first[0]["candidate_label"], "")
        self.assertEqual(first[0]["representative_slide_number"], 2)
        self.assertEqual(first[1]["slide_numbers"], [7])
        self.assertNotEqual(first[0]["group_id"], first[1]["group_id"])
        self.assertEqual(
            set(first[0]),
            {
                "group_id",
                "chapter",
                "role",
                "space",
                "candidate_label",
                "representative_slide_number",
                "slide_numbers",
                "evidence_summary",
            },
        )

    def test_manual_structure_evidence_is_validated_without_mutating_legacy_memory(self):
        memory = {
            "label": "效果图页-客厅",
            "key": "manual",
            "title_aliases": [" Living Room Render ", "Living Room Render", ""],
            "chapter": "spaces",
            "space": "客厅",
            "role": "render",
            "layout_signature": "hero-image-right",
        }
        before = copy.deepcopy(memory)

        evidence = validated_manual_structure_evidence(memory)

        self.assertEqual(memory, before)
        self.assertEqual(evidence["title_aliases"], ["Living Room Render"])
        self.assertEqual(evidence["chapter"], "spaces")
        self.assertEqual(evidence["space"], "客厅")
        self.assertEqual(evidence["role"], "render")
        self.assertEqual(evidence["layout_signature"], "hero-image-right")
        self.assertEqual(validated_manual_structure_evidence({"label": "封面"}), {})


if __name__ == "__main__":
    unittest.main()
