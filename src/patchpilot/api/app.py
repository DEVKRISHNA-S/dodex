from fastapi import FastAPI, HTTPException

from patchpilot.api.models import TaskSubmitRequest, TaskSubmitResponse, TaskStatusResponse
from patchpilot.api.task_manager import TaskManager
from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="PatchPilot API", version="0.1.0")
task_manager = TaskManager()

STATIC_DIR = Path(__file__).parent / "static"

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/")
def dashboard():
    return FileResponse(STATIC_DIR / "dashboard.html")
@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/tasks", response_model=TaskSubmitResponse)
def submit_task(request: TaskSubmitRequest):
    task_id = task_manager.submit(
        description=request.description,
        workspace_path=request.workspace_path,
        test_target=request.test_target,
        model_name=request.model_name,
        max_attempts=request.max_attempts,
        provider=request.provider,
    )
    return TaskSubmitResponse(task_id=task_id, status="queued")


@app.get("/tasks/{task_id}", response_model=TaskStatusResponse)
def get_task_status(task_id: str):
    record = task_manager.get(task_id)

    if record is None:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")

    snapshot = record.snapshot()

    return TaskStatusResponse(
        task_id=snapshot["task_id"],
        status=snapshot["status"],
        result=snapshot["result"],
        error=snapshot["error"],
    )


@app.get("/tasks")
def list_tasks():
    return [record.snapshot() for record in task_manager.list_all()]


@app.get("/tasks/{task_id}/trace")
def get_task_trace(task_id: str):
    record = task_manager.get(task_id)

    if record is None:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found")

    trace = record.trace()

    if trace is None:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' has no execution history yet")

    return trace