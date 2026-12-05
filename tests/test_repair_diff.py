import json

from patchpilot.testing.repair_loop import RepairLoop
from patchpilot.testing.test_runner import RunResult, CaseResult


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


class FakeTestRunner:
    def __init__(self, results):
        self.results = list(results)

    def run(self, target=None, extra_args=None):
        return self.results.pop(0)


class FakeFileReader:
    def __init__(self, contents):
        self.contents = contents

    def read_file(self, path):
        return self.contents.get(path, "")


class FakeFileEditor:
    def __init__(self):
        self.writes = []

    def write_file(self, path, content, overwrite=False):
        self.writes.append((path, content))


class FakeLLMClient:
    def __init__(self, responses):
        self.responses = list(responses)

    def complete(self, messages, tools=None):
        content = self.responses.pop(0)
        return {"role": "assistant", "content": content, "tool_calls": None}


def make_failing_result():
    return RunResult(
        return_code=1, passed_count=0, failed_count=1, error_count=0,
        timed_out=False, raw_stdout=FAILING_STDOUT, raw_stderr="",
        test_cases=[CaseResult(node_id="tests/test_sample.py::test_two", outcome="failed")],
    )


def make_passing_result():
    return RunResult(
        return_code=0, passed_count=2, failed_count=0, error_count=0,
        timed_out=False, raw_stdout="2 passed", raw_stderr="", test_cases=[],
    )


def test_repair_attempt_records_before_after_diff():
    repair_response = json.dumps({
        "file_path": "src/sample.py",
        "new_content": "def foo():\n    return 2\n",
        "explanation": "Fixed return value",
    })

    loop = RepairLoop(
        llm_client=FakeLLMClient([repair_response]),
        test_runner=FakeTestRunner([make_failing_result(), make_passing_result()]),
        file_reader=FakeFileReader({"src/sample.py": "def foo():\n    return 1\n"}),
        file_editor=FakeFileEditor(),
        max_attempts=3,
    )

    outcome = loop.run()

    assert outcome.success is True
    assert len(outcome.attempts) == 1
    diff = outcome.attempts[0].diff

    assert diff is not None
    assert diff.file_path == "src/sample.py"
    assert diff.before == "def foo():\n    return 1\n"
    assert diff.after == "def foo():\n    return 2\n"


def test_outcome_to_dict_includes_diff():
    repair_response = json.dumps({
        "file_path": "src/sample.py",
        "new_content": "def foo():\n    return 2\n",
        "explanation": "Fixed return value",
    })

    loop = RepairLoop(
        llm_client=FakeLLMClient([repair_response]),
        test_runner=FakeTestRunner([make_failing_result(), make_passing_result()]),
        file_reader=FakeFileReader({"src/sample.py": "def foo():\n    return 1\n"}),
        file_editor=FakeFileEditor(),
        max_attempts=3,
    )

    outcome = loop.run()
    data = outcome.to_dict()

    assert data["attempts"][0]["diff"]["before"] == "def foo():\n    return 1\n"
    assert data["attempts"][0]["diff"]["after"] == "def foo():\n    return 2\n"