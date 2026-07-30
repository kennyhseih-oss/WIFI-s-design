import unittest

from page_structure_recognition import build_page_name_catalog, normalize_page_text, recognize_page_structure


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


if __name__ == "__main__":
    unittest.main()
