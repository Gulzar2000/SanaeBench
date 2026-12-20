import unittest

from sanaebench.schema import (
    compute_grade,
    default_tasks_path,
    default_web_dir,
    inspect_image,
    load_benchmark,
    render_web_data_js,
    validate_benchmark,
)
import struct
import tempfile
import zlib
from pathlib import Path


def _make_png(width: int = 8, height: int = 6) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x00\xff\x00" * width for _ in range(height))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


class TestDataset(unittest.TestCase):
    def setUp(self) -> None:
        self.data = load_benchmark(default_tasks_path())

    def test_validate_passes(self) -> None:
        self.assertEqual(validate_benchmark(self.data), [])

    def test_task_modalities_and_temperatures(self) -> None:
        tasks = {t["code"]: t for t in self.data["tasks"]}
        self.assertEqual(len(tasks), 10)
        vision_codes = {c for c, t in tasks.items() if t["modality"] == "vision"}
        self.assertEqual(vision_codes, {"02", "03", "08"})
        for code, task in tasks.items():
            expected_t = 0.7 if code in {"06", "09"} else 0.2
            self.assertAlmostEqual(task["temperature"], expected_t)
            rubric_sum = sum(c["max_score"] for c in task["rubric"])
            self.assertAlmostEqual(rubric_sum, 10.0)
        self.assertTrue(tasks["10"]["multi_turn"])
        self.assertEqual(len(tasks["10"]["turns"]), 4)
        self.assertEqual(len(tasks["04"]["answer_key"]), 10)

    def test_web_benchmark_data_in_sync(self) -> None:
        web_js = default_web_dir() / "benchmark-data.js"
        self.assertTrue(web_js.exists())
        self.assertEqual(web_js.read_text(encoding="utf-8"), render_web_data_js(self.data))

    def test_grade_boundaries(self) -> None:
        grades = self.data["grades"]
        self.assertEqual(compute_grade(50, 100, grades, complete=False)["label"], "测试尚未完成")
        self.assertEqual(compute_grade(95, 100, grades, complete=True)["code"], "S")
        self.assertEqual(compute_grade(80, 100, grades, complete=True)["code"], "A")
        self.assertEqual(compute_grade(70, 100, grades, complete=True)["code"], "B")
        self.assertEqual(compute_grade(60, 100, grades, complete=True)["code"], "C")
        self.assertEqual(compute_grade(59.5, 100, grades, complete=True)["code"], "D")

    def test_inspect_png(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test.png"
            p.write_bytes(_make_png(12, 9))
            meta = inspect_image(p)
            self.assertEqual(meta["width"], 12)
            self.assertEqual(meta["height"], 9)
            self.assertEqual(meta["mime_type"], "image/png")
            self.assertEqual(len(meta["sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
