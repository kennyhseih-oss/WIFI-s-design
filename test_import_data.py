import tempfile
import unittest
from pathlib import Path

from PIL import Image
from pypdf import PdfWriter
from pptx import Presentation
from pptx.util import Inches

import server


class ImportDataTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.original_dirs = {
            "ASSETS_DIR": server.ASSETS_DIR,
            "PREVIEWS_DIR": server.PREVIEWS_DIR,
            "ORIGINALS_DIR": server.ORIGINALS_DIR,
        }
        path_names = {
            "ASSETS_DIR": "assets",
            "PREVIEWS_DIR": "previews",
            "ORIGINALS_DIR": "originals",
        }
        for name in self.original_dirs:
            path = self.root / path_names[name]
            path.mkdir(parents=True, exist_ok=True)
            setattr(server, name, path)

    def tearDown(self):
        for name, value in self.original_dirs.items():
            setattr(server, name, value)
        self.temp_dir.cleanup()

    def test_process_file_counts_pptx_slides_and_extracted_assets(self):
        source = self.root / "source.pptx"
        image = self.root / "asset.png"
        Image.new("RGBA", (240, 160), (160, 120, 80, 255)).save(image)
        presentation = Presentation()
        for index in range(2):
            slide = presentation.slides.add_slide(presentation.slide_layouts[6])
            slide.shapes.add_picture(str(image), Inches(1 + index), Inches(1), width=Inches(2), height=Inches(1))
        presentation.save(source)

        result = server.process_file(source, "ppt-project", "现代")

        self.assertEqual(len(result["slides"]), 2)
        self.assertEqual(len(result["assets"]), 2)
        self.assertEqual({asset["project_id"] for asset in result["assets"]}, {"ppt-project"})

    def test_process_file_counts_pdf_pages_without_inventing_assets(self):
        source = self.root / "source.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=720, height=540)
        writer.add_blank_page(width=720, height=540)
        with source.open("wb") as handle:
            writer.write(handle)

        result = server.process_file(source, "pdf-project", "现代")

        self.assertEqual(len(result["slides"]), 2)
        self.assertEqual(result["assets"], [])
        self.assertEqual(result["template_profile"]["source"], "pdf")

    def test_storage_mode_switch_updates_counts_and_preserves_template_metadata(self):
        library = {"projects": [], "assets": []}
        project = {
            "id": "project",
            "slides": [{"number": 1}, {"number": 2}],
            "storage_mode": "pending",
            "assets_saved": False,
            "template_profile": {"slides": []},
        }
        assets = [
            {"id": "a1", "project_id": "project", "source_page": 1, "category": "家具", "excluded": False},
            {"id": "a2", "project_id": "project", "source_page": 2, "category": "家具", "excluded": False},
        ]
        library["projects"].append(project)
        library["assets"].extend(assets)

        stored = server.set_project_storage_mode(library, project, "assets", [1])
        self.assertEqual({asset["id"] for asset in stored}, {"a1", "a2"})
        self.assertEqual(project["storage_mode"], "assets")
        self.assertTrue(project["assets_saved"])
        self.assertEqual(project["asset_page_numbers"], [1])
        self.assertEqual(project["asset_count"], 1)

        server.set_project_storage_mode(library, project, "template", [2])
        self.assertEqual(project["storage_mode"], "template")
        self.assertTrue(project["template_saved"])
        self.assertEqual(project["template_page_numbers"], [2])
        self.assertTrue(project["assets_saved"])

    def test_upload_size_boundary_rejects_only_above_400_mb(self):
        self.assertIsNone(server.validate_upload_size(400 * 1024 * 1024))
        with self.assertRaisesRegex(ValueError, "400 MB"):
            server.validate_upload_size(400 * 1024 * 1024 + 1)

    def test_upload_cleanup_removes_only_created_artifacts(self):
        original = self.root / "originals" / "new.pptx"
        generated_asset = self.root / "assets" / "generated.png"
        generated_preview = self.root / "previews" / "generated.jpg"
        for path in (original, generated_asset, generated_preview):
            path.write_bytes(b"temporary")

        server.cleanup_upload_artifacts([original, generated_asset, generated_preview])

        self.assertFalse(original.exists())
        self.assertFalse(generated_asset.exists())
        self.assertFalse(generated_preview.exists())


if __name__ == "__main__":
    unittest.main()
