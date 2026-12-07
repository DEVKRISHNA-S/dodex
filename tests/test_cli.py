import json
from unittest.mock import patch, MagicMock

import pytest

from patchpilot.cli import build_parser, run_fix


def test_parser_requires_subcommand():
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args([])


def test_fix_parser_defaults():
    parser = build_parser()
    args = parser.parse_args(["fix"])

    assert args.dir == "."
    assert args.provider == "groq"
    assert args.max_attempts == 3


def test_fix_parser_accepts_ollama_provider():
    parser = build_parser()
    args = parser.parse_args(["fix", "--provider", "ollama", "--model", "llama3"])

    assert args.provider == "ollama"
    assert args.model == "llama3"


def test_fix_parser_rejects_invalid_provider():
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["fix", "--provider", "made_up"])


def test_run_fix_rejects_nonexistent_directory(tmp_path, capsys):
    parser = build_parser()
    args = parser.parse_args(["fix", "--dir", str(tmp_path / "does_not_exist")])

    exit_code = run_fix(args)

    assert exit_code == 1
    captured = capsys.readouterr()
    assert "not a valid directory" in captured.err


def test_run_fix_reports_setup_error_cleanly(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    parser = build_parser()
    args = parser.parse_args(["fix", "--dir", str(tmp_path)])

    exit_code = run_fix(args)

    assert exit_code == 1
    captured = capsys.readouterr()
    assert "Setup error" in captured.out or "Setup error" in captured.err


def test_run_fix_success_path_prints_summary(tmp_path, capsys):
    (tmp_path / "tests").mkdir()

    with patch("patchpilot.cli.commands.LLMClient") as MockLLMClient, \
     patch("patchpilot.cli.commands.RepairLoop") as MockRepairLoop:

        mock_outcome = MagicMock()
        mock_outcome.success = True
        mock_outcome.attempts = []
        mock_outcome.stop_reason = "all_tests_passed"
        MockRepairLoop.return_value.run.return_value = mock_outcome

        parser = build_parser()
        args = parser.parse_args(["fix", "--dir", str(tmp_path), "--provider", "ollama", "--model", "llama3"])

        exit_code = run_fix(args)

        assert exit_code == 0
        captured = capsys.readouterr()
        assert "All tests passing" in captured.out