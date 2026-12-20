"""Zero-dependency HTTP server for the interactive SanaeBench Web Scorecard."""

from __future__ import annotations

import json
import mimetypes
import re
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from .reporting import build_leaderboard, calculate_summary, render_markdown_report
from .schema import default_results_dir, default_tasks_path, default_web_dir, get_repo_root, load_benchmark

RUN_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _safe_child(base_dir: Path, rel_path: str) -> Path | None:
    resolved_base = base_dir.resolve()
    candidate = (resolved_base / rel_path.lstrip("/")).resolve()
    try:
        candidate.relative_to(resolved_base)
    except ValueError:
        return None
    return candidate


def _validate_run_id(run_id: str) -> bool:
    return bool(run_id and RUN_ID_RE.match(run_id) and run_id not in (".", ".."))


def create_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    *,
    web_dir: Path | None = None,
    results_dir: Path | None = None,
    tasks_path: Path | None = None,
    assets_dir: Path | None = None,
) -> ThreadingHTTPServer:
    resolved_web = (web_dir or default_web_dir()).resolve()
    resolved_results = (results_dir or default_results_dir()).resolve()
    resolved_tasks = (tasks_path or default_tasks_path()).resolve()
    resolved_assets = (assets_dir or (get_repo_root() / "assets")).resolve()
    benchmark = load_benchmark(resolved_tasks)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, payload: Any, status: int = 200) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _send_file(self, path: Path) -> None:
            if not path.is_file():
                self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
                return
            mime, _ = mimetypes.guess_type(path.name)
            if path.suffix.lower() == ".js":
                mime = "application/javascript; charset=utf-8"
            elif path.suffix.lower() == ".css":
                mime = "text/css; charset=utf-8"
            elif path.suffix.lower() == ".html":
                mime = "text/html; charset=utf-8"
            elif path.suffix.lower() == ".json":
                mime = "application/json; charset=utf-8"
            elif path.suffix.lower() == ".webp":
                mime = "image/webp"
            elif not mime:
                mime = "application/octet-stream"
            data = path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = unquote(parsed.path)

            if path == "/api/tasks":
                self._send_json(benchmark)
                return

            if path == "/api/leaderboard":
                self._send_json(build_leaderboard(resolved_results, benchmark))
                return

            if path == "/api/results":
                items: list[dict[str, Any]] = []
                if resolved_results.is_dir():
                    for rf in sorted(resolved_results.glob("*/result.json"), reverse=True):
                        try:
                            data = json.loads(rf.read_text(encoding="utf-8"))
                        except Exception:
                            continue
                        summary = calculate_summary(data, benchmark)
                        items.append(
                            {
                                "run_id": data.get("run_id") or rf.parent.name,
                                "created_at": data.get("created_at"),
                                "model": data.get("model") or {},
                                "summary": {
                                    "total_score": summary["total_score"],
                                    "text_score": summary["text_score"],
                                    "completed_count": summary["completed_count"],
                                    "total_tasks": summary["total_tasks"],
                                    "grade": summary["grade"],
                                },
                            }
                        )
                self._send_json({"results": items})
                return

            if path.startswith("/api/results/"):
                run_id = path[len("/api/results/") :].strip("/")
                if not _validate_run_id(run_id):
                    self._send_json({"error": "Invalid run_id"}, status=HTTPStatus.BAD_REQUEST)
                    return
                rf = resolved_results / run_id / "result.json"
                if not rf.is_file():
                    self._send_json({"error": "Run not found"}, status=HTTPStatus.NOT_FOUND)
                    return
                self._send_json(json.loads(rf.read_text(encoding="utf-8")))
                return

            if path.startswith("/assets/"):
                rel = path[len("/assets/") :]
                target = _safe_child(resolved_assets, rel)
                if target is None:
                    self._send_json({"error": "Forbidden"}, status=HTTPStatus.FORBIDDEN)
                    return
                self._send_file(target)
                return

            if path in ("/", "/index.html"):
                self._send_file(resolved_web / "index.html")
                return

            target = _safe_child(resolved_web, path)
            if target is None:
                self._send_json({"error": "Forbidden"}, status=HTTPStatus.FORBIDDEN)
                return
            self._send_file(target)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = unquote(parsed.path)

            m = re.match(r"^/api/results/([^/]+)/scores$", path)
            if not m:
                self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
                return

            run_id = m.group(1)
            if not _validate_run_id(run_id):
                self._send_json({"error": "Invalid run_id"}, status=HTTPStatus.BAD_REQUEST)
                return

            rf = resolved_results / run_id / "result.json"
            if not rf.is_file():
                self._send_json({"error": "Run not found"}, status=HTTPStatus.NOT_FOUND)
                return

            try:
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length).decode("utf-8")
                payload = json.loads(body) if body else {}
            except Exception as exc:
                self._send_json({"error": f"Invalid JSON body: {exc}"}, status=HTTPStatus.BAD_REQUEST)
                return

            result = json.loads(rf.read_text(encoding="utf-8"))
            if isinstance(payload.get("model"), dict):
                result.setdefault("model", {}).update(payload["model"])

            scoring_tasks_in = payload.get("tasks")
            if not isinstance(scoring_tasks_in, dict):
                self._send_json({"error": "Missing tasks object"}, status=HTTPStatus.BAD_REQUEST)
                return

            task_map = {t["id"]: t for t in benchmark["tasks"]}
            clean_tasks: dict[str, Any] = {}
            for tid, entry in scoring_tasks_in.items():
                if tid not in task_map or not isinstance(entry, dict):
                    continue
                task_def = task_map[tid]
                status = entry.get("status", "untested")
                if status == "skipped":
                    clean_tasks[tid] = {
                        "status": "skipped",
                        "score": None,
                        "criteria": {},
                        "note": str(entry.get("note") or ""),
                    }
                elif status == "scored":
                    crit_in = entry.get("criteria") or {}
                    clean_crit: dict[str, float] = {}
                    for crit in task_def["rubric"]:
                        cid = crit["id"]
                        if cid in crit_in and crit_in[cid] is not None:
                            try:
                                val = float(crit_in[cid])
                            except (TypeError, ValueError):
                                val = 0.0
                            clean_crit[cid] = max(0.0, min(float(crit["max_score"]), round(val, 2)))
                    if clean_crit:
                        total = round(sum(clean_crit.values()), 2)
                    else:
                        try:
                            total = max(0.0, min(float(task_def["max_score"]), round(float(entry.get("score") or 0.0), 2)))
                        except (TypeError, ValueError):
                            total = 0.0
                    clean_tasks[tid] = {
                        "status": "scored",
                        "score": total,
                        "criteria": clean_crit,
                        "note": str(entry.get("note") or ""),
                    }

            result["scoring"] = {
                "scorer": str(payload.get("scorer") or "human"),
                "judge_model": payload.get("judge_model"),
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "tasks": clean_tasks,
            }
            rf.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            (rf.parent / "report.md").write_text(
                render_markdown_report(result, benchmark), encoding="utf-8"
            )
            summary = calculate_summary(result, benchmark)
            self._send_json({"ok": True, "run_id": run_id, "summary": summary})

    return ThreadingHTTPServer((host, port), Handler)
