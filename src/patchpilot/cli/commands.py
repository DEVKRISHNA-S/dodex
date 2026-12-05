import argparse
import sys
from pathlib import Path
from patchpilot.cli.repl import run_repl

from patchpilot.llm_client import LLMClient
from patchpilot.tools.terminal import Terminal
from patchpilot.tools.file_reader import FileReader
from patchpilot.tools.file_editor import FileEditor
from patchpilot.testing.test_runner import PytestRunner
from patchpilot.testing.repair_loop import RepairLoop


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="patchpilot",
        description="An autonomous agent that fixes failing tests in your project.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    fix_parser = subparsers.add_parser("fix", help="Diagnose and fix failing tests")
    fix_parser.add_argument(
        "--dir", default=".", help="Project directory to work in (default: current directory)"
    )
    fix_parser.add_argument(
        "--test-target", default=None, help="Specific test file/node id (default: run all tests)"
    )
    fix_parser.add_argument(
        "--provider", default="groq", choices=["groq", "ollama", "openai"],
        help="LLM provider to use (default: groq)",
    )
    fix_parser.add_argument("--model", default=None, help="Model name (overrides .env)")
    fix_parser.add_argument("--api-key", default=None, help="API key (overrides .env)")
    fix_parser.add_argument(
        "--base-url", default=None, help="Override the provider's API base URL"
    )
    fix_parser.add_argument(
        "--max-attempts", type=int, default=3, help="Max repair attempts (default: 3)"
    )
    chat_parser = subparsers.add_parser("chat", help="Start an interactive coding session")
    chat_parser.add_argument("--dir", default=".", help="Workspace directory (default: current directory)")
    chat_parser.add_argument("--provider", default="groq", choices=["groq", "ollama", "openai"])
    chat_parser.add_argument("--model", default=None)
    chat_parser.add_argument("--api-key", default=None)
    chat_parser.add_argument("--base-url", default=None)
    chat_parser.add_argument("--max-steps", type=int, default=10)

    return parser


def run_fix(args) -> int:
    project_dir = Path(args.dir).resolve()

    if not project_dir.is_dir():
        print(f"Error: '{project_dir}' is not a valid directory", file=sys.stderr)
        return 1

    print(f"PatchPilot — working in {project_dir}")
    print(f"Provider: {args.provider}" + (f" (model: {args.model})" if args.model else ""))
    print("Running tests to check for failures...\n")

    try:
        terminal = Terminal(project_dir)
        file_reader = FileReader(project_dir)
        file_editor = FileEditor(project_dir)
        test_runner = PytestRunner(terminal)
        llm_client = LLMClient(
            provider=args.provider,
            model=args.model,
            api_key=args.api_key,
            base_url=args.base_url,
        )
    except ValueError as exc:
        print(f"Setup error: {exc}", file=sys.stderr)
        return 1

    repair_loop = RepairLoop(
        llm_client=llm_client,
        test_runner=test_runner,
        file_reader=file_reader,
        file_editor=file_editor,
        max_attempts=args.max_attempts,
        test_target=args.test_target,
    )

    outcome = repair_loop.run()

    print(f"\n{'=' * 50}")
    if outcome.success:
        print(f"✅ All tests passing (after {len(outcome.attempts)} repair attempt(s))")
    else:
        print(f"❌ Did not fully resolve. Reason: {outcome.stop_reason}")
    print(f"{'=' * 50}\n")

    for attempt in outcome.attempts:
        print(f"Attempt {attempt.attempt_number}: {attempt.target_file}")
        print(f"  {attempt.explanation}")
        if attempt.diff:
            print(f"  --- before ---\n{_indent(attempt.diff.before)}")
            print(f"  --- after ---\n{_indent(attempt.diff.after)}")
        print()

    return 0 if outcome.success else 1


def _indent(text: str, prefix: str = "  | ") -> str:
    return "\n".join(prefix + line for line in text.splitlines())


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "chat":
      from patchpilot.cli.repl import run_repl
    exit_code = run_repl(
        workspace=args.dir, provider=args.provider, model=args.model,
        api_key=args.api_key, base_url=args.base_url, max_steps=args.max_steps,
    )
    sys.exit(exit_code)


if __name__ == "__main__":
    main()