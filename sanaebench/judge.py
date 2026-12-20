"""Optional LLM-as-a-Judge rubric scoring for saved SanaeBench runs."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from .clients import BaseClient
from .reporting import render_markdown_report
from .schema import default_tasks_path, load_benchmark

JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL | re.IGNORECASE)


def _extract_json_object(text: str) -> dict[str, Any]:
    raw = text.strip()
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass

    match = JSON_BLOCK_RE.search(raw)
    if match:
        return json.loads(match.group(1))

    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end > start:
        return json.loads(raw[start : end + 1])

    raise ValueError(f"Judge output did not contain a valid JSON object: {raw[:240]}")


def build_judge_messages(task: dict[str, Any], run_record: dict[str, Any]) -> list[dict[str, Any]]:
    rubric_lines = [
        f"- id={c['id']} | {c['label']}（满分 {c['max_score']}）: {c['description']}"
        for c in task["rubric"]
    ]
    notes_lines = [f"- {n}" for n in task.get("notes") or []]
    checks = run_record.get("checks") or []
    check_lines = [f"- [{c['status'].upper()}] {c['message']}" for c in checks]

    if task.get("multi_turn"):
        conversation = "\n\n".join(
            f"[第 {t['turn']} 轮 用户]\n{t['prompt']}\n\n[第 {t['turn']} 轮 模型]\n{t['content']}"
            for t in run_record.get("turns") or []
        )
        response_section = f"完整多轮对话：\n{conversation}"
    else:
        response_section = (
            f"测试提示词：\n{task['turns'][0]}\n\n"
            f"模型回答：\n{run_record.get('final_content', '')}"
        )

    image_info = ""
    if run_record.get("image"):
        image_info = f"\n输入图片：{run_record['image'].get('filename', '')}\n"

    system_prompt = (
        "你是 SanaeBench v1.0 的严格、公正的评分裁判。"
        "请逐项依据评分细则（Rubric）和参考回答进行打分，不要虚高给分。"
        "对于事实/幻觉题，错误陈述必须正确修正才能拿满分；"
        "对于创意/角色扮演题，参考回答仅作为质量基线。"
        "必须只输出合法 JSON，不要输出任何额外解释。"
    )

    user_prompt = (
        f"任务：{task['code']} {task['title_zh']}（{task['title_en']}）\n"
        f"{image_info}\n"
        f"{response_section}\n\n"
        f"参考回答：\n{task['reference_answer']}\n\n"
        f"评分细则：\n" + "\n".join(rubric_lines) + "\n"
    )
    if notes_lines:
        user_prompt += "\n补充评分规则：\n" + "\n".join(notes_lines) + "\n"
    if check_lines:
        user_prompt += "\n自动辅助检查提醒（仅供参考）：\n" + "\n".join(check_lines) + "\n"

    user_prompt += (
        "\n请严格按如下 JSON 格式输出（score 允许小数如 0.5，且不得超过对应满分）：\n"
        '{"criteria": [{"id": "criterion_id", "score": 0.0, "reason": "简短中文理由"}], '
        '"summary": "一句话总评"}'
    )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def _clamp_criteria(
    task: dict[str, Any],
    parsed: dict[str, Any],
) -> tuple[dict[str, float], dict[str, str], str]:
    by_id: dict[str, dict[str, Any]] = {}
    for item in parsed.get("criteria") or []:
        if isinstance(item, dict) and "id" in item:
            by_id[str(item["id"])] = item

    scores: dict[str, float] = {}
    reasons: dict[str, str] = {}
    for crit in task["rubric"]:
        cid = crit["id"]
        max_s = float(crit["max_score"])
        raw_item = by_id.get(cid) or {}
        try:
            val = float(raw_item.get("score", 0.0))
        except (TypeError, ValueError):
            val = 0.0
        val = max(0.0, min(max_s, round(val, 2)))
        scores[cid] = val
        reasons[cid] = str(raw_item.get("reason") or "")

    summary = str(parsed.get("summary") or "")
    return scores, reasons, summary


def evaluate_run_with_judge(
    result_path: Path | str,
    judge_client: BaseClient,
    *,
    tasks_path: Path | str | None = None,
    overwrite: bool = False,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> dict[str, Any]:
    cb = progress_cb or (lambda msg: None)
    p = Path(result_path)
    benchmark = load_benchmark(tasks_path or default_tasks_path())
    result = json.loads(p.read_text(encoding="utf-8"))

    scoring = result.setdefault("scoring", {})
    task_scores = scoring.setdefault("tasks", {})

    for task in benchmark["tasks"]:
        task_id = task["id"]
        task_rec = (result.get("tasks") or {}).get(task_id)
        if not task_rec:
            continue
        if task_rec.get("status") in ("skipped_text_only", "skipped_missing_asset"):
            task_scores[task_id] = {
                "status": "skipped",
                "score": None,
                "criteria": {},
                "note": task_rec.get("skip_reason") or "已跳过",
            }
            continue

        if not overwrite and task_id in task_scores and task_scores[task_id].get("status") == "scored":
            cb(f"[{task['code']} {task['title_zh']}] 已有评分，跳过（可使用 --overwrite 重新评分）")
            continue

        valid_runs = [r for r in task_rec.get("runs") or [] if not r.get("error")]
        if not valid_runs:
            continue

        cb(f"[{task['code']} {task['title_zh']}] 正在调用裁判模型评分 ({len(valid_runs)} 次运行)...")
        run_criteria_scores: list[dict[str, float]] = []
        run_summaries: list[str] = []
        run_reasons: dict[str, list[str]] = {c["id"]: [] for c in task["rubric"]}

        for idx, run_rec in enumerate(valid_runs, start=1):
            messages = build_judge_messages(task, run_rec)
            resp = judge_client.chat(messages, temperature=0.0, num_ctx=8192, json_mode=True)
            parsed = _extract_json_object(resp.content)
            c_scores, c_reasons, summary = _clamp_criteria(task, parsed)
            run_criteria_scores.append(c_scores)
            if summary:
                run_summaries.append(f"#{idx}: {summary}" if len(valid_runs) > 1 else summary)
            for cid, reason in c_reasons.items():
                if reason:
                    run_reasons[cid].append(reason)

        avg_criteria: dict[str, float] = {}
        for crit in task["rubric"]:
            cid = crit["id"]
            vals = [rs[cid] for rs in run_criteria_scores]
            avg_criteria[cid] = round(sum(vals) / len(vals), 2)

        total = round(sum(avg_criteria.values()), 2)
        task_scores[task_id] = {
            "status": "scored",
            "score": total,
            "criteria": avg_criteria,
            "criteria_notes": {cid: " | ".join(notes) for cid, notes in run_reasons.items() if notes},
            "note": " / ".join(run_summaries),
        }

    scoring["scorer"] = "llm-judge"
    scoring["judge_model"] = judge_client.model
    scoring["updated_at"] = datetime.now(timezone.utc).isoformat()

    p.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path = p.parent / "report.md"
    report_path.write_text(render_markdown_report(result, benchmark), encoding="utf-8")
    return result
