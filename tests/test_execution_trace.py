import time

from fastapi.testclient import TestClient

from patchpilot.api.app import app, task_manager
from patchpilot.testing.repair_loop import RepairOutcome
from patchpilot.testing.test_runner import RunResult


client = TestClient(app)


def make_passing_outcome():
    return RepairOutcome(
        success=True,
        attempts=[],
        final_result=RunResult(
            return_code=0, passed_count=1, failed_count=0, error_count=0,
            timed_out=False, raw_stdout="1 passed", raw_stderr="", test_cases=[],
        ),
        stop_reason="all_tests_passed",
    )


def test_trace_not_found_for_unknown_task():
    response = client.get("/tasks/does-not-exist/trace")

    assert response.status_code == 404


def test_trace_available_after_task_completes(tmp_path, monkeypatch):
    def fake_run_task(self, record, *args, **kwargs):
        from patchpilot.planning.plan import Plan
        from patchpilot.planning.task_state import TaskState

        plan = Plan.from_dict({"goal": record.description, "steps": ["Fix it"]})
        state = TaskState(task_description=record.description, plan=plan)
        state.start()
        record.mark_running(state)

        state.record_action(0, "test_run", "ran tests, found failure", success=True)
        state.record_action(0, "repair_attempt", "applied a fix", success=True)
        state.complete_step(0)

        record.mark_completed(make_passing_outcome().to_dict())

    monkeypatch.setattr(type(task_manager), "_run_task", fake_run_task)

    submit_response = client.post(
        "/tasks",
        json={"description": "fix the bug", "workspace_path": str(tmp_path)},
    )
    task_id = submit_response.json()["task_id"]

    time.sleep(0.2)

    trace_response = client.get(f"/tasks/{task_id}/trace")

    assert trace_response.status_code == 200
    data = trace_response.json()
    assert data["task_state"]["status"] == "completed"
    assert len(data["timeline"]) == 2
    assert "test_run" in data["timeline"][0]
    assert data["history_summary"]["success_count"] == 2


def test_trace_shows_in_progress_state_while_running(tmp_path, monkeypatch):
    def fake_run_task(self, record, *args, **kwargs):
        from patchpilot.planning.plan import Plan
        from patchpilot.planning.task_state import TaskState
        import time as time_module

        plan = Plan.from_dict({"goal": record.description, "steps": ["Fix it"]})
        state = TaskState(task_description=record.description, plan=plan)
        state.start()
        record.mark_running(state)

        state.record_action(0, "test_run", "first attempt", success=False)
        time_module.sleep(0.5)  # simulate still working
        state.complete_step(0)
        record.mark_completed(make_passing_outcome().to_dict())

    monkeypatch.setattr(type(task_manager), "_run_task", fake_run_task)

    submit_response = client.post(
        "/tasks",
        json={"description": "fix the bug", "workspace_path": str(tmp_path)},
    )
    task_id = submit_response.json()["task_id"]

    time.sleep(0.1)  # catch it mid-flight, before the 0.5s sleep finishes

    trace_response = client.get(f"/tasks/{task_id}/trace")

    assert trace_response.status_code == 200
    data = trace_response.json()
    assert data["task_state"]["status"] == "in_progress"
    assert len(data["timeline"]) >= 1