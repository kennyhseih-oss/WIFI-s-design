import hashlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
from pptx import Presentation
from pptx.util import Inches
from reportlab.pdfgen import canvas as pdf_canvas

import server
from server import extract_template_profile


class TemplateLearningTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.source = self.root / "source.pptx"
        self.images = []
        presentation = Presentation()
        presentation.slides.add_slide(presentation.slide_layouts[6])
        for index, color in enumerate(((210, 180, 140, 255), (90, 130, 170, 255), (170, 120, 90, 255)), start=1):
            image_path = self.root / f"image-{index}.png"
            Image.new("RGBA", (320 + index * 40, 180 + index * 20), color).save(image_path)
            self.images.append(image_path)
            slide = presentation.slides[index - 1]
            picture = slide.shapes.add_picture(str(image_path), Inches(index), Inches(1), width=Inches(3), height=Inches(2))
            picture.crop_left = 0.1
            picture.crop_right = 0.05
            if index < 3:
                presentation.slides.add_slide(presentation.slide_layouts[6])
        presentation.save(self.source)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_learning_only_returns_selected_pages(self):
        profile = extract_template_profile(self.source, slide_numbers=[2])
        self.assertEqual(profile["slide_count"], 1)
        self.assertEqual([slide["number"] for slide in profile["slides"]], [2])

    def test_pdf_template_learning_preserves_canvas_ratio_and_slot_layout_metadata(self):
        source = self.root / "source.pdf"
        pdf = pdf_canvas.Canvas(str(source), pagesize=(720, 540))
        pdf.drawImage(str(self.images[0]), 72, 72, width=360, height=270)
        pdf.showPage()
        pdf.setPageSize((612, 792))
        pdf.drawImage(str(self.images[1]), 72, 144, width=306, height=396)
        pdf.save()

        profile = extract_template_profile(source, slide_numbers=[2])

        self.assertEqual(profile["source"], "pdf")
        self.assertEqual(profile["slide_count"], 1)
        slide = profile["slides"][0]
        layout = slide["layout"]
        self.assertEqual(slide["number"], 2)
        self.assertEqual(layout["canvas"], {"width": 612.0, "height": 792.0})
        self.assertAlmostEqual(layout["perspective"]["canvas_aspect_ratio"], 612 / 792, places=6)
        self.assertEqual(layout["perspective"]["depth_order"][0]["slot"], 0)
        self.assertEqual(layout["perspective"]["depth_order"][0]["layer_index"], 0)
        self.assertAlmostEqual(layout["elements"][1]["aspect_ratio"], 612 / 792, places=6)

    def test_template_page_selection_deduplicates_and_excludes_deleted_pages(self):
        project = {
            "slides": [
                {"number": 1},
                {"number": 2, "deleted": True},
                {"number": 3},
            ],
        }

        selected = server.normalize_project_slide_numbers(project, [3, 1, 3, 2, 99])

        self.assertEqual(selected, [1, 3])
        with self.assertRaisesRegex(ValueError, "至少勾选一个"):
            server.normalize_project_slide_numbers(project, [2, 99])

    def test_repeated_template_learning_replaces_profile_with_latest_selected_pages(self):
        project = {
            "slides": [{"number": number} for number in (1, 2, 3)],
            "template_profile": extract_template_profile(self.source, slide_numbers=[1, 2, 3]),
            "template_page_numbers": [1, 2],
            "storage_mode": "template",
        }
        library = {"projects": [project], "assets": []}

        server.set_project_storage_mode(library, project, "template", [2, 3, 3])

        self.assertEqual(project["template_page_numbers"], [2, 3])
        self.assertEqual(
            [slide["number"] for slide in project["template_profile"]["slides"]],
            [2, 3],
        )

    def test_template_learning_persists_page_perspective_metadata(self):
        profile = extract_template_profile(self.source, slide_numbers=[2])
        layout = profile["slides"][0]["layout"]
        perspective = layout["perspective"]

        self.assertEqual(perspective["version"], 1)
        self.assertAlmostEqual(
            perspective["canvas_aspect_ratio"],
            layout["canvas"]["width"] / layout["canvas"]["height"],
            places=6,
        )
        self.assertEqual(len(perspective["depth_order"]), 1)
        self.assertEqual(perspective["depth_order"][0]["shape_path"], layout["elements"][0]["shape_path"])

    def test_group_coordinates_are_mapped_to_absolute_slide_geometry(self):
        result = server.apply_template_transform(
            (300, 500, 200, 100),
            {"offset_x": 100, "offset_y": 50, "scale_x": 2.0, "scale_y": 0.5},
        )
        self.assertEqual(result, (700, 300, 400, 50))

    def test_lowest_large_image_slot_is_learned_as_background_role(self):
        role = server.infer_template_slot_role(
            {"layer_index": 0, "left": 0.0, "top": 0.1, "width": 1.0, "height": 0.8},
            {"category": "家具", "subcategory": "其他", "object_type": ""},
        )
        self.assertEqual(role["required_category"], "方案背景/氛围")
        self.assertEqual(role["required_object_type"], "场景底图")
        self.assertEqual(role["placement_mode"], "cover")

    def test_template_learning_excludes_images_fully_outside_slide_canvas(self):
        source = self.root / "outside-canvas.pptx"
        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        slide.shapes.add_picture(str(self.images[0]), Inches(1), Inches(1), width=Inches(2), height=Inches(1))
        slide.shapes.add_picture(
            str(self.images[1]),
            presentation.slide_width + Inches(1),
            Inches(1),
            width=Inches(2),
            height=Inches(1),
        )
        presentation.save(source)

        profile = extract_template_profile(source, slide_numbers=[1])
        image_slots = [item for item in profile["slides"][0]["layout"]["elements"] if item["kind"] == "image"]

        self.assertEqual(len(image_slots), 1)

    def test_image_slot_records_geometry_layer_and_existing_taxonomy(self):
        asset = {
            "id": "asset-2",
            "source_page": 2,
            "content_hash": hashlib.sha256(self.images[1].read_bytes()).hexdigest(),
            "category": "家具",
            "subcategory": "休闲单椅",
            "object_type": "单椅",
            "page_types": ["软装方案拼贴-客厅"],
        }
        profile = extract_template_profile(self.source, slide_numbers=[2], assets=[asset])
        image_slots = [item for item in profile["slides"][0]["layout"]["elements"] if item["kind"] == "image"]
        self.assertEqual(len(image_slots), 1)
        slot = image_slots[0]
        self.assertEqual(slot["source_asset_id"], "asset-2")
        self.assertEqual(slot["required_category"], "家具")
        self.assertEqual(slot["required_subcategory"], "休闲单椅")
        self.assertEqual(slot["required_object_type"], "单椅")
        self.assertEqual(slot["required_page_types"], ["软装方案拼贴-客厅"])
        self.assertEqual(len(slot["shape_path"]), 1)
        self.assertGreaterEqual(slot["layer_index"], 0)
        self.assertGreater(slot["aspect_ratio"], 0)

    def test_export_preserves_unassigned_template_picture(self):
        source = self.root / "partial-replacement.pptx"
        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        slide.shapes.add_picture(str(self.images[0]), Inches(1), Inches(1), width=Inches(2), height=Inches(1))
        slide.shapes.add_picture(str(self.images[1]), Inches(4), Inches(1), width=Inches(2), height=Inches(1))
        slide.shapes.add_picture(
            str(self.images[2]),
            presentation.slide_width + Inches(1),
            Inches(1),
            width=Inches(2),
            height=Inches(1),
        )
        presentation.save(source)
        source_assets = [
            {
                "id": f"source-{index}",
                "source_page": 1,
                "content_hash": hashlib.sha256(image.read_bytes()).hexdigest(),
                "category": "家具",
                "subcategory": "休闲单椅",
                "object_type": "单椅",
            }
            for index, image in enumerate(self.images[:2], start=1)
        ]
        profile = extract_template_profile(source, slide_numbers=[1], assets=source_assets)
        asset_root = self.root / "partial-assets"
        asset_root.mkdir()
        replacement_path = asset_root / "replacement.png"
        Image.new("RGBA", (300, 160), (20, 180, 90, 255)).save(replacement_path)
        library = {
            "projects": [{
                "id": "template-project",
                "source_url": "/media/originals/partial-replacement.pptx",
                "template_saved": True,
                "template_learned": True,
                "template_page_numbers": [1],
                "template_profile": profile,
            }],
            "assets": [{
                "id": "replacement",
                "filename": replacement_path.name,
                "category": "家具",
                "subcategory": "休闲单椅",
                "object_type": "单椅",
                "excluded": False,
            }],
            "composition_template_project_id": "template-project",
            "composition": [{"id": "page-1", "order": 1, "type": "测试", "slide_number": 1, "sources": ["replacement"]}],
        }
        output = self.root / "partial-output.pptx"

        server.export_composition_pptx(
            library,
            output,
            originals_dir=self.root,
            assets_dir=asset_root,
            temp_root=self.root / "partial-scratch",
        )

        exported = Presentation(output)
        pictures = [shape for shape in exported.slides[0].shapes if shape.shape_type == 13]
        self.assertEqual(len(pictures), 2)

    def test_duplicate_single_member_composite_matches_its_later_page_occurrence(self):
        shape = SimpleNamespace(shape_id=10, template_slot_area=0.525409)
        asset = {
            "id": "deduplicated-background",
            "source_page": 50,
            "source_pages": [50, 51],
            "source_occurrences": [
                {"project_id": "template-project", "source_page": 50, "source_name": "source.pptx"},
                {"project_id": "template-project", "source_page": 51, "source_name": "source.pptx"},
            ],
            "group_id": "slide-50-group-34",
            "is_composite": True,
            "group_member_count": 1,
            "slide_area": 0.574823,
            "category": "方案背景/氛围",
            "subcategory": "页面背景/氛围图",
            "object_type": "场景底图",
            "excluded": False,
        }

        match = server.template_asset_for_shape(
            shape,
            51,
            [asset],
            "slide-51-group-9:member-1",
        )

        self.assertIsNotNone(match)
        self.assertEqual(match["id"], "deduplicated-background")

    def test_duplicate_composite_does_not_match_a_different_sized_group_slot(self):
        shape = SimpleNamespace(shape_id=13, template_slot_area=0.012839)
        asset = {
            "id": "deduplicated-background",
            "source_page": 50,
            "source_occurrences": [
                {"project_id": "template-project", "source_page": 50, "source_name": "source.pptx"},
                {"project_id": "template-project", "source_page": 51, "source_name": "source.pptx"},
            ],
            "group_id": "slide-50-group-34",
            "is_composite": True,
            "group_member_count": 1,
            "slide_area": 0.574823,
            "category": "方案背景/氛围",
            "object_type": "场景底图",
            "excluded": False,
        }

        match = server.template_asset_for_shape(shape, 51, [asset], "slide-51-group-20:member-4")

        self.assertIsNone(match)

    def test_multi_member_composite_does_not_bind_to_one_group_child_slot(self):
        shape = SimpleNamespace(shape_id=6)
        asset = {
            "id": "bed-group",
            "source_page": 32,
            "group_member_key": "slide-32-group-10:member-1",
            "source_shape_key": "slide-32-shape-6",
            "grouped_asset": True,
            "group_member_count": 2,
            "category": "家具",
            "object_type": "卧室家具&地毯组合",
            "excluded": False,
        }

        match = server.template_asset_for_shape(
            shape,
            32,
            [asset],
            "slide-32-group-10:member-1",
        )

        self.assertIsNone(match)

    @unittest.skipUnless(Path(r"C:\Program Files\office2016\Office16\POWERPNT.EXE").exists(), "PowerPoint is required")
    def test_mur_design_exports_three_composition_pages(self):
        source_assets = []
        for index, image_path in enumerate(self.images, start=1):
            source_assets.append({
                "id": f"source-{index}",
                "source_page": index,
                "content_hash": hashlib.sha256(image_path.read_bytes()).hexdigest(),
                "category": "家具",
                "subcategory": "休闲单椅",
                "object_type": "单椅",
                "page_types": ["软装方案拼贴-客厅"],
            })
        profile = extract_template_profile(self.source, slide_numbers=[1, 2, 3], assets=source_assets)
        asset_root = self.root / "assets"
        asset_root.mkdir()
        replacement_assets = []
        for index, color in enumerate(((20, 210, 80, 255), (230, 40, 120, 255), (40, 80, 230, 255)), start=1):
            filename = f"replacement-{index}.png"
            Image.new("RGBA", (260, 360), color).save(asset_root / filename)
            replacement_assets.append({
                "id": f"replacement-{index}",
                "filename": filename,
                "category": "家具",
                "subcategory": "休闲单椅",
                "object_type": "单椅",
                "excluded": False,
            })
        library = {
            "projects": [{
                "id": "template-project",
                "source_url": "/media/originals/source.pptx",
                "template_saved": True,
                "template_learned": True,
                "template_page_numbers": [1, 2, 3],
                "template_profile": profile,
            }],
            "assets": replacement_assets,
            "composition_template_project_id": "template-project",
            "composition": [
                {"id": f"page-{index}", "order": index, "type": "软装方案拼贴-客厅", "slide_number": index, "sources": [f"replacement-{index}"]}
                for index in range(1, 4)
            ],
        }
        output = self.root / "mur-design-test.pptx"
        result = server.export_composition_pptx(
            library,
            output,
            originals_dir=self.root,
            assets_dir=asset_root,
            temp_root=self.root / "scratch",
        )
        self.assertTrue(output.exists())
        exported = Presentation(output)
        self.assertEqual(len(exported.slides), 3)
        self.assertEqual(result["slide_count"], 3)
        self.assertEqual(result["replaced_count"], 3)
        for index, slide in enumerate(exported.slides):
            inserted = [shape for shape in slide.shapes if shape.name.startswith("Mur Design Asset")]
            self.assertEqual(len(inserted), 1)
            expected_shape_id = next(item for item in profile["slides"][index]["layout"]["elements"] if item["kind"] == "image")["shape_id"]
            self.assertEqual(inserted[0].shape_id, expected_shape_id)
            self.assertAlmostEqual(inserted[0].crop_left, 0.0, places=3)
            self.assertAlmostEqual(inserted[0].crop_right, 0.0, places=3)


class CompositionPlanTests(unittest.TestCase):
    def test_template_slot_match_score_prefers_matching_aspect_ratio(self):
        slot = {
            "required_category": "家具",
            "required_subcategory": "其他",
            "required_object_type": "床尾凳",
            "aspect_ratio": 2.5,
        }
        wide = {
            "id": "wide",
            "category": "家具",
            "subcategory": "其他",
            "object_type": "床尾凳",
            "aspect_ratio": 2.4,
        }
        square = {
            "id": "square",
            "category": "家具",
            "subcategory": "其他",
            "object_type": "床尾凳",
            "aspect_ratio": 1.0,
        }

        self.assertGreater(
            server.template_slot_match_score(slot, wide, 1),
            server.template_slot_match_score(slot, square, 0),
        )

    def test_trim_transparent_border_removes_empty_png_margin(self):
        image = Image.new("RGBA", (100, 80), (0, 0, 0, 0))
        image.paste((240, 180, 90, 255), (20, 15, 80, 65))

        trimmed = server.trim_transparent_border(image)

        self.assertEqual(trimmed.size, (60, 50))

    def test_direction_signal_mirrors_replacement_to_match_template(self):
        template = Image.new("RGBA", (100, 60), (0, 0, 0, 0))
        template.paste((240, 180, 90, 255), (5, 5, 45, 55))
        template.paste((240, 180, 90, 255), (55, 35, 95, 55))
        replacement = Image.new("RGBA", (100, 60), (0, 0, 0, 0))
        replacement.paste((240, 180, 90, 255), (5, 35, 45, 55))
        replacement.paste((240, 180, 90, 255), (55, 5, 95, 55))

        self.assertLess(server.image_direction_signal(template), 0)
        self.assertGreater(server.image_direction_signal(replacement), 0)
        self.assertTrue(server.should_mirror_image(replacement, template))

    def test_fit_width_fills_furniture_slot_without_stretching(self):
        image = Image.new("RGBA", (100, 60), (0, 0, 0, 0))
        image.paste((240, 180, 90, 255), (10, 5, 90, 55))

        fitted = server.fit_composition_image(image, (200, 80), "fit-width")

        self.assertEqual(fitted.size, (200, 80))
        self.assertGreaterEqual(fitted.getchannel("A").getbbox()[2], 185)

    def test_preview_canvas_restores_template_aspect_ratio(self):
        image = Image.new("RGBA", (1600, 900), (245, 242, 237, 255))

        restored = server.resize_preview_canvas_to_template_ratio(image, 15119350, 10691813)

        self.assertEqual(restored.size, (1600, 1131))

    def test_template_perspective_metadata_tracks_ground_slots_and_anchor(self):
        layout = {
            "canvas": {"width": 1000, "height": 800},
            "elements": [
                {
                    "kind": "image",
                    "slot": 2,
                    "shape_path": [30],
                    "left": 0.2,
                    "top": 0.55,
                    "width": 0.6,
                    "height": 0.28,
                    "layer_index": 3,
                    "required_category": "地毯",
                    "required_object_type": "地毯",
                },
                {
                    "kind": "image",
                    "slot": 3,
                    "shape_path": [31],
                    "left": 0.3,
                    "top": 0.35,
                    "width": 0.2,
                    "height": 0.2,
                    "layer_index": 5,
                    "required_category": "家具",
                    "required_object_type": "茶几",
                },
            ],
        }

        metadata = server.derive_template_perspective_metadata(layout)

        self.assertEqual(metadata["version"], 1)
        self.assertAlmostEqual(metadata["canvas_aspect_ratio"], 1.25)
        self.assertEqual(metadata["ground_slots"], [{
            "slot": 2,
            "shape_path": [30],
            "layer_index": 3,
            "anchor": {"x": 0.5, "y": 0.83},
        }])
        self.assertEqual(metadata["ground_anchor"], {"x": 0.5, "y": 0.83})

    def test_template_perspective_does_not_treat_furniture_rug_combo_as_ground(self):
        layout = {
            "canvas": {"width": 1000, "height": 800},
            "elements": [{
                "kind": "image",
                "slot": 1,
                "shape_path": [20],
                "left": 0.2,
                "top": 0.4,
                "width": 0.6,
                "height": 0.4,
                "layer_index": 2,
                "required_category": "家具",
                "required_subcategory": "卧室家具&地毯组合",
                "required_object_type": "卧室家具&地毯组合",
            }],
        }

        metadata = server.derive_template_perspective_metadata(layout)

        self.assertEqual(metadata["ground_slots"], [])
        self.assertIsNone(metadata["ground_anchor"])
        self.assertEqual(len(metadata["depth_order"]), 1)

    def test_template_perspective_handles_empty_layout(self):
        metadata = server.derive_template_perspective_metadata({})

        self.assertEqual(metadata["canvas_aspect_ratio"], 0.0)
        self.assertEqual(metadata["ground_slots"], [])
        self.assertIsNone(metadata["ground_anchor"])
        self.assertEqual(metadata["depth_order"], [])

    def make_library(self):
        slots = [
            {
                "kind": "image",
                "slot": 0,
                "shape_path": [8],
                "layer_index": 0,
                "required_category": "方案背景/氛围",
                "required_subcategory": "页面背景",
                "required_object_type": "场景底图",
                "placement_mode": "cover",
            },
            {
                "kind": "image",
                "slot": 1,
                "shape_path": [10],
                "layer_index": 4,
                "source_asset_id": "chair",
                "required_category": "家具",
                "required_subcategory": "休闲单椅",
                "required_object_type": "单椅",
                "placement_mode": "contain",
            },
        ]
        return {
            "projects": [
                {
                    "id": "template-project",
                    "source_url": "/media/originals/source.pptx",
                    "template_saved": True,
                    "template_learned": True,
                    "template_page_numbers": [12],
                    "template_profile": {
                        "slide_count": 1,
                        "slides": [{"number": 12, "page_label": "软装方案拼贴-客厅", "layout": {"elements": slots}}],
                    },
                }
            ],
            "assets": [
                {"id": "chair", "filename": "chair.png", "category": "家具", "subcategory": "休闲单椅", "object_type": "单椅", "excluded": False},
                {"id": "background", "filename": "background.png", "category": "方案背景/氛围", "subcategory": "页面背景", "object_type": "场景底图", "excluded": False},
                {"id": "style", "filename": "style.png", "category": "空间效果图", "object_type": "其他空间效果图", "library_scope": "style", "excluded": False},
            ],
            "composition_template_project_id": "template-project",
            "composition": [
                {"id": "page-1", "order": 1, "type": "软装方案拼贴-客厅", "label": "软装方案拼贴-客厅", "slide_number": 12, "sources": ["chair", "style", "background"]}
            ],
        }

    def test_export_plan_matches_sources_to_learned_slot_categories(self):
        plan = server.build_composition_export_plan(self.make_library())
        self.assertEqual(plan["source_name"], "source.pptx")
        self.assertEqual(len(plan["pages"]), 1)
        self.assertEqual(plan["pages"][0]["perspective"]["version"], 1)
        assignments = plan["pages"][0]["assignments"]
        self.assertEqual([item["source_asset_id"] for item in assignments], ["background", "chair"])
        self.assertEqual(assignments[0]["placement_mode"], "cover")
        self.assertEqual(assignments[1]["placement_mode"], "contain")
        self.assertEqual(assignments[1]["template_source_asset_id"], "chair")

    def test_legacy_composition_pages_get_perspective_metadata_on_read(self):
        library = self.make_library()
        pages = server.composition_pages_with_perspective(library)

        self.assertEqual(len(pages), 1)
        self.assertEqual(pages[0]["perspective"]["version"], 1)
        self.assertEqual(len(pages[0]["perspective"]["depth_order"]), 2)

    def test_export_plan_rejects_a_page_without_usable_library_images(self):
        library = self.make_library()
        library["composition"][0]["sources"] = ["style"]
        with self.assertRaisesRegex(ValueError, "选择图片"):
            server.build_composition_export_plan(library)

    def test_export_plan_rejects_pending_asset(self):
        library = self.make_library()
        library["assets"][0]["review_state"] = "pending"
        with self.assertRaisesRegex(ValueError, "待确认"):
            server.build_composition_export_plan(library)

    def test_export_rejects_missing_asset_file_before_writing_output(self):
        library = self.make_library()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = Presentation()
            source.slides.add_slide(source.slide_layouts[6])
            source.save(root / "source.pptx")
            output = root / "missing-asset-output.pptx"
            with self.assertRaisesRegex(FileNotFoundError, "找不到资料库图片"):
                server.export_composition_pptx(
                    library,
                    output,
                    originals_dir=root,
                    assets_dir=root / "missing-assets",
                    temp_root=root / "missing-scratch",
                )

    def test_delivery_check_rejects_invalid_pptx(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "invalid-output.pptx"
            output.write_bytes(b"not a pptx")
            with self.assertRaisesRegex(ValueError, "交付文件"):
                server.validate_composition_export_delivery(output, expected_slide_count=1)

    def test_unknown_slot_cannot_consume_an_exact_asset_needed_by_a_later_slot(self):
        slots = [
            {
                "kind": "image",
                "slot": 0,
                "shape_path": [6, 7],
                "layer_index": 1,
                "required_category": "待确认",
                "required_subcategory": "其他",
            },
            {
                "kind": "image",
                "slot": 1,
                "shape_path": [10],
                "layer_index": 2,
                "source_asset_id": "chair",
                "required_category": "家具",
                "required_subcategory": "休闲单椅",
                "required_object_type": "单椅",
            },
        ]
        assets = [
            {"id": "chair", "category": "家具", "subcategory": "休闲单椅", "object_type": "单椅"},
        ]

        assignments = server.assign_assets_to_template_slots(slots, assets)

        self.assertEqual([(item["slot"], item["source_asset_id"]) for item in assignments], [(1, "chair")])

    def test_exact_deduplicated_asset_can_fill_all_of_its_original_occurrences(self):
        slots = [
            {
                "kind": "image",
                "slot": slot,
                "shape_path": [shape_id],
                "layer_index": slot,
                "source_asset_id": "chair",
                "required_category": "家具",
                "required_subcategory": "休闲单椅",
                "required_object_type": "单椅",
            }
            for slot, shape_id in enumerate((10, 11))
        ]
        assets = [
            {"id": "chair", "category": "家具", "subcategory": "休闲单椅", "object_type": "单椅"},
        ]

        assignments = server.assign_assets_to_template_slots(slots, assets)

        self.assertEqual([(item["slot"], item["source_asset_id"]) for item in assignments], [(0, "chair"), (1, "chair")])

    def test_incompatible_asset_is_not_forced_into_a_known_slot(self):
        slots = [
            {
                "kind": "image",
                "slot": 0,
                "shape_path": [10],
                "layer_index": 0,
                "required_category": "灯具",
                "required_subcategory": "其他吊灯",
                "required_object_type": "吊灯",
            },
        ]
        assets = [
            {"id": "sculpture", "category": "艺术品", "subcategory": "雕塑", "object_type": "雕塑"},
        ]

        assignments = server.assign_assets_to_template_slots(slots, assets)

        self.assertEqual(assignments, [])

    def test_slot_override_has_priority_over_automatic_matching(self):
        slots = [
            {
                "kind": "image",
                "slot": 0,
                "shape_path": [10],
                "layer_index": 0,
                "required_category": "家具",
                "required_object_type": "单椅",
            },
        ]
        assets = [
            {"id": "chair-a", "category": "家具", "object_type": "单椅"},
            {"id": "chair-b", "category": "家具", "object_type": "单椅"},
        ]

        assignments = server.assign_assets_to_template_slots(slots, assets, {"10": "chair-b"})

        self.assertEqual([(item["slot"], item["source_asset_id"]) for item in assignments], [(0, "chair-b")])

    def test_suggestion_rotates_to_eligible_asset_instead_of_reusing_template_source(self):
        library = self.make_library()
        library["projects"].append({"id": "source-project", "assets_saved": True, "storage_mode": "assets"})
        library["assets"].extend([
            {"id": "chair-alt", "project_id": "source-project", "category": "家具", "object_type": "单椅", "page_types": ["软装方案拼贴-客厅"], "excluded": False},
            {"id": "background-alt", "project_id": "source-project", "category": "方案背景/氛围", "object_type": "场景底图", "page_types": ["软装方案拼贴-客厅"], "excluded": False},
        ])

        suggestion = server.suggest_composition_page(library, "template-project", 12, "软装方案拼贴-客厅", variation=0)

        self.assertEqual(set(suggestion["slot_assignments"].values()), {"chair-alt", "background-alt"})
        self.assertNotIn("chair", suggestion["sources"])

    def test_suggestion_does_not_cross_page_usage(self):
        library = self.make_library()
        library["projects"].append({"id": "source-project", "assets_saved": True, "storage_mode": "assets"})
        library["assets"].append({
            "id": "story-chair", "project_id": "source-project", "category": "家具", "object_type": "单椅",
            "page_types": ["故事线"], "excluded": False,
        })

        suggestion = server.suggest_composition_page(library, "template-project", 12, "软装方案拼贴-客厅", variation=0)

        self.assertNotIn("story-chair", suggestion["sources"])

    def test_suggestion_does_not_fallback_to_wrong_object_in_same_category(self):
        library = self.make_library()
        library["projects"][0]["template_profile"]["slides"][0]["layout"]["elements"] = [{
            "kind": "image",
            "slot": 0,
            "shape_path": [10],
            "layer_index": 0,
            "required_category": "家具",
            "required_subcategory": "其他家具",
            "required_object_type": "茶几",
        }]
        library["projects"].append({"id": "source-project", "assets_saved": True, "storage_mode": "assets"})
        library["assets"] = [{
            "id": "bed",
            "project_id": "source-project",
            "category": "家具",
            "subcategory": "卧室家具",
            "object_type": "床",
            "page_types": ["软装方案拼贴-客厅"],
            "excluded": False,
        }]

        suggestion = server.suggest_composition_page(
            library,
            "template-project",
            12,
            "软装方案拼贴-客厅",
        )

        self.assertNotIn("10", suggestion["slot_assignments"])
        self.assertNotIn("bed", suggestion["sources"])

    def test_export_requires_explicit_confirmation(self):
        self.assertFalse(server.composition_export_is_confirmed({"confirmed": False}))
        self.assertFalse(server.composition_export_is_confirmed({}))
        self.assertTrue(server.composition_export_is_confirmed({"confirmed": True}))


if __name__ == "__main__":
    unittest.main()
