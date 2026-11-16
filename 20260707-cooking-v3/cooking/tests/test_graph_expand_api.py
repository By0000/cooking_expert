import asyncio
import unittest

import server


class FakeStore:
    def __init__(self, label, rows):
        self.label = label
        self.rows = rows
        self.closed = False

    def run(self, query, params=None):
        if "RETURN labels(n) AS labels" in query:
            return [{"labels": [self.label]}]
        if any(marker in query for marker in (
            "RETURN DISTINCT stg.id AS id",
            "RETURN tr.id AS id, tr.name AS name",
            "RETURN st.id AS id, st.name AS name",
        )):
            return self.rows
        raise AssertionError(f"Unexpected query: {query}")

    def close(self):
        self.closed = True


class GraphExpandApiTests(unittest.TestCase):
    def run_expansion(self, node_id, label, rows):
        store = FakeStore(label, rows)
        original_get_store = server.get_store
        server.get_store = lambda: store
        try:
            result = asyncio.run(server.api_graph_expand(node_id))
        finally:
            server.get_store = original_get_store
        self.assertTrue(store.closed)
        return result

    def test_dish_expands_to_l2_phases(self):
        result = self.run_expansion(
            "dish-1",
            "\u83dc\u54c1",
            [
                {"id": "phase-1", "name": "prep", "ord": 1},
                {"id": "phase-2", "name": "cook", "ord": 2},
            ],
        )

        self.assertEqual([node["data"]["type"] for node in result["nodes"]], ["phase", "phase"])
        self.assertEqual([node["data"]["layer"] for node in result["nodes"]], ["L2", "L2"])
        self.assertTrue(all(edge["data"]["source"] == "dish-1" for edge in result["edges"]))

    def test_phase_and_abstract_continue_to_l3_and_l4(self):
        l3_result = self.run_expansion(
            "phase-1",
            "\u9636\u6bb5",
            [{"id": "abstract-1", "name": "prepare"}],
        )
        self.assertEqual(l3_result["nodes"][0]["data"]["type"], "abstract")
        self.assertEqual(l3_result["nodes"][0]["data"]["layer"], "L3")

        l4_result = self.run_expansion(
            "abstract-1",
            "\u62bd\u8c61\u6b65\u9aa4",
            [{"id": "step-1", "name": "cut", "actions": ["slice"]}],
        )
        self.assertEqual(l4_result["nodes"][0]["data"]["type"], "step")
        self.assertEqual(l4_result["nodes"][0]["data"]["layer"], "L4")


if __name__ == "__main__":
    unittest.main()
