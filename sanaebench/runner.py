"""Core benchmark execution engine with isolated sessions and incremental saving."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from .checks import run_task_checks
from .clients import BaseClient
from .gpu import VramMonitor
from .reporting import render_markdown_report
from .schema import (
    SUPPORTED_IMAGE_EXTS,
    default_manifest_path,
    default_results_dir,
    default_tasks_path,
    inspect_image,
    load_benchmark,
    load_manifest,
)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip())
    slug = re.sub(r"-{2,}", "-", slug).strip(".-_")
    return slug or "model"


@dataclass
class RunConfig:
    model: str
    provider: str = "openai"
    base_url: str = "http://127.0.0.1:11434/v1"
    runs: int = 1
    context_length: int = 8192
    temp_override: Optional[float] = None
    max_tokens: Optional[int] = None
    task_codes: Optional[list[str]] = None
    text_only: bool = False
    quantization: str = ""
    thinking_mode: str = ""
    vision_encoder: str = ""
    notes: str = ""
    monitor_vram: bool = True
    tasks_path: Path = field(default_factory=default_tasks_path)
    manifest_path: Path = field(default_factory=default_manifest_path)
    results_dir: Path = field(default_factory=default_results_dir)
    run_id: Optional[str] = None


def resolve_asset_images(
    task: dict[str, Any],
    repo_root: Path,
    manifest: dict[str, Any],
) -> list[dict[str, Any]]:
    """Resolve image files for a vision task. For Task 03, checks multi_image_dir first."""
    assets_dir = repo_root / "assets"
    found_paths: list[Path] = []

    multi_dir_rel = task.get("multi_image_dir")
    if multi_dir_rel:
        multi_dir = repo_root / multi_dir_rel
        if multi_dir.is_dir():
            for child in sorted(multi_dir.iterdir()):
                if child.is_file() and child.suffix.lower() in SUPPORTED_IMAGE_EXTS:
                    found_paths.append(child)

    if not found_paths and task.get("asset_id"):
        asset_id = task["asset_id"]
        entry = (manifest.get("assets") or {}).get(asset_id) or {}
        preferred = entry.get("preferred_filenames") or [
            f"{asset_id}{ext}" for ext in sorted(SUPPORTED_IMAGE_EXTS)
        ]
        for fname in preferred:
            candidate = assets_dir / fname
            if candidate.is_file():
                found_paths.append(candidate)
                break

        if not found_paths and assets_dir.is_dir():
            for child in sorted(assets_dir.iterdir()):
                if (
                    child.is_file()
                    and child.stem == asset_id
                    and child.suffix.lower() in SUPPORTED_IMAGE_EXTS
                ):
                    found_paths.append(child)
                    break

    return [inspect_image(p) for p in found_paths]


def _select_tasks(
    benchmark: dict[str, Any],
    task_codes: Optional[list[str]],
) -> list[dict[str, Any]]:
    all_tasks = benchmark["tasks"]
    if not task_codes:
        return list(all_tasks)
    wanted = {code.strip().lower().zfill(2) if code.strip().isdigit() else code.strip().lower() for code in task_codes}
    selected = [
        t
        for t in all_tasks
        if t["code"].lower() in wanted or t["id"].lower() in wanted
    ]
    if not selected:
        raise ValueError(f"No matching tasks found for filter: {task_codes}")
    return selected


def _write_run_files(run_dir: Path, result: dict[str, Any], benchmark: dict[str, Any]) -> Path:
    run_dir.mkdir(parents=True, exist_ok=True)
    result_path = run_dir / "result.json"
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path = run_dir / "report.md"
    report_path.write_text(render_markdown_report(result, benchmark), encoding="utf-8")
    return result_path


class BenchmarkRunner:
    def __init__(
        self,
        client: BaseClient,
        config: RunConfig,
        progress_cb: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.client = client
        self.config = config
        self.progress_cb = progress_cb or (lambda msg: None)
        self.benchmark = load_benchmark(config.tasks_path)
        self.manifest = load_manifest(config.manifest_path)
        self.repo_root = config.manifest_path.resolve().parent.parent

    def _run_single_session(
        self,
        task: dict[str, Any],
        *,
        run_index: int,
        temperature: float,
        image_meta: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        # Always start from a fresh empty message list to prevent cross-task leakage.
        messages: list[dict[str, Any]] = []
        turn_records: list[dict[str, Any]] = []

        for turn_idx, prompt_text in enumerate(task["turns"], start=1):
            user_msg: dict[str, Any] = {"role": "user", "content": prompt_text}
            if turn_idx == 1 and image_meta is not None:
                user_msg["images"] = [image_meta["path"]]
            messages.append(user_msg)

            resp = self.client.chat(
                messages,
                temperature=temperature,
                num_ctx=self.config.context_length,
                max_tokens=self.config.max_tokens,
            )

            # Some servers spend their entire default allowance on reasoning.
            reason = resp.raw_metadata.get("finish_reason") or resp.raw_metadata.get("done_reason")
            retry_limit = None
            if not resp.content.strip() and reason == "length" and self.config.max_tokens is None:
                available = self.config.context_length - (resp.prompt_tokens or 0)
                used = resp.completion_tokens or 0
                budget = min(available, max(4096, used * 2))
                if budget > used:
                    retry_limit = budget
                    previous_elapsed = resp.elapsed_s
                    resp = self.client.chat(
                        messages, temperature=temperature, num_ctx=self.config.context_length,
                        max_tokens=budget,
                    )
                    resp.elapsed_s += previous_elapsed

            # Feed only cleaned content (no <think> blocks) into subsequent multi-turn history.
            messages.append({"role": "assistant", "content": resp.content})

            turn_records.append(
                {
                    "turn": turn_idx,
                    "retry_max_tokens": retry_limit,
                    "prompt": prompt_text,
                    "content": resp.content,
                    "raw_content": resp.raw_content,
                    "thinking": resp.thinking,
                    "prompt_tokens": resp.prompt_tokens,
                    "completion_tokens": resp.completion_tokens,
                    "elapsed_s": resp.elapsed_s,
                    "tokens_per_s": resp.tokens_per_s,
                }
            )

        final_content = turn_records[-1]["content"] if turn_records else ""
        checks = run_task_checks(task.get("checks") or [], final_content)
        tps_values = [t["tokens_per_s"] for t in turn_records if isinstance(t.get("tokens_per_s"), (int, float))]
        avg_tps = round(sum(tps_values) / len(tps_values), 2) if tps_values else None
        total_elapsed = round(sum(float(t.get("elapsed_s") or 0.0) for t in turn_records), 3)

        return {
            "run_index": run_index,
            "image": (
                {
                    "filename": image_meta["filename"],
                    "mime_type": image_meta["mime_type"],
                    "width": image_meta["width"],
                    "height": image_meta["height"],
                    "size_bytes": image_meta["size_bytes"],
                    "sha256": image_meta["sha256"],
                }
                if image_meta
                else None
            ),
            "turns": turn_records,
            "final_content": final_content,
            "elapsed_s": total_elapsed,
            "avg_tokens_per_s": avg_tps,
            "checks": checks,
            "error": None,
        }

    def run(self) -> tuple[Path, dict[str, Any]]:
        now = datetime.now(timezone.utc)
        stamp = now.strftime("%Y%m%dT%H%M%SZ")
        run_id = self.config.run_id or f"{stamp}_{_slugify(self.config.model)}"
        run_dir = self.config.results_dir / run_id

        tasks = _select_tasks(self.benchmark, self.config.task_codes)

        result: dict[str, Any] = {
            "schema_version": "1.0",
            "benchmark_id": self.benchmark["id"],
            "benchmark_name": self.benchmark["name"],
            "run_id": run_id,
            "created_at": now.isoformat(),
            "model": {
                "name": self.config.model,
                "provider": self.config.provider,
                "base_url": self.config.base_url,
                "quantization": self.config.quantization,
                "thinking_mode": self.config.thinking_mode,
                "vision_encoder": self.config.vision_encoder,
                "context_length": self.config.context_length,
                "temp_override": self.config.temp_override,
                "runs_per_task": self.config.runs,
                "text_only": self.config.text_only,
                "peak_vram_gb": None,
                "avg_tokens_per_s": None,
                "notes": self.config.notes,
            },
            "tasks": {},
            "scoring": {
                "scorer": None,
                "judge_model": None,
                "updated_at": None,
                "tasks": {},
            },
        }

        all_tps: list[float] = []

        with VramMonitor(enabled=self.config.monitor_vram) as vram:
            for task in tasks:
                task_id = task["id"]
                code = task["code"]
                title = f"{code} {task['title_zh']}"
                temperature = (
                    float(self.config.temp_override)
                    if self.config.temp_override is not None
                    else float(task.get("temperature", 0.2))
                )

                task_record: dict[str, Any] = {
                    "id": task_id,
                    "code": code,
                    "title_zh": task["title_zh"],
                    "modality": task["modality"],
                    "temperature": temperature,
                    "status": "pending",
                    "skip_reason": None,
                    "runs": [],
                    "avg_tokens_per_s": None,
                }

                if task["modality"] == "vision" and self.config.text_only:
                    task_record["status"] = "skipped_text_only"
                    task_record["skip_reason"] = "纯文本模式跳过视觉任务"
                    result["tasks"][task_id] = task_record
                    self.progress_cb(f"[{title}] 已跳过（纯文本模式）")
                    _write_run_files(run_dir, result, self.benchmark)
                    continue

                images: list[Optional[dict[str, Any]]] = [None]
                if task["modality"] == "vision":
                    resolved = resolve_asset_images(task, self.repo_root, self.manifest)
                    if not resolved:
                        task_record["status"] = "skipped_missing_asset"
                        task_record["skip_reason"] = (
                            f"未找到视觉素材（请放置 assets/{task.get('asset_id', 'sanae_mof')}.png）"
                        )
                        result["tasks"][task_id] = task_record
                        self.progress_cb(f"[{title}] 已跳过（缺少视觉素材）")
                        _write_run_files(run_dir, result, self.benchmark)
                        continue
                    images = resolved

                had_error = False
                task_tps: list[float] = []
                for run_idx in range(1, max(1, self.config.runs) + 1):
                    for img_meta in images:
                        img_label = f" / {img_meta['filename']}" if img_meta else ""
                        self.progress_cb(
                            f"[{title}] 运行 {run_idx}/{self.config.runs}{img_label} (T={temperature})..."
                        )
                        try:
                            session_rec = self._run_single_session(
                                task,
                                run_index=run_idx,
                                temperature=temperature,
                                image_meta=img_meta,
                            )
                            task_record["runs"].append(session_rec)
                            if isinstance(session_rec.get("avg_tokens_per_s"), (int, float)):
                                task_tps.append(float(session_rec["avg_tokens_per_s"]))
                                all_tps.append(float(session_rec["avg_tokens_per_s"]))
                        except Exception as exc:
                            had_error = True
                            task_record["runs"].append(
                                {
                                    "run_index": run_idx,
                                    "image": (
                                        {"filename": img_meta["filename"]} if img_meta else None
                                    ),
                                    "turns": [],
                                    "final_content": "",
                                    "elapsed_s": 0.0,
                                    "avg_tokens_per_s": None,
                                    "checks": [],
                                    "error": str(exc),
                                }
                            )
                            self.progress_cb(f"[{title}] 错误: {exc}")

                if task_tps:
                    task_record["avg_tokens_per_s"] = round(sum(task_tps) / len(task_tps), 2)
                successful_runs = [r for r in task_record["runs"] if not r.get("error")]
                if successful_runs:
                    task_record["status"] = "completed_with_errors" if had_error else "completed"
                else:
                    task_record["status"] = "error"

                result["tasks"][task_id] = task_record
                result["model"]["peak_vram_gb"] = vram.peak_gb
                result["model"]["avg_tokens_per_s"] = (
                    round(sum(all_tps) / len(all_tps), 2) if all_tps else None
                )
                _write_run_files(run_dir, result, self.benchmark)

        result["model"]["peak_vram_gb"] = vram.peak_gb
        result["model"]["avg_tokens_per_s"] = (
            round(sum(all_tps) / len(all_tps), 2) if all_tps else None
        )
        result_path = _write_run_files(run_dir, result, self.benchmark)
        return result_path, result
