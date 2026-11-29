import pytest

from patchpilot.tools.terminal import Terminal
from patchpilot.testing.test_runner import PytestRunner


PASSING_TEST_FILE = """
def test_one():
    assert 1 + 1 == 2

def test_two():
    assert "a" + "b" == "ab"
"""

FAILING_TEST_FILE = """
def test_one():
    assert 1 + 1 == 2

def test_two():
    assert 1 == 2
"""

ERROR_TEST_FILE = """
def test_one():
    raise RuntimeError("boom")
"""


def write_test_file(tmp_path, content):
    test_dir = tmp_path / "tests"
    test_dir.mkdir(exist_ok=True)
    test_file = test_dir / "test_sample.py"
    test_file.write_text(content, encoding="utf-8")
    return test_file


def test_run_all_passing(tmp_path):
    write_test_file(tmp_path, PASSING_TEST_FILE)
    terminal = Terminal(tmp_path)
    runner = PytestRunner(terminal)

    result = runner.run(target="tests/test_sample.py")

    assert result.all_passed is True
    assert result.passed_count == 2
    assert result.failed_count == 0
    assert result.failed_test_ids() == []


def test_run_with_failures(tmp_path):
    write_test_file(tmp_path, FAILING_TEST_FILE)
    terminal = Terminal(tmp_path)
    runner = PytestRunner(terminal)

    result = runner.run(target="tests/test_sample.py")

    assert result.all_passed is False
    assert result.passed_count == 1
    assert result.failed_count == 1
    assert "tests/test_sample.py::test_two" in result.failed_test_ids()


def test_run_with_runtime_error(tmp_path):
    write_test_file(tmp_path, ERROR_TEST_FILE)
    terminal = Terminal(tmp_path)
    runner = PytestRunner(terminal)

    result = runner.run(target="tests/test_sample.py")

    assert result.all_passed is False
    assert result.failed_count == 1  # pytest reports uncaught exceptions as FAILED


def test_run_specific_node_id(tmp_path):
    write_test_file(tmp_path, FAILING_TEST_FILE)
    terminal = Terminal(tmp_path)
    runner = PytestRunner(terminal)

    result = runner.run(target="tests/test_sample.py::test_one")

    assert result.all_passed is True
    assert result.passed_count == 1
    assert result.failed_count == 0


def test_to_dict_shape(tmp_path):
    write_test_file(tmp_path, PASSING_TEST_FILE)
    terminal = Terminal(tmp_path)
    runner = PytestRunner(terminal)

    result = runner.run(target="tests/test_sample.py")
    data = result.to_dict()

    assert data["all_passed"] is True
    assert data["passed_count"] == 2
    assert len(data["test_cases"]) == 2


def test_invalid_timeout_rejected(tmp_path):
    terminal = Terminal(tmp_path)
    with pytest.raises(ValueError):
        PytestRunner(terminal, default_timeout=0)