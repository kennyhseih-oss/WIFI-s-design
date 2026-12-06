import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw

import asset_intelligence as ai
import server


class AssetIntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _save_pattern_image(self, name: str, fmt: str = "PNG", quality: int = 95) -> Path:
        img = Image.new("RGB", (160, 120), (240, 236, 228))
        draw = ImageDraw.Draw(img)
        draw.rectangle((10, 20, 75, 100), fill=(90, 62, 48))
        draw.ellipse((85, 15, 150, 95), fill=(42, 98, 92))
        path = self.root / name
        save_kwargs = {"quality": quality} if fmt == "JPEG" else {}
        img.save(path, format=fmt, **save_kwargs)
        return path

    def test_dhash_matches_recompressed_and_distinguishes_different(self):
        png_path = self._save_pattern_image("chair.png", "PNG")
        jpg_path = self._save_pattern_image("chair.jpg", "JPEG", quality=65)
        other = Image.new("RGB", (160, 120), (30, 30, 35))
        ImageDraw.Draw(other).rectangle((90, 10, 155, 110), fill=(220, 200, 180))
        other_path = self.root / "other.png"
        other.save(other_path, format="PNG")

        h_png = ai.compute_dhash(png_path)
        h_jpg = ai.compute_dhash(jpg_path)
        h_other = ai.compute_dhash(other_path)
        self.assertEqual(len(h_png), 16)
        self.assertLessEqual(ai.dhash_distance(h_png, h_jpg), ai.PERCEPTUAL_HASH_MAX_DISTANCE)
        self.assertGreater(ai.dhash_distance(h_png, h_other), ai.PERCEPTUAL_HASH_MAX_DISTANCE)

    def test_junk_detector_catches_shadow_sliver_empty_and_off_canvas(self):
        # Semi-transparent dark rug shadow
        shadow = Image.new("RGBA", (240, 120), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).polygon([(30, 90), (210, 90), (190, 40), (50, 40)], fill=(4, 4, 4, 110))
        shadow_path = self.root / "rug_shadow.png"
        shadow.save(shadow_path)
        is_junk, reason = ai.detect_junk_asset({}, shadow_path)
        self.assertTrue(is_junk)
        self.assertIn("阴影", reason)

        # Extreme sliver from PDF->PPT slice
        sliver = Image.new("RGB", (400, 12), (180, 170, 160))
        sliver_path = self.root / "sliver.png"
        sliver.save(sliver_path)
        self.assertTrue(ai.detect_junk_asset({}, sliver_path)[0])

        # Off-canvas picture
        normal_path = self._save_pattern_image("normal.png")
        self.assertTrue(ai.detect_junk_asset({"off_canvas": True}, normal_path)[0])

        # Normal furniture picture must NOT be quarantined
        self.assertFalse(ai.detect_junk_asset({}, normal_path)[0])

    def test_perceptual_hash_memory_for_classification_and_exclusion(self):
        png_path = self._save_pattern_image("sofa.png", "PNG")
        jpg_path = self._save_pattern_image("sofa.jpg", "JPEG", quality=60)
        d_png = ai.compute_dhash(png_path)
        d_jpg = ai.compute_dhash(jpg_path)

        library = {"asset_classification_memory": [], "asset_exclusion_memory": []}
        project = {"id": "p1", "style": "法式"}
        slide = {"number": 1, "classification": {"key": "collage", "label": "软装方案拼贴-客厅"}}

        source_asset = {
            "id": "a1",
            "content_hash": "a" * 64,
            "perceptual_hash": d_png,
            "category": "家具",
            "subcategory": "单人沙发",
            "object_type": "单人沙发",
            "page_types": ["软装方案拼贴-客厅"],
        }
        server.remember_manual_asset_classification(library, project, source_asset)

        recompressed_asset = {
            "id": "a2",
            "content_hash": "b" * 64,
            "perceptual_hash": d_jpg,
        }
        matched = server.remembered_asset_result(library, recompressed_asset, project, slide)
        self.assertIsNotNone(matched)
        self.assertEqual(matched["category"], "家具")
        self.assertEqual(matched["object_type"], "单人沙发")

        # Exclusion memory also matches near-identical shadow via dHash, unless manual priority
        deleted_asset = {
            "id": "d1",
            "project_id": "p1",
            "content_hash": "c" * 64,
            "perceptual_hash": d_png,
            "classification_source": "manual-delete",
            "source_page": 2,
        }
        server.remember_manual_asset_exclusion(library, deleted_asset)
        similar_candidate = {"id": "d2", "content_hash": "d" * 64, "perceptual_hash": d_jpg}
        self.assertIsNotNone(server.remembered_asset_exclusion(library, similar_candidate))

        manual_protected = dict(similar_candidate, classification_source="manual")
        self.assertIsNone(server.remembered_asset_exclusion(library, manual_protected))

    def test_memory_prompt_hints_prioritize_matching_page_type(self):
        library = {
            "asset_classification_memory": [
                {"category": "待确认", "object_type": "", "page_types": ["软装方案拼贴-客厅"]},
                {"category": "灯具", "object_type": "吊灯", "page_types": ["软装方案拼贴-餐厅"]},
                {"category": "方案背景/氛围", "object_type": "场景底图", "page_types": ["软装方案拼贴-客厅"]},
            ]
        }
        hint = ai.format_memory_prompt_hints(library, page_label="软装方案拼贴-客厅", limit=2)
        self.assertIn("方案背景/氛围/场景底图", hint)
        self.assertLess(hint.index("场景底图"), hint.index("吊灯"))
        self.assertNotIn("待确认", hint)

    def test_prune_composition_sources_short_circuits_without_sources(self):
        self.assertFalse(server.prune_composition_sources({"composition": [], "assets": [], "projects": []}))
        self.assertFalse(server.prune_composition_sources({"composition": [{"sources": []}], "assets": [], "projects": []}))


if __name__ == "__main__":
    unittest.main()
