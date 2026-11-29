from collections import Counter
from dataclasses import dataclass, field

from patchpilot.evaluation.metric import BenchmarkRunSummary, TaskResult


@dataclass
class PipelineFailureCategory:
    """One bucket of similar pipeline-level failures, with examples."""
    stop_reason: str
    count: int
    task_ids: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "stop_reason": self.stop_reason,
            "count": self.count,
            "task_ids": self.task_ids,
        }


@dataclass
class PipelineFailureReport:
    """
    Aggregated view of why a benchmark run's failed tasks failed, at the
    pipeline level (stop_reason), not the test-assertion level.
    """
    total_failures: int
    categories: list = field(default_factory=list)  # list[PipelineFailureCategory]

    def most_common_reason(self) -> str | None:
        if not self.categories:
            return None
        return max(self.categories, key=lambda c: c.count).stop_reason

    def to_dict(self) -> dict:
        return {
            "total_failures": self.total_failures,
            "categories": [c.to_dict() for c in self.categories],
            "most_common_reason": self.most_common_reason(),
        }


class PipelineFailureAnalyzer:
    """
    Takes a BenchmarkRunSummary and groups its failed TaskResults by
    stop_reason, to answer: "when the agent failed, why did it fail,
    and how often does each failure mode occur?"
    """

    # Human-readable guidance per stop_reason, so the report is actionable,
    # not just a tally.
    REASON_GUIDANCE = {
        "max_attempts_exhausted": (
            "The agent kept trying but never converged on a correct fix. "
            "Consider: is max_attempts too low, or is the model struggling "
            "with this bug category specifically?"
        ),
        "unparseable_failure": (
            "Test output couldn't be parsed into a structured failure. "
            "Check ErrorParser against this task's actual pytest output format."
        ),
        "repair_generation_failed": (
            "The LLM's response couldn't be parsed/applied (bad JSON, "
            "missing fields, or an approval denial). Check prompt reliability "
            "or approval configuration."
        ),
    }

    def analyze(self, summary: BenchmarkRunSummary) -> PipelineFailureReport:
        failed_results = [r for r in summary.results if not r.success]

        if not failed_results:
            return PipelineFailureReport(total_failures=0, categories=[])

        grouped: dict[str, list[TaskResult]] = {}
        for result in failed_results:
            # Normalize: repair_generation_failed has a dynamic suffix
            # (": <exception message>"), so bucket by prefix for grouping.
            normalized_reason = self._normalize_reason(result.stop_reason)
            grouped.setdefault(normalized_reason, []).append(result)

        categories = [
            PipelineFailureCategory(
                stop_reason=reason,
                count=len(results),
                task_ids=[r.task_id for r in results],
            )
            for reason, results in grouped.items()
        ]

        categories.sort(key=lambda c: c.count, reverse=True)

        return PipelineFailureReport(
            total_failures=len(failed_results),
            categories=categories,
        )

    def _normalize_reason(self, stop_reason: str) -> str:
        """Strips dynamic suffixes so 'repair_generation_failed: X' and
        'repair_generation_failed: Y' group together."""
        return stop_reason.split(":", 1)[0].strip()

    def guidance_for(self, stop_reason: str) -> str:
        normalized = self._normalize_reason(stop_reason)
        return self.REASON_GUIDANCE.get(
            normalized,
            "No specific guidance available for this failure mode yet.",
        )