import time
from dataclasses import dataclass, field

from patchpilot.evaluation.benchmark import BenchmarkTask
from patchpilot.testing.repair_loop import RepairLoop, RepairOutcome


@dataclass
class TaskResult:
    """The scored outcome of running RepairLoop against one BenchmarkTask."""
    task_id: str
    success: bool
    attempts_used: int
    duration_seconds: float
    stop_reason: str
    final_stdout: str = ""

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "success": self.success,
            "attempts_used": self.attempts_used,
            "duration_seconds": round(self.duration_seconds, 3),
            "stop_reason": self.stop_reason,
        }


@dataclass
class BenchmarkRunSummary:
    """Aggregate metrics across a full benchmark run."""
    results: list = field(default_factory=list)  # list[TaskResult]

    @property
    def total_tasks(self) -> int:
        return len(self.results)

    @property
    def successful_tasks(self) -> int:
        return sum(1 for r in self.results if r.success)

    @property
    def success_rate(self) -> float:
        if self.total_tasks == 0:
            return 0.0
        return self.successful_tasks / self.total_tasks

    @property
    def average_attempts(self) -> float:
        if not self.results:
            return 0.0
        return sum(r.attempts_used for r in self.results) / len(self.results)

    @property
    def average_duration_seconds(self) -> float:
        if not self.results:
            return 0.0
        return sum(r.duration_seconds for r in self.results) / len(self.results)

    def failed_task_ids(self) -> list[str]:
        return [r.task_id for r in self.results if not r.success]

    def to_dict(self) -> dict:
        return {
            "total_tasks": self.total_tasks,
            "successful_tasks": self.successful_tasks,
            "success_rate": round(self.success_rate, 4),
            "average_attempts": round(self.average_attempts, 2),
            "average_duration_seconds": round(self.average_duration_seconds, 3),
            "failed_task_ids": self.failed_task_ids(),
            "results": [r.to_dict() for r in self.results],
        }


class BenchmarkRunner:
    """
    Runs a RepairLoop (built fresh per task via repair_loop_factory) against
    each BenchmarkTask in a dataset, scoring each as a TaskResult.
    """

    def __init__(self, repair_loop_factory, materialize_dir_factory):
        """
        repair_loop_factory: callable(project_dir) -> RepairLoop, so each
            task gets a fresh RepairLoop wired to tools scoped at project_dir.
        materialize_dir_factory: callable(task: BenchmarkTask) -> Path,
            returns a fresh directory to materialize that task into
            (e.g. a tmp_path-based factory in tests, or a real scratch dir).
        """
        self.repair_loop_factory = repair_loop_factory
        self.materialize_dir_factory = materialize_dir_factory

    def run_task(self, task: BenchmarkTask) -> TaskResult:
        from patchpilot.evaluation.benchmark import BenchmarkDataset

        project_dir = self.materialize_dir_factory(task)
        BenchmarkDataset().materialize(task, project_dir)

        repair_loop = self.repair_loop_factory(project_dir)

        start_time = time.monotonic()
        outcome: RepairOutcome = repair_loop.run()
        duration = time.monotonic() - start_time

        final_stdout = outcome.final_result.raw_stdout if outcome.final_result else ""

        return TaskResult(
            task_id=task.task_id,
            success=outcome.success,
            attempts_used=len(outcome.attempts),
            duration_seconds=duration,
            stop_reason=outcome.stop_reason,
            final_stdout=final_stdout,
        )

    def run_dataset(self, tasks) -> BenchmarkRunSummary:
        results = [self.run_task(task) for task in tasks]
        return BenchmarkRunSummary(results=results)