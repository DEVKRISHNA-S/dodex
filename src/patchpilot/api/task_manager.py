import threading
import traceback
from uuid import uuid4

from patchpilot.llm_client import LLMClient
from patchpilot.tools.terminal import Terminal
from patchpilot.tools.file_reader import FileReader
from patchpilot.tools.file_editor import FileEditor
from patchpilot.testing.test_runner import PytestRunner
from patchpilot.testing.repair_loop import RepairLoop


class TaskRecord:
    """
    In-memory record of one API-submitted task's lifecycle. Separate
    from TaskState (Milestone 5) because this tracks the API/HTTP-level
    lifecycle (queued -> running -> completed/failed), while TaskState
    tracks the agent's internal plan progress. A real system might merge
    these; keeping them distinct for now keeps the API layer simple and
    decoupled from planning internals.
    """

    def __init__(self, task_id: str, description: str):
        self.task_id = task_id
        self.description = description
        self.status = "queued"  # queued -> running -> completed | failed
        self.result: dict | None = None
        self.error: str | None = None
        self.lock = threading.Lock()

    def mark_running(self):
        with self.lock:
            self.status = "running"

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
                "status": self.status,
                "result": self.result,
                "error": self.error,
                "description": self.description,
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
    ) -> str:
        task_id = str(uuid4())
        record = TaskRecord(task_id=task_id, description=description)

        with self._lock:
            self._tasks[task_id] = record

        thread = threading.Thread(
            target=self._run_task,
            args=(record, workspace_path, test_target, model_name, max_attempts),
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
    ):
        record.mark_running()

        try:
            terminal = Terminal(workspace_path)
            file_reader = FileReader(workspace_path)
            file_editor = FileEditor(workspace_path)
            test_runner = PytestRunner(terminal)
            llm_client = LLMClient(model=model_name)

            repair_loop = RepairLoop(
                llm_client=llm_client,
                test_runner=test_runner,
                file_reader=file_reader,
                file_editor=file_editor,
                max_attempts=max_attempts,
                test_target=test_target,
            )

            outcome = repair_loop.run()
            record.mark_completed(outcome.to_dict())

        except Exception as exc:
            record.mark_failed(f"{exc}\n{traceback.format_exc()}")

    def get(self, task_id: str) -> TaskRecord | None:
        with self._lock:
            return self._tasks.get(task_id)

    def list_all(self) -> list[TaskRecord]:
        with self._lock:
            return list(self._tasks.values())