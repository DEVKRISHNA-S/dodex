import time

from fastapi.testclient import TestClient

from patchpilot.api.app import app, task_manager


client = TestClient(app)


def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_submit_task_returns_task_id(tmp_path, monkeypatch):
    # Prevent the real RepairLoop from spinning up (no real workspace/LLM calls
    # in this unit test); we verify just the API contract here.
    monkeypatch.setattr(
        task_manager,
        "_run_task",
        lambda record, *args, **kwargs: record.mark_completed({"success": True}),
    )

    response = client.post(
        "/tasks",
        json={
            "description": "fix the bug",
            "workspace_path": str(tmp_path),
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "task_id" in data
    assert data["status"] == "queued"


def test_get_task_status_not_found():
    response = client.get("/tasks/does-not-exist")

    assert response.status_code == 404


def test_get_task_status_returns_completed_result(tmp_path, monkeypatch):
    monkeypatch.setattr(
        task_manager,
        "_run_task",
        lambda record, *args, **kwargs: record.mark_completed({"success": True, "stop_reason": "all_tests_passed"}),
    )

    submit_response = client.post(
        "/tasks",
        json={"description": "fix it", "workspace_path": str(tmp_path)},
    )
    task_id = submit_response.json()["task_id"]

    # Since _run_task is monkeypatched to run synchronously via Thread.start(),
    # give the background thread a brief moment to complete.
    time.sleep(0.2)

    status_response = client.get(f"/tasks/{task_id}")

    assert status_response.status_code == 200
    data = status_response.json()
    assert data["status"] == "completed"
    assert data["result"]["success"] is True


def test_list_tasks_returns_all_submitted(tmp_path, monkeypatch):
    monkeypatch.setattr(
        task_manager,
        "_run_task",
        lambda record, *args, **kwargs: record.mark_completed({"success": True}),
    )

    client.post("/tasks", json={"description": "task A", "workspace_path": str(tmp_path)})
    client.post("/tasks", json={"description": "task B", "workspace_path": str(tmp_path)})

    time.sleep(0.2)

    response = client.get("/tasks")

    assert response.status_code == 200
    assert len(response.json()) >= 2


def test_submit_task_rejects_empty_description(tmp_path):
    response = client.post(
        "/tasks",
        json={"description": "", "workspace_path": str(tmp_path)},
    )

    assert response.status_code == 422  # pydantic validation error


def test_submit_task_rejects_invalid_max_attempts(tmp_path):
    response = client.post(
        "/tasks",
        json={
            "description": "fix it",
            "workspace_path": str(tmp_path),
            "max_attempts": 0,
        },
    )

    assert response.status_code == 422