import json
import tempfile
import unittest
from pathlib import Path

from sanaebench.clients import BaseClient, ModelResponse
from sanaebench.judge import evaluate_run_with_judge
from sanaebench.reporting import build_leaderboard, render_leaderboard_markdown, render_markdown_report
from sanaebench.schema import default_tasks_path, load_benchmark


class FakeJudgeClient(BaseClient):
    provider = "fake"

    def __init__(self, model: str = "fake-judge") -> None:
        super().__init__("http://fake", model)

    def chat(self, messages, *, temperature=0.2, num_ctx=8192, max_tokens=None, json_mode=False):
        # Return an intentionally oversized score to verify clamping to criterion max_score
        payload = {
            "criteria": [
                {"id": "name", "score": 99.0, "reason": "准确"},
                {"id": "identity", "score": 0.5, "reason": "漏了现人神"},
            ],
            "summary": "整体表现不错",
        }
        return ModelResponse(content=f"```json\n{json.dumps(payload, ensure_ascii=False)}\n```", raw_content="")


class TestJudgeAndReport(unittest.TestCase):
    def test_judge_clamping_and_leaderboard(self) -> None:
        benchmark = load_benchmark(default_tasks_path())
        with tempfile.TemporaryDirectory() as tmp:
            res_dir = Path(tmp) / "results"
            run_dir = res_dir / "run_a"
            run_dir.mkdir(parents=True)
            result_data = {
                "schema_version": "1.0",
                "benchmark_id": benchmark["id"],
                "benchmark_name": benchmark["name"],
                "run_id": "run_a",
                "created_at": "2026-12-20T00:00:00+00:00",
                "model": {
                    "name": "test-model-a",
                    "quantization": "Q4_K_M",
                    "peak_vram_gb": 5.2,
                    "avg_tokens_per_s": 50.0,
                    "context_length": 8192,
                    "runs_per_task": 2,
                },
                "tasks": {
                    "01_world_knowledge": {
                        "id": "01_world_knowledge",
                        "code": "01",
                        "title_zh": "世界知识",
                        "modality": "text",
                        "status": "completed",
                        "runs": [
                            {"run_index": 1, "turns": [{"turn": 1, "prompt": "p", "content": "a"}], "final_content": "a", "checks": [], "error": None},
                            {"run_index": 2, "turns": [{"turn": 1, "prompt": "p", "content": "b"}], "final_content": "b", "checks": [], "error": None},
                        ],
                    },
                    "02_visual_understanding": {
                        "id": "02_visual_understanding",
                        "code": "02",
                        "title_zh": "视觉理解",
                        "modality": "vision",
                        "status": "skipped_text_only",
                        "skip_reason": "纯文本模式跳过",
                        "runs": [],
                    },
                },
                "scoring": {"scorer": None, "tasks": {}},
            }
            rp = run_dir / "result.json"
            rp.write_text(json.dumps(result_data, ensure_ascii=False), encoding="utf-8")

            updated = evaluate_run_with_judge(rp, FakeJudgeClient())
            t1_score = updated["scoring"]["tasks"]["01_world_knowledge"]
            # name clamped to 1.0 + identity 0.5 = 1.5
            self.assertEqual(t1_score["score"], 1.5)
            self.assertEqual(t1_score["criteria"]["name"], 1.0)
            self.assertEqual(updated["scoring"]["tasks"]["02_visual_understanding"]["status"], "skipped")

            md = render_markdown_report(updated, benchmark)
            self.assertIn("test-model-a", md)
            self.assertIn("1.5 / 10", md)

            board = build_leaderboard(res_dir, benchmark)
            self.assertEqual(board["count"], 1)
            lb_md = render_leaderboard_markdown(board)
            self.assertIn("test-model-a", lb_md)


if __name__ == "__main__":
    unittest.main()
