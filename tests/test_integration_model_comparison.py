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
from patchpilot.evaluation.model_comparison import ModelComparison
from patchpilot.evaluation.experiment_tracking import ExperimentTracker


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY"),
    reason="Requires GROQ_API_KEY to run real model comparison",
)
def test_real_model_comparison(tmp_path):
    def build_runner_for_model(model_name):
        def build_repair_loop(project_dir):
            terminal = Terminal(project_dir)
            file_reader = FileReader(project_dir)
            file_editor = FileEditor(project_dir)
            test_runner = PytestRunner(terminal)
            llm_client = LLMClient(model=model_name)

            return RepairLoop(
                llm_client=llm_client,
                test_runner=test_runner,
                file_reader=file_reader,
                file_editor=file_editor,
                max_attempts=3,
                test_target="tests",
            )

        def materialize_dir(task):
            # Namespace by model so each model's run gets its own clean directory.
            project_dir = tmp_path / model_name.replace("/", "_") / task.task_id
            project_dir.mkdir(parents=True, exist_ok=True)
            return project_dir

        return BenchmarkRunner(
            repair_loop_factory=build_repair_loop,
            materialize_dir_factory=materialize_dir,
        )

    comparison = ModelComparison(runner_factory=build_runner_for_model)
    tasks = default_benchmark_tasks()

    model_names = ["qwen/qwen3.8-27b", "openai/gpt-oss-120b"]
    results = comparison.run(model_names, tasks)
    tracker = ExperimentTracker(tmp_path / "experiments")
    for result in results:
        tracker.record(
            label=result.model_name,
            summary=result.summary,
            model_name=result.model_name,
        )

    table = comparison.to_comparison_table(results)

    print("\n\n=== MODEL COMPARISON ===")
    for row in table:
        print(
            f"{row['model']:<30} "
            f"success_rate={row['success_rate']:.0%}  "
            f"({row['successful_tasks']}/{row['total_tasks']})  "
            f"avg_attempts={row['average_attempts']:.2f}  "
            f"avg_duration={row['average_duration_seconds']:.2f}s"
        )

    best = comparison.best_by_success_rate(results)
    print(f"\nBest performer: {best.model_name}")
    print("=========================\n")

    # Soft assertion: at least one model should succeed on at least one task.
    assert any(r.summary.successful_tasks > 0 for r in results), (
        "Expected at least one model to fix at least one task, but all failed entirely."
    )