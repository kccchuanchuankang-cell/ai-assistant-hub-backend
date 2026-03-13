#!/usr/bin/env python3
"""
Run the Grooming crew: input Epic/Stories -> virtual meeting -> Markdown report.
Usage:
  python main.py "As a user I want to login so that I can access my account"
  python main.py --input backlog.txt --output output/grooming_report.md
  python main.py chat --input backlog.txt -o output/chat_report.md
"""
import argparse
import logging
import os
import sys
from pathlib import Path

# Add project root for imports
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dotenv import load_dotenv
load_dotenv()

from src.config import DEFAULT_OUTPUT_DIR, DEFAULT_OUTPUT_FILE
from src.crew import create_grooming_crew
from src.models.input_model import GroomingInput
from src.output.markdown import write_report_markdown
from src.tasks import get_stream_step_labels


def _read_optional_doc(file_arg: str | None) -> str:
    if not file_arg:
        return ""
    p = Path(file_arg)
    if not p.exists():
        return ""
    return p.read_text(encoding="utf-8", errors="replace").strip()


def _add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--input", "-i",
        dest="input_file",
        help="Path to file containing backlog (first turn in chat mode).",
    )
    parser.add_argument(
        "--output", "-o",
        default=str(DEFAULT_OUTPUT_FILE),
        help=f"Output Markdown file path (default: {DEFAULT_OUTPUT_FILE}).",
    )
    parser.add_argument("--prd", help="Optional path to PRD file for context.")
    parser.add_argument("--competitor-dir", help="Optional directory for competitor docs.")
    parser.add_argument("--pain-points-dir", help="Optional directory for pain-points / feedback docs.")
    parser.add_argument(
        "--platform", "-p",
        help="平台（如 Web、iOS、Android、小程序、API、后台），用于约束验收与实现范围。",
    )
    parser.add_argument(
        "--platform-file",
        help="平台说明文档路径（.md/.txt），内容将作为「平台」传入；与 -p 二选一，文件优先。",
    )
    parser.add_argument(
        "--audience", "-a",
        dest="target_audience",
        help="需求面向的对象（如 普通用户、企业管理员、商家、内部运营）。",
    )
    parser.add_argument(
        "--audience-file",
        help="面向对象说明文档路径（.md/.txt），内容将作为「需求面向对象」传入；与 -a 二选一，文件优先。",
    )
    parser.add_argument(
        "--verbose-stream",
        action="store_true",
        help="在控制台按步骤展示每个 Agent 的完整输出（带步骤标题，默认仅打印步骤进度）。",
    )
    parser.add_argument(
        "--parallel",
        action="store_true",
        help="多 Agent 并行：PO/Tech/QA/用户代言人 同时执行后汇总（无上下游依赖，适合快速初筛）。",
    )
    parser.add_argument(
        "--show-logs",
        action="store_true",
        help="同时将 CrewAI/LiteLLM 等库的日志输出到控制台（与步骤进度一起展示）。",
    )
    parser.add_argument(
        "--rounds",
        type=int,
        default=1,
        metavar="N",
        help="讨论轮数：每轮为 PO→Tech→QA→User，第二轮起基于上一轮输出补充/修正（默认 1）。",
    )


def run_grooming_round(
    backlog_text: str,
    output_path: Path,
    *,
    platform_text: str,
    audience_text: str,
    prd_path: str | None,
    competitor_dir: str | None,
    pain_points_dir: str | None,
    stream_step_labels: list[str],
    verbose_stream: bool,
    num_rounds: int,
    parallel: bool,
) -> str:
    """Run one Grooming pipeline with given backlog; write report to output_path; return raw report text."""
    inputs = GroomingInput(
        epic_or_stories=backlog_text,
        platform=platform_text or None,
        target_audience=audience_text or None,
        prd_path=prd_path,
        competitor_source=competitor_dir,
        pain_points_source=pain_points_dir,
    )
    kickoff_inputs = inputs.to_kickoff_inputs()
    crew = create_grooming_crew(
        output_file=str(output_path),
        stream=True,
        parallel=parallel,
        num_rounds=num_rounds,
    )
    total_steps = len(stream_step_labels)
    if num_rounds > 1:
        print(f"  开始虚拟 Grooming 会议（{num_rounds} 轮讨论，共 {total_steps} 步）…", flush=True)
    elif parallel:
        print("  开始虚拟 Grooming 会议（并行模式）…", flush=True)
    else:
        print(f"  开始虚拟 Grooming 会议（共 {total_steps} 步）…", flush=True)
    streaming = crew.kickoff(inputs=kickoff_inputs)

    last_task_index = -1
    task_output_buffer: list[str] = []
    for chunk in streaming:
        idx = getattr(chunk, "task_index", None)
        content = getattr(chunk, "content", None) or ""
        if idx is not None and idx != last_task_index and 0 <= idx < len(stream_step_labels):
            if last_task_index >= 0 and verbose_stream and task_output_buffer:
                print("\n--- " + stream_step_labels[last_task_index] + " 输出 ---", flush=True)
                print("".join(task_output_buffer), flush=True)
            task_output_buffer = []
            last_task_index = idx
            print(f"  ▶ [{stream_step_labels[idx]}] 执行中 …", flush=True)
        if verbose_stream and content:
            task_output_buffer.append(content)
    if verbose_stream and last_task_index >= 0 and task_output_buffer:
        print("\n--- " + stream_step_labels[last_task_index] + " 输出 ---", flush=True)
        print("".join(task_output_buffer), flush=True)
    print("  完成。", flush=True)

    result = getattr(streaming, "result", None)
    raw = getattr(result, "raw", None) if result else None
    if not raw and hasattr(streaming, "get_full_text"):
        raw = streaming.get_full_text()
    if not raw:
        raw = str(result) if result else "(无结果)"
    if not raw or len(raw.strip()) < 50:
        raw = f"# Grooming 报告\n\n(输出不完整或为空)\n\nRaw: {result!r}"
    write_report_markdown(raw, output_path)
    return raw


def read_multiline_until_empty(prompt: str) -> str:
    """Print prompt, read lines from stdin until an empty line; return joined text (excluding final empty)."""
    print(prompt, flush=True)
    lines: list[str] = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip() == "":
            break
        lines.append(line)
    return "\n".join(lines).strip()


def run_chat(args: argparse.Namespace, output_path: Path, platform_text: str, audience_text: str) -> None:
    """Interactive chat loop: accumulate backlog from user, run grooming each turn, overwrite report."""
    num_rounds = max(1, getattr(args, "rounds", 1))
    stream_step_labels = get_stream_step_labels(num_rounds)
    verbose_stream = getattr(args, "verbose_stream", False)
    parallel = getattr(args, "parallel", False)
    prd_path = args.prd or os.getenv("GROOMING_PRD_PATH")
    competitor_dir = args.competitor_dir or os.getenv("GROOMING_COMPETITOR_DIR")
    pain_points_dir = args.pain_points_dir or os.getenv("GROOMING_PAIN_POINTS_DIR")

    if args.input_file:
        path = Path(args.input_file)
        if not path.exists():
            print(f"Error: input file not found: {path}", file=sys.stderr)
            sys.exit(1)
        accumulated_backlog = path.read_text(encoding="utf-8", errors="replace").strip()
        print("--- 用户（首条 backlog，来自文件）---", flush=True)
        print(accumulated_backlog[:500] + ("..." if len(accumulated_backlog) > 500 else ""), flush=True)
        print("", flush=True)
    else:
        accumulated_backlog = read_multiline_until_empty(
            "请输入首条 backlog（多行粘贴后以空行结束）："
        )
        if not accumulated_backlog:
            print("未输入内容，退出。", file=sys.stderr)
            sys.exit(0)
        print("--- 用户（首条 backlog）---", flush=True)
        print(accumulated_backlog[:500] + ("..." if len(accumulated_backlog) > 500 else ""), flush=True)
        print("", flush=True)

    print("正在创建 Grooming 小组（PO、Tech、QA、用户代言人）...", flush=True)
    run_grooming_round(
        accumulated_backlog,
        output_path,
        platform_text=platform_text,
        audience_text=audience_text,
        prd_path=prd_path,
        competitor_dir=competitor_dir,
        pain_points_dir=pain_points_dir,
        stream_step_labels=stream_step_labels,
        verbose_stream=verbose_stream,
        num_rounds=num_rounds,
        parallel=parallel,
    )

    while True:
        follow_up = read_multiline_until_empty(
            "您还可以补充需求或追问（直接回车结束会话）："
        )
        if not follow_up:
            break
        accumulated_backlog += "\n\n--- 用户补充 ---\n" + follow_up
        print("--- 用户（补充）---", flush=True)
        print(follow_up[:500] + ("..." if len(follow_up) > 500 else ""), flush=True)
        print("", flush=True)
        run_grooming_round(
            accumulated_backlog,
            output_path,
            platform_text=platform_text,
            audience_text=audience_text,
            prd_path=prd_path,
            competitor_dir=competitor_dir,
            pain_points_dir=pain_points_dir,
            stream_step_labels=stream_step_labels,
            verbose_stream=verbose_stream,
            num_rounds=num_rounds,
            parallel=parallel,
        )
    print(f"会话结束，报告已保存至: {output_path}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run AI-driven Backlog Grooming (virtual meeting).")
    parser.add_argument(
        "backlog_or_chat",
        nargs="?",
        default=None,
        help="Backlog text, or 'chat' for chat mode (multi-turn).",
    )
    _add_common_args(parser)

    args = parser.parse_args()

    if getattr(args, "show_logs", False):
        logging.basicConfig(
            level=logging.INFO,
            format="[%(asctime)s] %(levelname)s %(name)s: %(message)s",
            datefmt="%H:%M:%S",
            stream=sys.stderr,
            force=True,
        )
        for name in ("crewai", "litellm"):
            logging.getLogger(name).setLevel(logging.DEBUG)

    def _platform_audience() -> tuple[str, str]:
        platform_text = _read_optional_doc(getattr(args, "platform_file", None))
        if not platform_text:
            platform_text = getattr(args, "platform", None) or os.getenv("GROOMING_PLATFORM") or ""
        audience_text = _read_optional_doc(getattr(args, "audience_file", None))
        if not audience_text:
            audience_text = getattr(args, "target_audience", None) or os.getenv("GROOMING_TARGET_AUDIENCE") or ""
        return platform_text, audience_text

    DEFAULT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    platform_text, audience_text = _platform_audience()

    is_chat = (args.backlog_or_chat or "").strip().lower() == "chat"
    if is_chat:
        run_chat(args, output_path, platform_text, audience_text)
        return

    # Single-run mode
    backlog_text: str
    if args.backlog_or_chat:
        backlog_text = args.backlog_or_chat
    elif getattr(args, "input_file", None):
        path = Path(args.input_file)
        if not path.exists():
            print(f"Error: input file not found: {path}", file=sys.stderr)
            sys.exit(1)
        backlog_text = path.read_text(encoding="utf-8", errors="replace")
    else:
        parser.print_help()
        print("\nExample: python main.py \"As a user I want to login so that I can access my account\"")
        print("         python main.py --input backlog.txt -o output/grooming_report.md")
        print("         python main.py chat --input backlog.txt -o output/chat_report.md")
        sys.exit(1)

    num_rounds = max(1, getattr(args, "rounds", 1))
    stream_step_labels = get_stream_step_labels(num_rounds)
    verbose_stream = getattr(args, "verbose_stream", False)
    parallel = getattr(args, "parallel", False)
    prd_path = getattr(args, "prd", None) or os.getenv("GROOMING_PRD_PATH")
    competitor_dir = getattr(args, "competitor_dir", None) or os.getenv("GROOMING_COMPETITOR_DIR")
    pain_points_dir = getattr(args, "pain_points_dir", None) or os.getenv("GROOMING_PAIN_POINTS_DIR")

    print("正在创建 Grooming 小组（PO、Tech、QA、用户代言人）...")
    run_grooming_round(
        backlog_text,
        output_path,
        platform_text=platform_text,
        audience_text=audience_text,
        prd_path=prd_path,
        competitor_dir=competitor_dir,
        pain_points_dir=pain_points_dir,
        stream_step_labels=stream_step_labels,
        verbose_stream=verbose_stream,
        num_rounds=num_rounds,
        parallel=parallel,
    )
    print(f"\n报告已写入: {output_path}")


if __name__ == "__main__":
    main()
