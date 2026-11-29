import json

import pytest

from patchpilot.testing.repair_loop import RepairLoop, RepairLoopError
from patchpilot.testing.test_runner import RunResult, CaseResult
from patchpilot.security.approval import ApprovalGate, AutoDenyBackend, ApprovalDenied as ApprovalDeniedForLoop

class FakeTestRunner:
    """Returns a scripted sequence of RunResults, one per call to run()."""

    def __init__(self, results):
        self.results = list(results)
        self.call_count = 0

    def run(self, target=None, extra_args=None):
        self.call_count += 1
        if not self.results:
            raise RuntimeError("FakeTestRunner ran out of scripted results")
        return self.results.pop(0)


class FakeFileReader:
    def __init__(self, contents):
        self.contents = contents

    def read_file(self, path):
        return self.contents.get(path, "")


class FakeFileEditor:
    def __init__(self):
        self.writes = []

    def write_file(self, path, content,overwrite = False):
        self.writes.append((path, content))


class FakeLLMClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.call_count = 0

    def complete(self, messages, tools=None):
        self.call_count += 1
        if not self.responses:
            raise RuntimeError("FakeLLMClient ran out of scripted responses")
        content = self.responses.pop(0)
        return {"role": "assistant", "content": content, "tool_calls": None}


FAILING_STDOUT = """
============================= FAILURES =============================
______________________________ test_two ______________________________

    def test_two():
>       assert 1 == 2
E       assert 1 == 2

src/sample.py:7: AssertionError
=========================== short test summary info ===========================
FAILED tests/test_sample.py::test_two - assert 1 == 2
"""


def make_failing_result():
    return RunResult(
        return_code=1,
        passed_count=0,
        failed_count=1,
        error_count=0,
        timed_out=False,
        raw_stdout=FAILING_STDOUT,
        raw_stderr="",
        test_cases=[CaseResult(node_id="tests/test_sample.py::test_two", outcome="failed")],
    )


def make_passing_result():
    return RunResult(
        return_code=0,
        passed_count=2,
        failed_count=0,
        error_count=0,
        timed_out=False,
        raw_stdout="2 passed",
        raw_stderr="",
        test_cases=[],
    )


def test_repair_loop_succeeds_first_try_if_already_passing():
    runner = FakeTestRunner([make_passing_result()])
    loop = RepairLoop(
        llm_client=FakeLLMClient([]),
        test_runner=runner,
        file_reader=FakeFileReader({}),
        file_editor=FakeFileEditor(),
        max_attempts=3,
    )

    outcome = loop.run()

    assert outcome.success is True
    assert outcome.stop_reason == "all_tests_passed"
    assert outcome.attempts == []


def test_repair_loop_applies_fix_and_succeeds_on_second_run():
    repair_response = json.dumps({
        "file_path": "src/sample.py",
        "new_content": "def foo():\n    return 2\n",
        "explanation": "Fixed return value",
    })
    runner = FakeTestRunner([make_failing_result(), make_passing_result()])
    editor = FakeFileEditor()

    loop = RepairLoop(
        llm_client=FakeLLMClient([repair_response]),
        test_runner=runner,
        file_reader=FakeFileReader({"src/sample.py": "def foo():\n    return 1\n"}),
        file_editor=editor,
        max_attempts=3,
    )

    outcome = loop.run()

    assert outcome.success is True
    assert outcome.stop_reason == "all_tests_passed"
    assert len(outcome.attempts) == 1
    assert editor.writes == [("src/sample.py", "def foo():\n    return 2\n")]


def test_repair_loop_stops_at_max_attempts():
    repair_response = json.dumps({
        "file_path": "src/sample.py",
        "new_content": "still broken",
        "explanation": "attempted fix",
    })
    # Always fails, never passes, across all attempts + final check.
    runner = FakeTestRunner([
        make_failing_result(), make_failing_result(), make_failing_result(), make_failing_result()
    ])

    loop = RepairLoop(
        llm_client=FakeLLMClient([repair_response, repair_response]),
        test_runner=runner,
        file_reader=FakeFileReader({"src/sample.py": "broken"}),
        file_editor=FakeFileEditor(),
        max_attempts=2,
    )

    outcome = loop.run()

    assert outcome.success is False
    assert outcome.stop_reason == "max_attempts_exhausted"
    assert len(outcome.attempts) == 2


def test_repair_loop_stops_on_unparseable_failure():
    unparseable_result = RunResult(
        return_code=1, passed_count=0, failed_count=1, error_count=0,
        timed_out=False, raw_stdout="total garbage, no FAILURES section",
        raw_stderr="", test_cases=[],
    )
    runner = FakeTestRunner([unparseable_result])

    loop = RepairLoop(
        llm_client=FakeLLMClient([]),
        test_runner=runner,
        file_reader=FakeFileReader({}),
        file_editor=FakeFileEditor(),
        max_attempts=3,
    )

    outcome = loop.run()

    assert outcome.success is False
    assert outcome.stop_reason == "unparseable_failure"


def test_repair_loop_stops_on_invalid_llm_response():
    runner = FakeTestRunner([make_failing_result()])

    loop = RepairLoop(
        llm_client=FakeLLMClient(["not valid json"]),
        test_runner=runner,
        file_reader=FakeFileReader({"src/sample.py": "code"}),
        file_editor=FakeFileEditor(),
        max_attempts=3,
    )

    outcome = loop.run()

    assert outcome.success is False
    assert "repair_generation_failed" in outcome.stop_reason


def test_invalid_max_attempts_rejected():
    with pytest.raises(ValueError):
        RepairLoop(
            llm_client=FakeLLMClient([]),
            test_runner=FakeTestRunner([]),
            file_reader=FakeFileReader({}),
            file_editor=FakeFileEditor(),
            max_attempts=0,
        )
        
def test_repair_loop_respects_approval_denial():
    repair_response = json.dumps({
        "file_path": "src/sample.py",
        "new_content": "def foo():\n    return 2\n",
        "explanation": "Fixed return value",
    })
    runner = FakeTestRunner([make_failing_result()])
    gate = ApprovalGate(AutoDenyBackend())

    loop = RepairLoop(
        llm_client=FakeLLMClient([repair_response]),
        test_runner=runner,
        file_reader=FakeFileReader({"src/sample.py": "def foo():\n    return 1\n"}),
        file_editor=FakeFileEditor(),
        max_attempts=3,
        approval_gate=gate,
    )

    outcome = loop.run()

    assert outcome.success is False
    assert "repair_generation_failed" in outcome.stop_reason