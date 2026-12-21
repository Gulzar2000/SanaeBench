import json
import struct
import tempfile
import threading
import unittest
from unittest.mock import Mock
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from sanaebench.clients import ModelResponse, OllamaClient, OpenAICompatibleClient, extract_thinking
from sanaebench.runner import BenchmarkRunner, RunConfig


def _make_png(width: int = 4, height: int = 4) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x10\x80\x40" * width for _ in range(height))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def _start_mock_server():
    recorded = []

    class MockHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):  # noqa: A002
            return

        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            recorded.append({"path": self.path, "payload": payload})

            if self.path == "/v1/chat/completions":
                n_msgs = len(payload["messages"])
                resp = {
                    "model": payload["model"],
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": f"<think>internal note {n_msgs}</think>OpenAI reply #{n_msgs}",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 20},
                    "timings": {"predicted_per_second": 42.5},
                }
            elif self.path == "/api/chat":
                n_msgs = len(payload["messages"])
                resp = {
                    "model": payload["model"],
                    "message": {
                        "role": "assistant",
                        "content": f"Ollama reply #{n_msgs}",
                        "thinking": f"ollama thought {n_msgs}",
                    },
                    "prompt_eval_count": 12,
                    "eval_count": 30,
                    "eval_duration": 500_000_000,  # 0.5s => 60 tok/s
                    "done_reason": "stop",
                }
            else:
                self.send_response(404)
                self.end_headers()
                return

            body = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), MockHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, recorded


class TestRunner(unittest.TestCase):
    def setUp(self) -> None:
        self.server, self.thread, self.recorded = _start_mock_server()
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_empty_truncated_response(self):
        for key, limit in [("finish_reason", None), ("done_reason", None), ("finish_reason", 128)]:
            with self.subTest(key=key, limit=limit):
                client = Mock()
                client.chat.side_effect = [
                    ModelResponse("", "", completion_tokens=128, prompt_tokens=5000,
                                  raw_metadata={key: "length"}),
                    ModelResponse("answer", "answer"),
                ]
                runner = BenchmarkRunner(client, RunConfig(model="test", max_tokens=limit))
                result = runner._run_single_session(
                    {"turns": ["prompt"]}, run_index=1, temperature=0.2
                )
                self.assertEqual(client.chat.call_count, 1 if limit else 2)
                self.assertEqual(client.chat.call_args.kwargs["max_tokens"], limit or 3192)
                self.assertEqual(result["final_content"], "" if limit else "answer")

    def test_extract_thinking(self) -> None:
        cleaned, think = extract_thinking("<think>step 1</think>\nFinal answer", "explicit")
        self.assertEqual(cleaned, "Final answer")
        self.assertIn("explicit", think)
        self.assertIn("step 1", think)

    def test_openai_full_run_with_multi_image_and_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            assets = root / "assets"
            rec_dir = assets / "recognition"
            rec_dir.mkdir(parents=True)
            (assets / "sanae_mof.png").write_bytes(_make_png(10, 8))
            (rec_dir / "01_official.png").write_bytes(_make_png(10, 8))
            (rec_dir / "02_chibi.png").write_bytes(_make_png(6, 6))
            manifest = assets / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "schema_version": "1.0",
                        "assets": {
                            "sanae_mof": {
                                "preferred_filenames": ["sanae_mof.png"],
                            }
                        },
                        "recognition_dir": "assets/recognition",
                    }
                ),
                encoding="utf-8",
            )
            results_dir = root / "results"
            client = OpenAICompatibleClient(f"{self.base_url}/v1", "mock-vlm")
            cfg = RunConfig(
                model="mock-vlm",
                provider="openai",
                base_url=f"{self.base_url}/v1",
                runs=1,
                monitor_vram=False,
                manifest_path=manifest,
                results_dir=results_dir,
            )
            result_path, result = BenchmarkRunner(client, cfg).run()
            self.assertTrue(result_path.exists())
            self.assertTrue((result_path.parent / "report.md").exists())
            self.assertEqual(result["model"]["avg_tokens_per_s"], 42.5)

            # Task 03 should have 2 runs (2 images in assets/recognition/)
            self.assertEqual(len(result["tasks"]["03_character_recognition"]["runs"]), 2)
            # Task 10 should have 4 turns in a single session
            t10 = result["tasks"]["10_context_understanding"]["runs"][0]
            self.assertEqual(len(t10["turns"]), 4)

            # Verify <think> blocks were stripped from assistant messages sent back in Task 10
            t10_turn2_req = [r for r in self.recorded if len(r["payload"]["messages"]) == 3][0]
            assistant_hist = t10_turn2_req["payload"]["messages"][1]["content"]
            self.assertNotIn("<think>", assistant_hist)
            self.assertEqual(assistant_hist, "OpenAI reply #1")

            # Verify total requests: 9 single-turn tasks (with Task 03 x2) = 10 + 4 turns for Task 10 = 14
            self.assertEqual(len(self.recorded), 14)

            # Vision request must include image_url content part
            vision_reqs = [
                r
                for r in self.recorded
                if isinstance(r["payload"]["messages"][0]["content"], list)
            ]
            self.assertEqual(len(vision_reqs), 4)  # 02 + 03(x2) + 08

    def test_ollama_text_only_and_multi_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "assets" / "manifest.json"
            manifest.parent.mkdir(parents=True)
            manifest.write_text('{"schema_version":"1.0","assets":{}}', encoding="utf-8")
            client = OllamaClient(self.base_url, "mock-ollama")
            cfg = RunConfig(
                model="mock-ollama",
                provider="ollama",
                base_url=self.base_url,
                runs=2,
                text_only=True,
                task_codes=["01", "02"],
                monitor_vram=False,
                manifest_path=manifest,
                results_dir=root / "results",
            )
            _, result = BenchmarkRunner(client, cfg).run()
            self.assertEqual(result["tasks"]["01_world_knowledge"]["status"], "completed")
            self.assertEqual(len(result["tasks"]["01_world_knowledge"]["runs"]), 2)
            self.assertEqual(result["tasks"]["02_visual_understanding"]["status"], "skipped_text_only")
            self.assertEqual(result["model"]["avg_tokens_per_s"], 60.0)
            self.assertEqual(self.recorded[0]["payload"]["options"]["num_ctx"], 8192)


if __name__ == "__main__":
    unittest.main()
