"""Scoring summary calculation, Markdown report rendering, and leaderboard builder."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .schema import compute_grade


def calculate_summary(result: dict[str, Any], benchmark: dict[str, Any]) -> dict[str, Any]:
    scoring_tasks = ((result.get("scoring") or {}).get("tasks")) or {}
    raw_tasks = result.get("tasks") or {}

    total_score = 0.0
    total_max = 0.0
    completed_count = 0
    skipped_count = 0

    text_score = 0.0
    text_max = 0.0
    text_completed = 0
    text_total = 0

    vision_score = 0.0
    vision_max = 0.0
    vision_completed = 0
    vision_total = 0

    rows: list[dict[str, Any]] = []

    for task in benchmark["tasks"]:
        tid = task["id"]
        max_s = float(task["max_score"])
        modality = task["modality"]
        total_max += max_s
        if modality == "text":
            text_max += max_s
            text_total += 1
        else:
            vision_max += max_s
            vision_total += 1

        s_entry = scoring_tasks.get(tid) or {}
        r_entry = raw_tasks.get(tid) or {}

        status = s_entry.get("status")
        score_val = s_entry.get("score")
        if status is None and r_entry.get("status") in ("skipped_text_only", "skipped_missing_asset"):
            status = "skipped"

        row_score: float | None = None
        if status == "scored" and isinstance(score_val, (int, float)):
            row_score = round(max(0.0, min(max_s, float(score_val))), 2)
            total_score += row_score
            completed_count += 1
            if modality == "text":
                text_score += row_score
                text_completed += 1
            else:
                vision_score += row_score
                vision_completed += 1
        elif status == "skipped":
            skipped_count += 1
        else:
            status = "untested"

        rows.append(
            {
                "id": tid,
                "code": task["code"],
                "title_zh": task["title_zh"],
                "title_en": task["title_en"],
                "modality": modality,
                "max_score": max_s,
                "score": row_score,
                "status": status,
                "note": s_entry.get("note") or r_entry.get("skip_reason") or "",
                "avg_tokens_per_s": r_entry.get("avg_tokens_per_s"),
            }
        )

    total_score = round(total_score, 2)
    text_score = round(text_score, 2)
    vision_score = round(vision_score, 2)

    all_complete = completed_count == len(benchmark["tasks"])
    text_complete = text_completed == text_total

    full_grade = compute_grade(total_score, total_max, benchmark["grades"], complete=all_complete)
    text_grade = compute_grade(text_score, text_max, benchmark["grades"], complete=text_complete)

    return {
        "total_score": total_score,
        "total_max": round(total_max, 2),
        "completed_count": completed_count,
        "total_tasks": len(benchmark["tasks"]),
        "skipped_count": skipped_count,
        "text_score": text_score,
        "text_max": round(text_max, 2),
        "text_completed_count": text_completed,
        "text_total_tasks": text_total,
        "vision_score": vision_score,
        "vision_max": round(vision_max, 2),
        "vision_completed_count": vision_completed,
        "vision_total_tasks": vision_total,
        "grade": full_grade,
        "text_grade": text_grade,
        "rows": rows,
    }


def _fmt_num(val: Any, suffix: str = "") -> str:
    if val is None or val == "":
        return "—"
    return f"{val}{suffix}"


def _fmt_score(val: float | None, max_s: float) -> str:
    if val is None:
        return "未测试"
    return f"{val:g} / {max_s:g}"


def render_markdown_report(result: dict[str, Any], benchmark: dict[str, Any]) -> str:
    model = result.get("model") or {}
    scoring = result.get("scoring") or {}
    summary = calculate_summary(result, benchmark)

    lines = [
        f"# {benchmark.get('name', 'SanaeBench v1.0')} 测试报告",
        "",
        f"> {benchmark.get('subtitle', 'An Evaluation Benchmark for Sanae-Oriented Intelligence')}",
        "",
        "## 模型与环境信息",
        "",
        "| 项目 | 数值 |",
        "| --- | --- |",
        f"| 模型名称 | {model.get('name') or '—'} |",
        f"| 量化精度 | {_fmt_num(model.get('quantization'))} |",
        f"| 峰值显存 | {_fmt_num(model.get('peak_vram_gb'), ' GB')} |",
        f"| 生成速度 | {_fmt_num(model.get('avg_tokens_per_s'), ' tokens/s')} |",
        f"| 上下文长度 | {_fmt_num(model.get('context_length'))} |",
        f"| 思考模式 | {_fmt_num(model.get('thinking_mode'))} |",
        f"| 视觉编码器 | {_fmt_num(model.get('vision_encoder'))} |",
        f"| 每题运行次数 | {_fmt_num(model.get('runs_per_task'))} |",
        f"| 评分方式 | {_fmt_num(scoring.get('scorer'))}"
        + (f" ({scoring['judge_model']})" if scoring.get("judge_model") else "")
        + " |",
        "",
        "## 评分总览",
        "",
        f"- **累计得分**：{summary['total_score']:g} / {summary['total_max']:g}",
        f"- **纯文本得分**：{summary['text_score']:g} / {summary['text_max']:g}（{summary['text_completed_count']}/{summary['text_total_tasks']}）",
        f"- **已完成**：{summary['completed_count']}/{summary['total_tasks']} 项"
        + (f"（已跳过 {summary['skipped_count']} 项）" if summary["skipped_count"] else ""),
        f"- **最终评级**：{summary['grade']['code']} · {summary['grade']['label']}"
        if summary["grade"]["code"] != "—"
        else f"- **最终评级**：{summary['grade']['label']}",
        "",
        "| 编号 | 测试模块 | 类型 | 得分 | 状态 | 速度 | 备注 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]

    for row in summary["rows"]:
        mod_label = "视觉" if row["modality"] == "vision" else "文本"
        if row["status"] == "scored":
            status_label = "已评分"
            score_label = f"{row['score']:g} / {row['max_score']:g}"
        elif row["status"] == "skipped":
            status_label = "已跳过"
            score_label = "—"
        else:
            status_label = "未测试"
            score_label = "未测试"
        speed_label = f"{row['avg_tokens_per_s']} tok/s" if row.get("avg_tokens_per_s") is not None else "—"
        note = str(row.get("note") or "").replace("\n", " ").replace("|", "\\|")
        lines.append(
            f"| {row['code']} | {row['title_zh']}（{row['title_en']}） | {mod_label} | {score_label} | {status_label} | {speed_label} | {note or '—'} |"
        )

    lines.extend(
        [
            "",
            "## 测试规范说明",
            "",
            "- 固定图片原始分辨率、8192 上下文长度、temperature 0.2（创意写作与角色扮演 0.7）。",
            "- 每道题使用独立新会话，关闭联网与外部知识库；任务 10 为 4 轮同会话连续测试。",
            "- 本报告由 SanaeBench v1.0 自动生成。",
            "",
        ]
    )
    return "\n".join(lines)


def build_leaderboard(results_dir: Path | str, benchmark: dict[str, Any]) -> dict[str, Any]:
    root = Path(results_dir)
    entries: list[dict[str, Any]] = []

    if root.is_dir():
        for result_file in sorted(root.glob("*/result.json")):
            try:
                data = json.loads(result_file.read_text(encoding="utf-8"))
            except Exception:
                continue
            summary = calculate_summary(data, benchmark)
            model = data.get("model") or {}
            scoring = data.get("scoring") or {}
            entries.append(
                {
                    "run_id": data.get("run_id") or result_file.parent.name,
                    "created_at": data.get("created_at"),
                    "model_name": model.get("name") or result_file.parent.name,
                    "quantization": model.get("quantization") or "",
                    "peak_vram_gb": model.get("peak_vram_gb"),
                    "avg_tokens_per_s": model.get("avg_tokens_per_s"),
                    "thinking_mode": model.get("thinking_mode") or "",
                    "vision_encoder": model.get("vision_encoder") or "",
                    "scorer": scoring.get("scorer") or "",
                    "total_score": summary["total_score"],
                    "text_score": summary["text_score"],
                    "vision_score": summary["vision_score"],
                    "completed_count": summary["completed_count"],
                    "total_tasks": summary["total_tasks"],
                    "grade": summary["grade"],
                    "text_grade": summary["text_grade"],
                    "task_scores": {r["code"]: r["score"] for r in summary["rows"]},
                }
            )

    entries.sort(
        key=lambda e: (e["completed_count"] == e["total_tasks"], e["total_score"], e["text_score"]),
        reverse=True,
    )
    return {
        "benchmark_id": benchmark["id"],
        "benchmark_name": benchmark["name"],
        "count": len(entries),
        "entries": entries,
    }


def render_leaderboard_markdown(leaderboard: dict[str, Any]) -> str:
    lines = [
        f"# {leaderboard.get('benchmark_name', 'SanaeBench v1.0')} 本地模型榜单",
        "",
    ]
    entries = leaderboard.get("entries") or []
    if not entries:
        lines.append("暂无已记录的测试结果。")
        lines.append("")
        return "\n".join(lines)

    lines.extend(
        [
            "| 排名 | 模型 | 量化 | 峰值显存 | 速度 | 总分 (/100) | 纯文本 (/70) | 视觉 (/30) | 完成度 | 评级 |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for rank, e in enumerate(entries, start=1):
        grade = e["grade"]["code"] if e["grade"]["code"] != "—" else "未完成"
        lines.append(
            f"| {rank} | {e['model_name']} | {e['quantization'] or '—'} | "
            f"{_fmt_num(e['peak_vram_gb'], ' GB')} | {_fmt_num(e['avg_tokens_per_s'], ' tok/s')} | "
            f"**{e['total_score']:g}** | {e['text_score']:g} | {e['vision_score']:g} | "
            f"{e['completed_count']}/{e['total_tasks']} | {grade} |"
        )
    lines.append("")
    return "\n".join(lines)
