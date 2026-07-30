import unittest
from unittest.mock import patch

import server


class CompositionPruningPerformanceTests(unittest.TestCase):
    def test_pruning_reuses_the_provided_library_snapshot(self):
        library = {
            "projects": [
                {
                    "id": "project-1",
                    "storage_mode": "assets",
                    "assets_saved": True,
                    "asset_page_numbers": [1],
                    "slides": [{"classification": {"label": "客厅软装拼贴"}}],
                }
            ],
            "assets": [
                {
                    "id": "asset-1",
                    "project_id": "project-1",
                    "source_page": 1,
                    "category": "家具",
                    "object_type": "单椅",
                    "page_types": ["客厅软装拼贴"],
                    "excluded": False,
                }
            ],
            "composition": [{"type": "客厅软装拼贴", "sources": ["asset-1"]}],
        }

        with patch.object(server, "read_library", side_effect=AssertionError("unexpected library reread")):
            changed = server.prune_composition_sources(library)

        self.assertFalse(changed)
        self.assertEqual(library["composition"][0]["sources"], ["asset-1"])


if __name__ == "__main__":
    unittest.main()
