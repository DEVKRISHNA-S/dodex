import os
import time

import pytest
from fastapi.testclient import TestClient

from patchpilot.api.app import app
from patchpilot.evaluation.benchmark import default_benchmark_tasks, BenchmarkDataset


client = TestClient(app)


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY"),
    reason="Requires GROQ_API_KEY to run real end-to-end API test",
)
def test_real_task_submission_fixes_bug_end_to_end(tmp_path):
    # Materialize one real benchmark task onto disk.
    task = default_benchmark_tasks()[0]  # wrong_operator_001
    project_dir = tmp_path / "project"
    BenchmarkDataset().materialize(task, project_dir)

    # Submit it via the real HTTP API.
    submit_response = client.post(
        "/tasks",
        json={
            "description": task.description,
            "workspace_path": str(project_dir),
            "test_target": "tests",
            "max_attempts": 3,
        },
    )

    assert submit_response.status_code == 200
    task_id = submit_response.json()["task_id"]
    assert submit_response.json()["status"] == "queued"

    # Poll for completion (real LLM + pytest calls take a few seconds).
    final_status = None
    for _ in range(30):  # up to ~30 seconds
        status_response = client.get(f"/tasks/{task_id}")
        assert status_response.status_code == 200
        data = status_response.json()

        if data["status"] in ("completed", "failed"):
            final_status = data
            break

        time.sleep(1)

    assert final_status is not None, "Task did not complete within the polling window"
    assert final_status["status"] == "completed", f"Task failed: {final_status.get('error')}"
    assert final_status["result"]["success"] is True

    # Confirm the actual file on disk was genuinely fixed.
    fixed_content = (project_dir / "sample.py").read_text(encoding="utf-8")
    assert "a - b" not in fixed_content