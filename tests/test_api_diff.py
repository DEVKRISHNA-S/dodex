import time
import json

from fastapi.testclient import TestClient

from patchpilot.api.app import app, task_manager


client = TestClient(app)


def test_task_result_includes_diff_data(tmp_path, monkeypatch):
    def fake_run_task(self, record, *args, **kwargs):
        from patchpilot.testing.repair_loop import RepairOutcome, RepairAttempt, RepairDiff
        from patchpilot.testing.test_runner import RunResult
        from patchpilot.planning.plan import Plan
        from patchpilot.planning.task_state import TaskState

        plan = Plan.from_dict({"goal": record.description, "steps": ["Fix it"]})
        state = TaskState(task_description=record.description, plan=plan)
        state.start()
        record.mark_running(state)
        state.complete_step(0)

        passing_result = RunResult(
            return_code=0, passed_count=1, failed_count=0, error_count=0,
            timed_out=False, raw_stdout="1 passed", raw_stderr="", test_cases=[],
        )

        outcome = RepairOutcome(
            success=True,
            attempts=[
                RepairAttempt(
                    attempt_number=1,
                    target_file="sample.py",
                    explanation="Fixed the operator",
                    test_result=passing_result,
                    succeeded=True,
                    diff=RepairDiff(
                        file_path="sample.py",
                        before="def add(a, b):\n    return a - b\n",
                        after="def add(a, b):\n    return a + b\n",
                    ),
                )
            ],
            final_result=passing_result,
            stop_reason="all_tests_passed",
        )
        record.mark_completed(outcome.to_dict())

    monkeypatch.setattr(type(task_manager), "_run_task", fake_run_task)

    submit_response = client.post(
        "/tasks", json={"description": "fix it", "workspace_path": str(tmp_path)}
    )
    task_id = submit_response.json()["task_id"]
    time.sleep(0.2)

    status_response = client.get(f"/tasks/{task_id}")
    data = status_response.json()

    diff = data["result"]["attempts"][0]["diff"]
    assert diff["before"] == "def add(a, b):\n    return a - b\n"
    assert diff["after"] == "def add(a, b):\n    return a + b\n"


def test_dashboard_html_includes_diff_rendering_code():
    response = client.get("/")
    assert "renderDiffs" in response.text
    assert "BEFORE" in response.text
    assert "AFTER" in response.text