"""Command-line interface for SanaeBench v1.0."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import BENCHMARK_VERSION, __version__
from .clients import create_client
from .judge import evaluate_run_with_judge
from .reporting import (
    build_leaderboard,
    render_leaderboard_markdown,
    render_markdown_report,
)
from .runner import BenchmarkRunner, RunConfig
from .schema import (
    default_manifest_path,
    default_results_dir,
    default_tasks_path,
    default_web_dir,
    load_benchmark,
    render_web_data_js,
    sync_web_data,
    validate_benchmark,
)
from .server import create_server


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _cmd_list(args: argparse.Namespace) -> int:
    data = load_benchmark(args.tasks)
    print(f"{data['name']} — {data['subtitle']}")
    print(f"共 {len(data['tasks'])} 个模块，满分 {data['total_score']} 分（纯文本 {data['text_only_score']} / 视觉 {data['vision_score']}）")
    print("")
    print(f"{'编号':<4} {'模块':<18} {'类型':<6} {'轮次':<4} {'T':<5} {'满分':<4} ID")
    print("-" * 74)
    for t in data["tasks"]:
        mod = "视觉" if t["modality"] == "vision" else "文本"
        print(
            f"{t['code']:<4} {t['title_zh']:<16} {mod:<6} {len(t['turns']):<4} "
            f"{t['temperature']:<5.1f} {t['max_score']:<4} {t['id']}"
        )
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    tasks_path = Path(args.tasks)
    data = load_benchmark(tasks_path)
    errors = validate_benchmark(data)

    web_js = default_web_dir() / "benchmark-data.js"
    if not web_js.exists():
        errors.append(f"Missing {web_js} (run `python -m sanaebench sync-web`).")
    else:
        expected_js = render_web_data_js(data)
        actual_js = web_js.read_text(encoding="utf-8")
        if actual_js != expected_js:
            errors.append(f"{web_js} is out of sync with {tasks_path} (run `python -m sanaebench sync-web`).")

    if errors:
        print("校验失败：", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(
        f"校验通过：{data['name']} | {len(data['tasks'])} 个模块 | "
        f"总分 {data['total_score']} 分（文本 {data['text_only_score']} + 视觉 {data['vision_score']}）| "
        "web/benchmark-data.js 已同步"
    )
    return 0


def _cmd_sync_web(args: argparse.Namespace) -> int:
    out = sync_web_data(args.tasks, args.out)
    print(f"已同步 Web 数据：{out}")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    think_flag = None
    if args.think == "on":
        think_flag = True
    elif args.think == "off":
        think_flag = False

    client = create_client(
        args.provider,
        args.base_url,
        args.model,
        api_key=args.api_key,
        timeout_s=args.timeout,
        think=think_flag,
    )
    task_codes = [c.strip() for c in args.tasks_filter.split(",") if c.strip()] if args.tasks_filter else None
    config = RunConfig(
        model=args.model,
        provider=args.provider,
        base_url=args.base_url,
        runs=args.runs,
        context_length=args.context_length,
        temp_override=args.temperature,
        max_tokens=args.max_tokens,
        task_codes=task_codes,
        text_only=args.text_only,
        quantization=args.quantization,
        thinking_mode=args.thinking_mode,
        vision_encoder=args.vision_encoder,
        notes=args.notes,
        monitor_vram=not args.no_vram,
        tasks_path=Path(args.tasks),
        manifest_path=Path(args.manifest),
        results_dir=Path(args.results_dir),
        run_id=args.run_id,
    )
    runner = BenchmarkRunner(client, config, progress_cb=lambda msg: print(msg, flush=True))
    result_path, result = runner.run()
    print("")
    print(f"运行完成：{result_path}")
    print(f"报告文件：{result_path.parent / 'report.md'}")
    print(
        f"峰值显存：{result['model'].get('peak_vram_gb') or '—'} GB | "
        f"平均速度：{result['model'].get('avg_tokens_per_s') or '—'} tokens/s"
    )
    return 0


def _cmd_judge(args: argparse.Namespace) -> int:
    judge_client = create_client(
        args.provider,
        args.base_url,
        args.model,
        api_key=args.api_key,
        timeout_s=args.timeout,
    )
    evaluate_run_with_judge(
        args.result,
        judge_client,
        tasks_path=args.tasks,
        overwrite=args.overwrite,
        progress_cb=lambda msg: print(msg, flush=True),
    )
    print(f"裁判评分完成：{args.result}")
    print(f"已更新报告：{Path(args.result).parent / 'report.md'}")
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    benchmark = load_benchmark(args.tasks)
    result_path = Path(args.result)
    result = json.loads(result_path.read_text(encoding="utf-8"))
    md = render_markdown_report(result, benchmark)
    out = Path(args.out) if args.out else (result_path.parent / "report.md")
    out.write_text(md, encoding="utf-8")
    print(f"已生成报告：{out}")
    return 0


def _cmd_leaderboard(args: argparse.Namespace) -> int:
    benchmark = load_benchmark(args.tasks)
    results_dir = Path(args.results_dir)
    board = build_leaderboard(results_dir, benchmark)
    md = render_leaderboard_markdown(board)

    results_dir.mkdir(parents=True, exist_ok=True)
    json_out = Path(args.json_out) if args.json_out else (results_dir / "leaderboard.json")
    md_out = Path(args.md_out) if args.md_out else (results_dir / "leaderboard.md")
    json_out.write_text(json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8")
    md_out.write_text(md, encoding="utf-8")
    print(md)
    print(f"已保存：{json_out} / {md_out}")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    server = create_server(
        host=args.host,
        port=args.port,
        results_dir=Path(args.results_dir),
        tasks_path=Path(args.tasks),
    )
    host, port = server.server_address[:2]
    print(f"SanaeBench Web 评分表已启动：http://{host}:{port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止。")
    finally:
        server.server_close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sanaebench",
        description=f"SanaeBench {BENCHMARK_VERSION} — 本地小模型与多模态模型评测工具",
    )
    parser.add_argument("--version", action="version", version=f"sanaebench {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="列出全部 10 个测试模块")
    p_list.add_argument("--tasks", default=str(default_tasks_path()), help="tasks.json 路径")
    p_list.set_defaults(func=_cmd_list)

    p_val = sub.add_parser("validate", help="校验题库结构、分值与 Web 数据同步")
    p_val.add_argument("--tasks", default=str(default_tasks_path()), help="tasks.json 路径")
    p_val.set_defaults(func=_cmd_validate)

    p_sync = sub.add_parser("sync-web", help="从 tasks.json 重新生成 web/benchmark-data.js")
    p_sync.add_argument("--tasks", default=str(default_tasks_path()), help="tasks.json 路径")
    p_sync.add_argument("--out", default=str(default_web_dir() / "benchmark-data.js"), help="输出 JS 文件路径")
    p_sync.set_defaults(func=_cmd_sync_web)

    p_run = sub.add_parser("run", help="对本地或远程推理服务执行 SanaeBench 评测")
    p_run.add_argument("--provider", choices=("openai", "ollama"), default="openai")
    p_run.add_argument("--base-url", default="http://127.0.0.1:11434/v1", help="API 地址")
    p_run.add_argument("--model", required=True, help="模型名称")
    p_run.add_argument("--api-key", default="sk-local", help="API Key（OpenAI 兼容接口）")
    p_run.add_argument("--runs", type=int, default=1, help="每题重复运行次数（规范推荐 3）")
    p_run.add_argument("--context-length", type=int, default=8192, help="上下文长度（默认 8192）")
    p_run.add_argument("--temperature", type=float, default=None, help="覆盖每题默认 temperature")
    p_run.add_argument("--max-tokens", type=int, default=None, help="可选最大输出 token 数")
    p_run.add_argument("--tasks-filter", default=None, help="仅运行指定题目，如 01,04,10")
    p_run.add_argument("--text-only", action="store_true", help="纯文本模式（跳过 02/03/08）")
    p_run.add_argument("--think", choices=("auto", "on", "off"), default="auto", help="Ollama think 参数")
    p_run.add_argument("--quantization", default="", help="量化精度记录，如 Q4_K_M")
    p_run.add_argument("--thinking-mode", default="", help="思考模式记录，如 off / enabled")
    p_run.add_argument("--vision-encoder", default="", help="视觉编码器版本记录")
    p_run.add_argument("--notes", default="", help="额外备注")
    p_run.add_argument("--no-vram", action="store_true", help="禁用 nvidia-smi 显存监控")
    p_run.add_argument("--timeout", type=float, default=300.0, help="单次请求超时（秒）")
    p_run.add_argument("--run-id", default=None, help="自定义运行目录 ID")
    p_run.add_argument("--tasks", default=str(default_tasks_path()))
    p_run.add_argument("--manifest", default=str(default_manifest_path()))
    p_run.add_argument("--results-dir", default=str(default_results_dir()))
    p_run.set_defaults(func=_cmd_run)

    p_judge = sub.add_parser("judge", help="使用 LLM-as-a-Judge 对已保存结果进行打分")
    p_judge.add_argument("result", help="result.json 路径")
    p_judge.add_argument("--provider", choices=("openai", "ollama"), default="openai")
    p_judge.add_argument("--base-url", required=True, help="裁判模型 API 地址")
    p_judge.add_argument("--model", required=True, help="裁判模型名称")
    p_judge.add_argument("--api-key", default="sk-local")
    p_judge.add_argument("--timeout", type=float, default=180.0)
    p_judge.add_argument("--overwrite", action="store_true", help="覆盖已有题目评分")
    p_judge.add_argument("--tasks", default=str(default_tasks_path()))
    p_judge.set_defaults(func=_cmd_judge)

    p_rep = sub.add_parser("report", help="从 result.json 重新渲染 Markdown 测试报告")
    p_rep.add_argument("result", help="result.json 路径")
    p_rep.add_argument("--out", default=None, help="输出 Markdown 路径")
    p_rep.add_argument("--tasks", default=str(default_tasks_path()))
    p_rep.set_defaults(func=_cmd_report)

    p_lb = sub.add_parser("leaderboard", help="汇总 results/ 生成多模型对比榜")
    p_lb.add_argument("--results-dir", default=str(default_results_dir()))
    p_lb.add_argument("--json-out", default=None)
    p_lb.add_argument("--md-out", default=None)
    p_lb.add_argument("--tasks", default=str(default_tasks_path()))
    p_lb.set_defaults(func=_cmd_leaderboard)

    p_srv = sub.add_parser("serve", help="启动本地交互式 Web 评分表服务")
    p_srv.add_argument("--host", default="127.0.0.1")
    p_srv.add_argument("--port", type=int, default=8765)
    p_srv.add_argument("--results-dir", default=str(default_results_dir()))
    p_srv.add_argument("--tasks", default=str(default_tasks_path()))
    p_srv.set_defaults(func=_cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)
