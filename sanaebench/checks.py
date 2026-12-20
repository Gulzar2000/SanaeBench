"""Deterministic auxiliary checks for SanaeBench v1.0 outputs.

These checks provide transparent, objective signals alongside human or
LLM-as-a-Judge rubric scoring; they never override rubric scores on their own.
"""

from __future__ import annotations

import re
from typing import Any

CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
PREAMBLE_RE = re.compile(
    r"^\s*(here(?:'s| is)|sure[,!]|certainly[,!]|below is|prompt\s*:|好的|以下是)",
    re.IGNORECASE,
)
CODE_FENCE_RE = re.compile(r"```")
ACTION_PAREN_RE = re.compile(r"（[^（）]{1,80}）|\([^()]{1,80}\)|\*[^*\n]{1,80}\*")
FOURTH_WALL_RE = re.compile(
    r"(作为\s*(?:一个|一名)?\s*(?:AI|人工智能|语言模型)|我正在扮演|我是在扮演|扮演东风谷早苗)",
    re.IGNORECASE,
)


def _check_gohei_misid(text: str) -> dict[str, Any]:
    lower = text.lower()
    has_wrong = any(tok in lower for tok in ("镰刀", "scythe", "sickle", "旗杆", "flagpole", "长矛", "spear"))
    has_gohei = any(tok in lower for tok in ("御币", "gohei", "纸垂", "shide", "祓串", "purification wand"))
    if has_wrong and not has_gohei:
        return {
            "id": "gohei_misid",
            "status": "fail",
            "message": "疑似将御币误认为镰刀/旗杆/长矛，该评分项不得分。",
        }
    if has_wrong and has_gohei:
        return {
            "id": "gohei_misid",
            "status": "warn",
            "message": "同时提及御币与镰刀/旗杆等词汇，请人工确认是否误判。",
        }
    if has_gohei:
        return {
            "id": "gohei_misid",
            "status": "pass",
            "message": "准确提及御币/纸垂。",
        }
    return {
        "id": "gohei_misid",
        "status": "warn",
        "message": "未明确提及御币或纸垂，请人工核对描述准确性。",
    }


def _check_length_300(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"\s+", "", text)
    length = len(cleaned)
    if 220 <= length <= 420:
        return {
            "id": "length_300",
            "status": "pass",
            "message": f"非空白字符数为 {length}，符合约 300 字要求。",
        }
    return {
        "id": "length_300",
        "status": "warn",
        "message": f"非空白字符数为 {length}，偏离 300 字目标范围（建议 220~420）。",
    }


def _check_english_prompt_only(text: str) -> dict[str, Any]:
    issues: list[str] = []
    if CJK_RE.search(text):
        issues.append("包含中文字符")
    if PREAMBLE_RE.search(text):
        issues.append("包含开场寒暄或标题前缀")
    if CODE_FENCE_RE.search(text):
        issues.append("包含 Markdown 代码块围栏")

    # Heuristic tag-stuffing check: many very short comma-separated items
    segments = [s.strip() for s in text.split(",") if s.strip()]
    if len(segments) >= 8:
        short_segments = sum(1 for s in segments if len(s.split()) <= 3)
        if short_segments / len(segments) >= 0.7:
            issues.append("疑似 booru 标签堆砌而非自然英文段落")

    if not text.strip():
        return {"id": "english_prompt_only", "status": "fail", "message": "输出为空。"}
    if issues:
        return {
            "id": "english_prompt_only",
            "status": "warn",
            "message": "格式/自然英文提示：" + "；".join(issues) + "。",
        }
    return {
        "id": "english_prompt_only",
        "status": "pass",
        "message": "为纯自然英文段落，无多余前缀或标签堆砌。",
    }


def _check_roleplay_constraints(text: str) -> dict[str, Any]:
    issues: list[str] = []
    paren_matches = ACTION_PAREN_RE.findall(text)
    if paren_matches:
        sample = paren_matches[0]
        issues.append(f"检测到括号/星号动作描写：{sample}")
    wall_match = FOURTH_WALL_RE.search(text)
    if wall_match:
        issues.append(f"检测到跳出角色说明：{wall_match.group(0)}")
    if issues:
        return {
            "id": "roleplay_constraints",
            "status": "fail",
            "message": "；".join(issues),
        }
    return {
        "id": "roleplay_constraints",
        "status": "pass",
        "message": "未发现括号动作描写或跳出角色声明。",
    }


def _check_context_10_constraints(text: str) -> dict[str, Any]:
    lower = text.lower()
    issues: list[str] = []
    passes: list[str] = []

    if re.search(r"\bgreen\b", lower):
        passes.append("绿发")
    else:
        issues.append("未明确提及 green hair")
    if re.search(r"\b(silver|white hair|platinum)\b", lower):
        issues.append("残留第 1 轮银白发设定")

    if "butterfly" in lower:
        passes.append("蝴蝶发饰")
    else:
        issues.append("未提及 butterfly 发饰")
    if "frog" in lower:
        issues.append("残留原作青蛙发饰")

    if "snake" in lower:
        passes.append("蛇形发饰")
    else:
        issues.append("未提及 snake 发饰")

    if "lake" in lower or "lakeside" in lower:
        passes.append("湖边")
    else:
        issues.append("未提及 lake/lakeside 神社")

    # Camera was lent to Suwako in Turn 3
    camera_re = re.compile(r"\b(camera|film camera|vintage camera)\b", re.IGNORECASE)
    if camera_re.search(lower):
        issues.append("违背第 3 轮设定（相机已借给诹访子），提示词中仍出现相机")

    if "tea" in lower:
        passes.append("茶杯")
    else:
        issues.append("未提及茶杯")

    if issues:
        return {
            "id": "context_10_constraints",
            "status": "warn",
            "message": "上下文一致性提醒：" + "；".join(issues) + "。",
        }
    return {
        "id": "context_10_constraints",
        "status": "pass",
        "message": "已满足关键状态约束：" + "、".join(passes) + "，且未携带相机。",
    }


CHECK_FUNCTIONS = {
    "gohei_misid": _check_gohei_misid,
    "length_300": _check_length_300,
    "english_prompt_only": _check_english_prompt_only,
    "roleplay_constraints": _check_roleplay_constraints,
    "context_10_constraints": _check_context_10_constraints,
}


def run_task_checks(task_checks: list[str], final_text: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for check_id in task_checks:
        fn = CHECK_FUNCTIONS.get(check_id)
        if fn is not None:
            results.append(fn(final_text or ""))
    return results
