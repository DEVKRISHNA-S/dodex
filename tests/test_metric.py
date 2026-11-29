from dataclasses import dataclass

from patchpilot.evaluation.benchmark import BenchmarkTask
from patchpilot.evaluation.metric import BenchmarkRunner, TaskResult, BenchmarkRunSummary
from patchpilot.testing.repair_loop import RepairOutcome
from patchpilot.testing.test_runner import RunResult


def make_task(task_id="task_1"):
    return BenchmarkTask(
        task_id=task_id,
        description="A test task",
        source_file_name="sample.py",
        broken_source="def foo():\n    return 1\n",
        test_file_name="test_sample.py",
        test_source="from sample import foo\n\ndef test_foo():\n    assert foo() == 2\n",
        reference_fixed_source="def foo():\n    return 2\n",
    )


class FakeRepairLoop:
    """Scripted RepairLoop stand-in: returns a pre-built RepairOutcome."""

    def __init__(self, outcome: RepairOutcome):
        self.outcome = outcome

    def run(self):
        return self.outcome


def make_passing_run_result():
    return RunResult(
        return_code=0, passed_count=1, failed_count=0, error_count=0,
        timed_out=False, raw_stdout="1 passed", raw_stderr="", test_cases=[],
    )


def test_run_task_scores_success_correctly(tmp_path):
    outcome = RepairOutcome(
        success=True,
        attempts=[object()],  # one attempt made
        final_result=make_passing_run_result(),
        stop_reason="all_tests_passed",
    )

    runner = BenchmarkRunner(
        repair_loop_factory=lambda project_dir: FakeRepairLoop(outcome),
        materialize_dir_factory=lambda task: tmp_path / task.task_id,
    )

    result = runner.run_task(make_task())

    assert result.success is True
    assert result.attempts_used == 1
    assert result.stop_reason == "all_tests_passed"
    assert result.duration_seconds >= 0


def test_run_task_scores_failure_correctly(tmp_path):
    outcome = RepairOutcome(
        success=False,
        attempts=[object(), object(), object()],
        final_result=make_passing_run_result(),
        stop_reason="max_attempts_exhausted",
    )

    runner = BenchmarkRunner(
        repair_loop_factory=lambda project_dir: FakeRepairLoop(outcome),
        materialize_dir_factory=lambda task: tmp_path / task.task_id,
    )

    result = runner.run_task(make_task())

    assert result.success is False
    assert result.attempts_used == 3
    assert result.stop_reason == "max_attempts_exhausted"


def test_run_dataset_aggregates_multiple_results(tmp_path):
    success_outcome = RepairOutcome(
        success=True, attempts=[object()],
        final_result=make_passing_run_result(), stop_reason="all_tests_passed",
    )
    failure_outcome = RepairOutcome(
        success=False, attempts=[object(), object()],
        final_result=make_passing_run_result(), stop_reason="max_attempts_exhausted",
    )

    outcomes = {"task_1": success_outcome, "task_2": failure_outcome}

    def factory(project_dir):
        # project_dir path includes the task_id since materialize_dir_factory uses it
        task_id = project_dir.name
        return FakeRepairLoop(outcomes[task_id])

    runner = BenchmarkRunner(
        repair_loop_factory=factory,
        materialize_dir_factory=lambda task: tmp_path / task.task_id,
    )

    tasks = [make_task("task_1"), make_task("task_2")]
    summary = runner.run_dataset(tasks)

    assert summary.total_tasks == 2
    assert summary.successful_tasks == 1
    assert summary.success_rate == 0.5
    assert summary.average_attempts == 1.5
    assert summary.failed_task_ids() == ["task_2"]


def test_summary_handles_empty_results():
    summary = BenchmarkRunSummary(results=[])

    assert summary.total_tasks == 0
    assert summary.success_rate == 0.0
    assert summary.average_attempts == 0.0
    assert summary.failed_task_ids() == []


def test_task_result_to_dict_shape():
    result = TaskResult(
        task_id="task_1", success=True, attempts_used=2,
        duration_seconds=1.23456, stop_reason="all_tests_passed",
    )
    data = result.to_dict()

    assert data["task_id"] == "task_1"
    assert data["success"] is True
    assert data["duration_seconds"] == 1.235  # rounded


def test_summary_to_dict_shape(tmp_path):
    outcome = RepairOutcome(
        success=True, attempts=[], final_result=make_passing_run_result(),
        stop_reason="all_tests_passed",
    )
    runner = BenchmarkRunner(
        repair_loop_factory=lambda project_dir: FakeRepairLoop(outcome),
        materialize_dir_factory=lambda task: tmp_path / task.task_id,
    )
    summary = runner.run_dataset([make_task("task_1")])
    data = summary.to_dict()

    assert data["total_tasks"] == 1
    assert data["success_rate"] == 1.0
    assert "results" in data