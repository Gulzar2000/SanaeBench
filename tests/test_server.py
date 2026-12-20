import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from sanaebench.server import create_server


class TestServer(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.results_dir = Path(self.tmp.name) / "results"
        run_dir = self.results_dir / "demo_run"
        run_dir.mkdir(parents=True)
        (run_dir / "result.json").write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "benchmark_id": "sanaebench-v1.0",
                    "benchmark_name": "SanaeBench v1.0",
                    "run_id": "demo_run",
                    "created_at": "2026-12-20T00:00:00+00:00",
                    "model": {"name": "demo-llm", "quantization": "Q4_K_M"},
                    "tasks": {},
                    "scoring": {"scorer": None, "tasks": {}},
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        self.server = create_server(host="127.0.0.1", port=0, results_dir=self.results_dir)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def _get(self, path: str):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}") as resp:
            return resp.status, resp.read().decode("utf-8")

    def test_index_and_api_endpoints(self) -> None:
        status, html = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("SanaeBench v1.0", html)

        status, tasks_raw = self._get("/api/tasks")
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(tasks_raw)["tasks"]), 10)

        status, results_raw = self._get("/api/results")
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(results_raw)["results"]), 1)

        # Save manual scores via POST
        body = json.dumps(
            {
                "scorer": "human",
                "tasks": {
                    "01_world_knowledge": {
                        "status": "scored",
                        "criteria": {"name": 1.0, "identity": 1.0},
                        "note": "manual test",
                    }
                },
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/results/demo_run/scores",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        self.assertTrue(data["ok"])
        self.assertEqual(data["summary"]["total_score"], 2.0)
        self.assertTrue((self.results_dir / "demo_run" / "report.md").exists())

        status, lb_raw = self._get("/api/leaderboard")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(lb_raw)["entries"][0]["total_score"], 2.0)

    def test_path_traversal_rejected(self) -> None:
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/api/results/..%2F..%2Fetc%2Fpasswd")
        self.assertIn(ctx.exception.code, (400, 403, 404))


if __name__ == "__main__":
    unittest.main()
