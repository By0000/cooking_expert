import asyncio
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

import server


class FakeStore:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


class LayeredGraphSvgTests(unittest.TestCase):
    def test_graph_endpoint_returns_standalone_svg_with_embedded_styles(self):
        dish = {
            "dish_id": "dish-test",
            "name": "测试菜谱",
            "tags": [],
            "phases": [],
            "abstracts": [],
            "steps": [],
        }
        store = FakeStore()

        with (
            patch.object(server, "get_store", return_value=store),
            patch.object(server, "_collect_dish_export", return_value=dish),
        ):
            result = asyncio.run(server.api_graph_layered("dish-test"))

        root = ET.fromstring(result["svg"])
        namespace = "{http://www.w3.org/2000/svg}"

        self.assertTrue(store.closed)
        self.assertEqual(root.tag, f"{namespace}svg")
        self.assertIsNotNone(root.find(f"{namespace}style"))
        self.assertIn(".graph-node", root.findtext(f"{namespace}style"))
        self.assertTrue(server._render_layered_graph_svg(dish).startswith("<section"))


if __name__ == "__main__":
    unittest.main()
