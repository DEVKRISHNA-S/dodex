from fastapi.testclient import TestClient

from patchpilot.api.app import app


client = TestClient(app)


def test_dashboard_root_serves_html():
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "PatchPilot Dashboard" in response.text


def test_dashboard_references_tasks_endpoint():
    response = client.get("/")

    assert "fetch('/tasks')" in response.text


def test_static_files_mounted():
    response = client.get("/static/dashboard.html")

    assert response.status_code == 200
    assert "PatchPilot Dashboard" in response.text


def test_task_list_includes_description(tmp_path, monkeypatch):
    from patchpilot.api.app import task_manager

    monkeypatch.setattr(
        task_manager,
        "_run_task",
        lambda record, *args, **kwargs: record.mark_completed({"success": True}),
    )

    client.post(
        "/tasks",
        json={"description": "a very specific bug description", "workspace_path": str(tmp_path)},
    )

    import time
    time.sleep(0.2)

    response = client.get("/tasks")
    data = response.json()

    assert any(t["description"] == "a very specific bug description" for t in data)