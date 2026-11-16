import asyncio
import io
import tempfile
import unittest
from pathlib import Path

from fastapi import UploadFile

import server


class UploadEndpointTests(unittest.TestCase):
    def test_upload_endpoint_persists_workspace_file_and_returns_queue_result(self):
        expected = {
            "status": "queued",
            "input_filename": "recipe.txt",
            "input_type": "text",
        }
        calls = []

        def fake_process(filename, content):
            calls.append((filename, content))
            return expected

        with tempfile.TemporaryDirectory() as temp_dir:
            original_workspace = server.WORKSPACE
            original_process = server.stage_uploaded_recipe
            server.WORKSPACE = Path(temp_dir)
            server.stage_uploaded_recipe = fake_process
            try:
                upload = UploadFile(filename="recipe.txt", file=io.BytesIO(b"recipe body"))
                result = asyncio.run(server.api_upload_recipe(upload))
            finally:
                server.WORKSPACE = original_workspace
                server.stage_uploaded_recipe = original_process

            self.assertEqual((Path(temp_dir) / "recipe.txt").read_bytes(), b"recipe body")

        self.assertEqual(calls, [("recipe.txt", b"recipe body")])
        self.assertEqual(result["status"], "queued")
        self.assertEqual(result["input_type"], "text")


if __name__ == "__main__":
    unittest.main()
