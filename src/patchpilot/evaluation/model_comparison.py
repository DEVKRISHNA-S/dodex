from dataclasses import dataclass, field

from patchpilot.evaluation.metric import BenchmarkRunner, BenchmarkRunSummary


@dataclass
class ModelComparisonResult:
    """One model's full benchmark summary, tagged with which model produced it."""
    model_name: str
    summary: BenchmarkRunSummary

    def to_dict(self) -> dict:
        return {
            "model_name": self.model_name,
            **self.summary.to_dict(),
        }


class ModelComparison:
    """
    Runs the same benchmark dataset against multiple models (or any
    other configuration variants), producing comparable summaries.
    """

    def __init__(self, runner_factory):
        """
        runner_factory: callable(model_name: str) -> BenchmarkRunner,
            so each model gets its own fully-wired runner (its own
            LLMClient configured for that model, etc).
        """
        self.runner_factory = runner_factory

    def run(self, model_names: list[str], tasks) -> list[ModelComparisonResult]:
        """
        Runs the full task list against each model in turn, in the order
        given. Returns one ModelComparisonResult per model.
        """
        if not model_names:
            raise ValueError("model_names must not be empty")

        results = []
        for model_name in model_names:
            runner = self.runner_factory(model_name)
            summary = runner.run_dataset(tasks)
            results.append(ModelComparisonResult(model_name=model_name, summary=summary))

        return results

    def best_by_success_rate(self, results: list[ModelComparisonResult]) -> ModelComparisonResult:
        """Returns the result with the highest success rate. Ties broken by lower average_attempts."""
        if not results:
            raise ValueError("results must not be empty")

        return max(
            results,
            key=lambda r: (r.summary.success_rate, -r.summary.average_attempts),
        )

    def to_comparison_table(self, results: list[ModelComparisonResult]) -> list[dict]:
        """
        A flat list of dicts, one row per model, suitable for printing
        as a table or exporting to CSV/JSON for a report.
        """
        return [
            {
                "model": r.model_name,
                "success_rate": round(r.summary.success_rate, 4),
                "successful_tasks": r.summary.successful_tasks,
                "total_tasks": r.summary.total_tasks,
                "average_attempts": round(r.summary.average_attempts, 2),
                "average_duration_seconds": round(r.summary.average_duration_seconds, 3),
            }
            for r in results
        ]