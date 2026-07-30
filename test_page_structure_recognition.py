import unittest

from page_structure_recognition import build_page_name_catalog, normalize_page_text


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


if __name__ == "__main__":
    unittest.main()
