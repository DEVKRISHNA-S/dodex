import threading
import traceback
from uuid import uuid4

from patchpilot.llm_client import LLMClient
from patchpilot.tools.terminal import Terminal
from patchpilot.tools.file_reader import FileReader
from patchpilot.tools.file_editor import FileEditor
from patchpilot.testing.test_runner import PytestRunner
from patchpilot.testing.repair_loop import RepairLoop
from patchpilot.planning.plan import Plan
from patchpilot.planning.task_state import TaskState
from patchpilot.planning.history import ExecutionHistoryView


class TaskRecord:
    """
    In-memory record of one API-submitted task's lifecycle, plus the
    underlying TaskState (plan + execution history) populated while
    RepairLoop runs.
    """

    def __init__(self, task_id: str, description: str):
        self.task_id = task_id
        self.description = description
        self.status = "queued"  # queued -> running -> completed | failed
        self.result: dict | None = None
        self.error: str | None = None
        self.task_state: TaskState | None = None
        self.lock = threading.Lock()

    def mark_running(self, task_state: TaskState):
        with self.lock:
            self.status = "running"
            self.task_state = task_state

    def mark_completed(self, result: dict):
        with self.lock:
            self.status = "completed"
            self.result = result

    def mark_failed(self, error: str):
        with self.lock:
            self.status = "failed"
            self.error = error

    def snapshot(self) -> dict:
        with self.lock:
            return {
                "task_id": self.task_id,
                "description": self.description,
                "status": self.status,
                "result": self.result,
                "error": self.error,
            }

    def trace(self) -> dict | None:
        """Returns the execution history view's summary, or None if not started yet."""
        with self.lock:
            if self.task_state is None:
                return None
            view = ExecutionHistoryView(self.task_state)
            return {
                "task_state": self.task_state.to_dict(),
                "history_summary": view.to_dict(),
                "timeline": view.as_timeline(),
            }


class TaskManager:
    """
    Owns the in-memory registry of all submitted tasks and runs each
    one's RepairLoop on a background thread so HTTP requests return
    immediately.
    """

    def __init__(self):
        self._tasks: dict[str, TaskRecord] = {}
        self._lock = threading.Lock()

    def submit(
        self,
        description: str,
        workspace_path: str,
        test_target: str | None = None,
        model_name: str | None = None,
        max_attempts: int = 3,
        provider: str = "groq",
    ) -> str:
        task_id = str(uuid4())
        record = TaskRecord(task_id=task_id, description=description)

        with self._lock:
            self._tasks[task_id] = record

        thread = threading.Thread(
            target=self._run_task,
            args=(record, workspace_path, test_target, model_name, max_attempts, provider),
            daemon=True,
        )
        thread.start()

        return task_id

    def _run_task(
        self,
        record: TaskRecord,
        workspace_path: str,
        test_target: str | None,
        model_name: str | None,
        max_attempts: int,
        provider: str,
    ):
        # A RepairLoop doesn't naturally produce multi-step plans the way
        # Planner (Milestone 5) does -- it's inherently a single-purpose
        # loop ("fix the failing tests"). So we synthesize a minimal
        # one-step Plan here just to give it a TaskState to record into.
        plan = Plan.from_dict({
            "goal": record.description,
            "steps": ["Diagnose and repair failing tests until they pass"],
        })
        task_state = TaskState(task_description=record.description, plan=plan)
        task_state.start()

        record.mark_running(task_state)

        try:
            terminal = Terminal(workspace_path)
            file_reader = FileReader(workspace_path)
            file_editor = FileEditor(workspace_path)
            test_runner = PytestRunner(terminal)
            llm_client = LLMClient(provider=provider, model=model_name)

            repair_loop = RepairLoop(
                llm_client=llm_client,
                test_runner=test_runner,
                file_reader=file_reader,
                file_editor=file_editor,
                max_attempts=max_attempts,
                test_target=test_target,
            )

            outcome = repair_loop.run(task_state=task_state)

            if outcome.success:
                task_state.complete_step(0)
            else:
                task_state.fail_step(0, outcome.stop_reason)

            record.mark_completed(outcome.to_dict())

        except Exception as exc:
            task_state.fail_step(0, str(exc))
            record.mark_failed(f"{exc}\n{traceback.format_exc()}")

    def get(self, task_id: str) -> TaskRecord | None:
        with self._lock:
            return self._tasks.get(task_id)

    def list_all(self) -> list[TaskRecord]:
        with self._lock:
            return list(self._tasks.values())