import os
import shutil

import pytest

from patchpilot.llm_client import LLMClient
from patchpilot.tools.terminal import Terminal
from patchpilot.tools.file_reader import FileReader
from patchpilot.tools.file_editor import FileEditor
from patchpilot.testing.test_runner import PytestRunner
from patchpilot.testing.repair_loop import RepairLoop


BROKEN_SOURCE = """def add(a, b):
    return a - b
"""

TEST_SOURCE = """from sample import add


def test_add():
    assert add(2, 3) == 5
"""


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY"),
    reason="Requires GROQ_API_KEY to run real API integration test",
)
def test_real_repair_loop_fixes_broken_function(tmp_path):
    # Set up a tiny broken "project": one source file with a real bug,
    # one test that correctly exposes that bug.
    (tmp_path / "sample.py").write_text(BROKEN_SOURCE, encoding="utf-8")

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_sample.py").write_text(TEST_SOURCE, encoding="utf-8")

    # conftest.py so pytest can import sample.py from the tmp project root
    (tmp_path / "conftest.py").write_text(
        "import sys, os\n"
        "sys.path.insert(0, os.path.dirname(__file__))\n",
        encoding="utf-8",
    )

    terminal = Terminal(tmp_path)
    file_reader = FileReader(tmp_path)
    file_editor = FileEditor(tmp_path)
    test_runner = PytestRunner(terminal)
    llm_client = LLMClient()

    loop = RepairLoop(
        llm_client=llm_client,
        test_runner=test_runner,
        file_reader=file_reader,
        file_editor=file_editor,
        max_attempts=3,
        test_target="tests/test_sample.py",
    )

    outcome = loop.run()

    assert outcome.success is True, (
        f"Repair loop failed to fix the bug. "
        f"stop_reason={outcome.stop_reason}, "
        f"attempts={[a.explanation for a in outcome.attempts]}, "
        f"final_stdout={outcome.final_result.raw_stdout if outcome.final_result else 'N/A'}"
    )

    # Confirm the actual file on disk was genuinely changed.
    fixed_content = (tmp_path / "sample.py").read_text(encoding="utf-8")
    assert "a - b" not in fixed_content