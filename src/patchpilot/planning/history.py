from patchpilot.planning.task_state import TaskState, ExecutionRecord


class ExecutionHistoryView:
    """
    Read-only query layer over a TaskState's execution history.
    Doesn't store anything itself — just slices/formats
    TaskState.history for different consumers (repair loop, dashboard, logs).
    """

    def __init__(self, task_state: TaskState):
        self.task_state = task_state

    def all_records(self) -> list[ExecutionRecord]:
        return list(self.task_state.history)

    def for_step(self, step_index: int) -> list[ExecutionRecord]:
        """All records tied to a specific plan step, in order."""
        return [r for r in self.task_state.history if r.step_index == step_index]

    def failures(self) -> list[ExecutionRecord]:
        """All records where success is False, across all steps."""
        return [r for r in self.task_state.history if not r.success]

    def last_failure(self) -> ExecutionRecord | None:
        """Most recent failed record, or None if there isn't one."""
        failures = self.failures()
        return failures[-1] if failures else None

    def successes(self) -> list[ExecutionRecord]:
        return [r for r in self.task_state.history if r.success]

    def action_counts(self) -> dict[str, int]:
        """How many times each distinct action type occurred, e.g. {'terminal': 3, 'echo': 1}."""
        counts: dict[str, int] = {}
        for record in self.task_state.history:
            counts[record.action] = counts.get(record.action, 0) + 1
        return counts

    def as_timeline(self) -> list[str]:
        """
        Human-readable one-line-per-record summary, in chronological order.
        Useful for logs or a dashboard's raw trace view.
        """
        lines = []
        for record in self.task_state.history:
            status_tag = "OK" if record.success else "FAILED"
            lines.append(
                f"[step {record.step_index}] {record.action} - {status_tag}: {record.detail}"
            )
        return lines

    def to_dict(self) -> dict:
        """Full exportable summary, e.g. for saving to disk or an API response."""
        return {
            "task_id": self.task_state.task_id,
            "total_records": len(self.task_state.history),
            "failure_count": len(self.failures()),
            "success_count": len(self.successes()),
            "action_counts": self.action_counts(),
            "records": [r.to_dict() for r in self.task_state.history],
        }