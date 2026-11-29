import os

import pytest

from patchpilot.llm_client import LLMClient
from patchpilot.tools.terminal import Terminal
from patchpilot.tools.file_reader import FileReader
from patchpilot.tools.file_editor import FileEditor
from patchpilot.testing.test_runner import PytestRunner
from patchpilot.testing.repair_loop import RepairLoop
from patchpilot.evaluation.benchmark import default_benchmark_tasks
from patchpilot.evaluation.metric import BenchmarkRunner


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY"),
    reason="Requires GROQ_API_KEY to run real benchmark evaluation",
)
def test_real_benchmark_run_against_default_tasks(tmp_path):
    def build_repair_loop(project_dir):
        terminal = Terminal(project_dir)
        file_reader = FileReader(project_dir)
        file_editor = FileEditor(project_dir)
        test_runner = PytestRunner(terminal)
        llm_client = LLMClient()

        return RepairLoop(
            llm_client=llm_client,
            test_runner=test_runner,
            file_reader=file_reader,
            file_editor=file_editor,
            max_attempts=3,
            test_target="tests",
        )

    def materialize_dir(task):
        project_dir = tmp_path / task.task_id
        project_dir.mkdir(parents=True, exist_ok=True)
        return project_dir

    runner = BenchmarkRunner(
        repair_loop_factory=build_repair_loop,
        materialize_dir_factory=materialize_dir,
    )

    tasks = default_benchmark_tasks()
    summary = runner.run_dataset(tasks)

    # Print a readable report so you can see real numbers in the test output.
    print("\n\n=== BENCHMARK RESULTS ===")
    print(f"Total tasks:       {summary.total_tasks}")
    print(f"Successful:        {summary.successful_tasks}")
    print(f"Success rate:      {summary.success_rate:.0%}")
    print(f"Avg attempts:      {summary.average_attempts:.2f}")
    print(f"Avg duration (s):  {summary.average_duration_seconds:.2f}")
    if summary.failed_task_ids():
        print(f"Failed tasks:      {summary.failed_task_ids()}")
    print("=========================\n")

    # A soft assertion: at least some tasks should succeed. We don't
    # require 100% here since model behavior can vary run to run --
    # that variability is itself useful information, not a bug.
    assert summary.success_rate > 0, (
        f"Expected at least some tasks to succeed, but got 0/{summary.total_tasks}. "
        f"Failed tasks: {summary.failed_task_ids()}"
    )