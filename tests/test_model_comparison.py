import pytest

from patchpilot.evaluation.benchmark import BenchmarkTask
from patchpilot.evaluation.metric import BenchmarkRunner, TaskResult, BenchmarkRunSummary
from patchpilot.evaluation.model_comparison import ModelComparison, ModelComparisonResult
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


def make_run_result():
    return RunResult(
        return_code=0, passed_count=1, failed_count=0, error_count=0,
        timed_out=False, raw_stdout="1 passed", raw_stderr="", test_cases=[],
    )


class FakeRepairLoop:
    def __init__(self, outcome):
        self.outcome = outcome

    def run(self):
        return self.outcome


def make_runner_with_fixed_success_rate(success: bool, attempts: int = 1):
    """Builds a BenchmarkRunner whose every task produces the same scripted outcome."""
    outcome = RepairOutcome(
        success=success,
        attempts=[object()] * attempts,
        final_result=make_run_result(),
        stop_reason="all_tests_passed" if success else "max_attempts_exhausted",
    )
    return BenchmarkRunner(
        repair_loop_factory=lambda project_dir: FakeRepairLoop(outcome),
        materialize_dir_factory=lambda task: __import__("pathlib").Path("/tmp") / task.task_id,
    )


def test_run_compares_multiple_models():
    runners = {
        "model_a": make_runner_with_fixed_success_rate(success=True, attempts=1),
        "model_b": make_runner_with_fixed_success_rate(success=False, attempts=3),
    }

    comparison = ModelComparison(runner_factory=lambda model_name: runners[model_name])
    tasks = [make_task("task_1")]

    results = comparison.run(["model_a", "model_b"], tasks)

    assert len(results) == 2
    assert results[0].model_name == "model_a"
    assert results[0].summary.success_rate == 1.0
    assert results[1].model_name == "model_b"
    assert results[1].summary.success_rate == 0.0


def test_run_rejects_empty_model_list():
    comparison = ModelComparison(runner_factory=lambda model_name: None)

    with pytest.raises(ValueError):
        comparison.run([], [make_task()])


def test_best_by_success_rate_picks_highest():
    runners = {
        "model_a": make_runner_with_fixed_success_rate(success=True, attempts=2),
        "model_b": make_runner_with_fixed_success_rate(success=False, attempts=1),
    }
    comparison = ModelComparison(runner_factory=lambda model_name: runners[model_name])
    results = comparison.run(["model_a", "model_b"], [make_task("task_1")])

    best = comparison.best_by_success_rate(results)
    assert best.model_name == "model_a"


def test_best_by_success_rate_breaks_ties_with_fewer_attempts():
    runners = {
        "model_a": make_runner_with_fixed_success_rate(success=True, attempts=3),
        "model_b": make_runner_with_fixed_success_rate(success=True, attempts=1),
    }
    comparison = ModelComparison(runner_factory=lambda model_name: runners[model_name])
    results = comparison.run(["model_a", "model_b"], [make_task("task_1")])

    best = comparison.best_by_success_rate(results)
    assert best.model_name == "model_b"  # same success rate, fewer attempts


def test_best_by_success_rate_rejects_empty_results():
    comparison = ModelComparison(runner_factory=lambda model_name: None)

    with pytest.raises(ValueError):
        comparison.best_by_success_rate([])


def test_to_comparison_table_shape():
    runners = {
        "model_a": make_runner_with_fixed_success_rate(success=True, attempts=1),
    }
    comparison = ModelComparison(runner_factory=lambda model_name: runners[model_name])
    results = comparison.run(["model_a"], [make_task("task_1")])

    table = comparison.to_comparison_table(results)

    assert len(table) == 1
    row = table[0]
    assert row["model"] == "model_a"
    assert row["success_rate"] == 1.0
    assert "average_duration_seconds" in row


def test_model_comparison_result_to_dict_shape():
    outcome_summary = BenchmarkRunSummary(results=[
        TaskResult(task_id="t1", success=True, attempts_used=1, duration_seconds=1.0, stop_reason="all_tests_passed")
    ])
    result = ModelComparisonResult(model_name="model_x", summary=outcome_summary)
    data = result.to_dict()

    assert data["model_name"] == "model_x"
    assert data["total_tasks"] == 1