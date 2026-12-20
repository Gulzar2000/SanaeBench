"""Benchmark schema loading, validation, grading helpers, and image inspection."""

from __future__ import annotations

import hashlib
import json
import mimetypes
import struct
from pathlib import Path
from typing import Any

VALID_MODALITIES = {"text", "vision"}
SUPPORTED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def get_repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def default_tasks_path() -> Path:
    return get_repo_root() / "benchmarks" / "v1.0" / "tasks.json"


def default_manifest_path() -> Path:
    return get_repo_root() / "assets" / "manifest.json"


def default_results_dir() -> Path:
    return get_repo_root() / "results"


def default_web_dir() -> Path:
    return get_repo_root() / "web"


def load_benchmark(path: Path | str | None = None) -> dict[str, Any]:
    target = Path(path) if path else default_tasks_path()
    with target.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data


def load_manifest(path: Path | str | None = None) -> dict[str, Any]:
    target = Path(path) if path else default_manifest_path()
    if not target.exists():
        return {"schema_version": "1.0", "assets": {}, "recognition_dir": "assets/recognition"}
    with target.open("r", encoding="utf-8") as f:
        return json.load(f)


def validate_benchmark(data: dict[str, Any]) -> list[str]:
    """Validate benchmark JSON structure and rubric weight sums. Returns list of errors."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["Benchmark root must be a JSON object."]

    for key in ("id", "name", "tasks", "grades", "default_config"):
        if key not in data:
            errors.append(f"Missing top-level field: {key}")

    tasks = data.get("tasks")
    if not isinstance(tasks, list) or len(tasks) != 10:
        errors.append(f"Expected exactly 10 tasks, found {len(tasks) if isinstance(tasks, list) else type(tasks).__name__}.")
        return errors

    total_max = 0.0
    text_max = 0.0
    vision_max = 0.0
    seen_ids: set[str] = set()

    for expected_idx, task in enumerate(tasks, start=1):
        prefix = f"Task #{expected_idx}"
        if task.get("index") != expected_idx:
            errors.append(f"{prefix}: expected index={expected_idx}, got {task.get('index')}")
        expected_code = f"{expected_idx:02d}"
        if task.get("code") != expected_code:
            errors.append(f"{prefix}: expected code='{expected_code}', got {task.get('code')!r}")

        task_id = task.get("id")
        if not task_id or not isinstance(task_id, str):
            errors.append(f"{prefix}: invalid id")
        elif task_id in seen_ids:
            errors.append(f"{prefix}: duplicate id {task_id!r}")
        else:
            seen_ids.add(task_id)

        modality = task.get("modality")
        if modality not in VALID_MODALITIES:
            errors.append(f"{prefix}: invalid modality {modality!r}")

        turns = task.get("turns")
        if not isinstance(turns, list) or not turns or not all(isinstance(t, str) and t.strip() for t in turns):
            errors.append(f"{prefix}: turns must be a non-empty list of non-empty strings")
        if task.get("multi_turn") and (not isinstance(turns, list) or len(turns) < 2):
            errors.append(f"{prefix}: multi_turn task must define >= 2 turns")
        if not task.get("multi_turn") and isinstance(turns, list) and len(turns) != 1:
            errors.append(f"{prefix}: single-turn task must define exactly 1 turn")

        ref = task.get("reference_answer")
        if not isinstance(ref, str) or not ref.strip():
            errors.append(f"{prefix}: reference_answer must be a non-empty string")

        rubric = task.get("rubric")
        if not isinstance(rubric, list) or not rubric:
            errors.append(f"{prefix}: rubric must be a non-empty list")
            continue

        crit_ids: set[str] = set()
        rubric_sum = 0.0
        for item in rubric:
            cid = item.get("id")
            if not cid or cid in crit_ids:
                errors.append(f"{prefix}: missing or duplicate rubric id {cid!r}")
            crit_ids.add(str(cid))
            weight = item.get("max_score")
            if not isinstance(weight, (int, float)) or weight <= 0:
                errors.append(f"{prefix} ({cid}): max_score must be > 0")
            else:
                rubric_sum += float(weight)

        expected_task_max = float(task.get("max_score", 10))
        if abs(rubric_sum - expected_task_max) > 1e-6:
            errors.append(
                f"{prefix} ({task_id}): rubric sum {rubric_sum:.4f} != max_score {expected_task_max:.4f}"
            )
        total_max += rubric_sum
        if modality == "text":
            text_max += rubric_sum
        elif modality == "vision":
            vision_max += rubric_sum

    if abs(total_max - float(data.get("total_score", 100))) > 1e-6:
        errors.append(f"Total rubric sum {total_max:.4f} != total_score {data.get('total_score')}")
    if "text_only_score" in data and abs(text_max - float(data["text_only_score"])) > 1e-6:
        errors.append(f"Text rubric sum {text_max:.4f} != text_only_score {data['text_only_score']}")
    if "vision_score" in data and abs(vision_max - float(data["vision_score"])) > 1e-6:
        errors.append(f"Vision rubric sum {vision_max:.4f} != vision_score {data['vision_score']}")

    return errors


def compute_grade(
    score: float,
    max_possible: float,
    grades: list[dict[str, Any]],
    complete: bool = True,
) -> dict[str, Any]:
    """Compute S/A/B/C/D rating normalized to 0..100 scale."""
    if not complete or max_possible <= 0:
        return {"code": "—", "label": "测试尚未完成", "description": "完成全部题目评分后显示最终评级"}

    normalized = (score / max_possible) * 100.0
    sorted_grades = sorted(grades, key=lambda g: float(g["min_score"]), reverse=True)
    for g in sorted_grades:
        if normalized >= float(g["min_score"]) - 1e-9:
            return {
                "code": g["code"],
                "label": g["label"],
                "description": g.get("description", ""),
            }
    last = sorted_grades[-1]
    return {"code": last["code"], "label": last["label"], "description": last.get("description", "")}


def _parse_png_size(data: bytes) -> tuple[int | None, int | None]:
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        w, h = struct.unpack(">II", data[16:24])
        return int(w), int(h)
    return None, None


def _parse_gif_size(data: bytes) -> tuple[int | None, int | None]:
    if len(data) >= 10 and data[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack("<HH", data[6:10])
        return int(w), int(h)
    return None, None


def _parse_jpeg_size(data: bytes) -> tuple[int | None, int | None]:
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None, None
    i = 2
    length = len(data)
    while i < length:
        if data[i] != 0xFF:
            i += 1
            continue
        while i < length and data[i] == 0xFF:
            i += 1
        if i >= length:
            break
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9) or (0xD0 <= marker <= 0xD7) or marker == 0x01:
            continue
        if i + 2 > length:
            break
        seg_len = struct.unpack(">H", data[i : i + 2])[0]
        if seg_len < 2:
            break
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if i + 7 <= length:
                h, w = struct.unpack(">HH", data[i + 3 : i + 7])
                return int(w), int(h)
            break
        i += seg_len
    return None, None


def _parse_webp_size(data: bytes) -> tuple[int | None, int | None]:
    if len(data) < 30 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return None, None
    chunk = data[12:16]
    if chunk == b"VP8X" and len(data) >= 30:
        w = int.from_bytes(data[24:27], "little") + 1
        h = int.from_bytes(data[27:30], "little") + 1
        return w, h
    if chunk == b"VP8 " and len(data) >= 30:
        w, h = struct.unpack("<HH", data[26:30])
        return int(w & 0x3FFF), int(h & 0x3FFF)
    if chunk == b"VP8L" and len(data) >= 25:
        bits = struct.unpack("<I", data[21:25])[0]
        w = (bits & 0x3FFF) + 1
        h = ((bits >> 14) & 0x3FFF) + 1
        return int(w), int(h)
    return None, None


def inspect_image(path: Path | str) -> dict[str, Any]:
    """Read basic image dimensions, MIME type, size, and SHA-256 without external dependencies."""
    p = Path(path)
    raw = p.read_bytes()
    sha256 = hashlib.sha256(raw).hexdigest()
    ext = p.suffix.lower()
    mime, _ = mimetypes.guess_type(p.name)
    if ext == ".webp":
        mime = "image/webp"
    elif not mime:
        mime = "application/octet-stream"

    width: int | None = None
    height: int | None = None
    if ext == ".png" or raw[:8] == b"\x89PNG\r\n\x1a\n":
        width, height = _parse_png_size(raw)
    elif ext in (".jpg", ".jpeg") or raw[:2] == b"\xff\xd8":
        width, height = _parse_jpeg_size(raw)
    elif ext == ".webp" or (raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"):
        width, height = _parse_webp_size(raw)
    elif ext == ".gif" or raw[:6] in (b"GIF87a", b"GIF89a"):
        width, height = _parse_gif_size(raw)

    return {
        "path": str(p),
        "filename": p.name,
        "mime_type": mime,
        "width": width,
        "height": height,
        "size_bytes": len(raw),
        "sha256": sha256,
    }


def render_web_data_js(data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    return f"window.SANAEBENCH_DATA = {payload};\n"


def sync_web_data(
    tasks_path: Path | str | None = None,
    out_js_path: Path | str | None = None,
) -> Path:
    data = load_benchmark(tasks_path)
    target = Path(out_js_path) if out_js_path else default_web_dir() / "benchmark-data.js"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_web_data_js(data), encoding="utf-8")
    return target
