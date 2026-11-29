from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

from patchpilot.planning.plan import Plan, PlanStep


VALID_TASK_STATUSES = {"planning", "in_progress", "completed", "failed"}


@dataclass
class ExecutionRecord:
    """A single recorded action taken while working on a plan step."""
    step_index: int
    action: str              # e.g. tool name, or "llm_call", "plan_revision"
    detail: str               # human-readable summary of what happened
    success: bool
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "step_index": self.step_index,
            "action": self.action,
            "detail": self.detail,
            "success": self.success,
            "timestamp": self.timestamp,
        }


class TaskState:
    """
    Wraps a Plan with live progress tracking: which step is active,
    overall task status, and a full execution history. This is the
    object the agent reads/writes as it works through a task.
    """

    def __init__(self, task_description: str, plan: Plan, task_id: str | None = None):
        if not task_description or not task_description.strip():
            raise ValueError("task_description must not be empty")

        if not isinstance(plan, Plan) or not plan.steps:
            raise ValueError("TaskState requires a valid Plan with at least one step")

        self.task_id = task_id or str(uuid4())
        self.task_description = task_description
        self.plan = plan
        self.status = "planning"
        self.current_step_index = 0
        self.history: list[ExecutionRecord] = []

    def _get_step(self, step_index: int) -> PlanStep:
        if step_index < 0 or step_index >= len(self.plan.steps):
            raise IndexError(f"step_index {step_index} is out of range")
        return self.plan.steps[step_index]

    def start(self) -> None:
        """Transitions the task from 'planning' to 'in_progress'."""
        if self.status != "planning":
            raise ValueError(f"Cannot start task from status '{self.status}'")
        self.status = "in_progress"
        self.plan.steps[0].status = "in_progress"

    def record_action(self, step_index: int, action: str, detail: str, success: bool) -> None:
        """Appends an ExecutionRecord without changing step/task status."""
        self._get_step(step_index)  # validates index
        self.history.append(
            ExecutionRecord(
                step_index=step_index,
                action=action,
                detail=detail,
                success=success,
            )
        )

    def complete_step(self, step_index: int) -> None:
        """
        Marks a step done and advances current_step_index. If it was the
        last step, marks the whole task completed.
        """
        if self.status != "in_progress":
            raise ValueError(f"Cannot complete a step while task status is '{self.status}'")

        step = self._get_step(step_index)
        step.status = "done"

        if step_index == len(self.plan.steps) - 1:
            self.status = "completed"
        else:
            self.current_step_index = step_index + 1
            self.plan.steps[self.current_step_index].status = "in_progress"

    def fail_step(self, step_index: int, reason: str) -> None:
        """Marks a step failed, records why, and marks the whole task failed."""
        if self.status != "in_progress":
            raise ValueError(f"Cannot fail a step while task status is '{self.status}'")

        step = self._get_step(step_index)
        step.status = "failed"
        self.status = "failed"
        self.record_action(step_index, "step_failed", reason, success=False)

    def revise_remaining_plan(self, new_steps: list[str]) -> None:
        """
        Replaces all steps from current_step_index onward with new_steps,
        preserving already-completed steps untouched. Used when the agent
        needs to adapt its plan mid-task (e.g. after an unexpected failure).
        """
        if self.status != "in_progress":
            raise ValueError(f"Cannot revise plan while task status is '{self.status}'")

        if not new_steps:
            raise ValueError("new_steps must not be empty")

        completed_steps = self.plan.steps[:self.current_step_index]
        revised_steps = [
            PlanStep(index=completed_steps and len(completed_steps) + i or i, description=desc)
            for i, desc in enumerate(new_steps)
        ]

        # Re-index cleanly to avoid ambiguity from the inline conditional above.
        start_index = len(completed_steps)
        for offset, step in enumerate(revised_steps):
            step.index = start_index + offset

        self.plan.steps = completed_steps + revised_steps
        self.plan.steps[self.current_step_index].status = "in_progress"

        self.record_action(
            self.current_step_index,
            "plan_revision",
            f"Replaced remaining steps with: {new_steps}",
            success=True,
        )

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "task_description": self.task_description,
            "status": self.status,
            "current_step_index": self.current_step_index,
            "plan": self.plan.to_dict(),
            "history": [record.to_dict() for record in self.history],
        }