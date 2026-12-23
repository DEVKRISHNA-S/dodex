from pydantic import BaseModel, Field


class TaskSubmitRequest(BaseModel):
    """What a client sends to start a new repair task."""
    description: str = Field(..., min_length=1, description="What needs to be fixed")
    workspace_path: str = Field(..., min_length=1, description="Absolute path to the project to repair")
    test_target: str | None = Field(default=None, description="Specific test file/node id to run, or None for all tests")
    model_name: str | None = Field(default=None, description="Override which LLM model to use, or None for default")
    max_attempts: int = Field(default=3, ge=1, le=10)
    provider: str = Field(default="groq", description="groq, ollama or openai")


class TaskSubmitResponse(BaseModel):
    task_id: str
    status: str


class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    current_step_index: int | None = None
    plan: dict | None = None
    history: list = []
    result: dict | None = None
    error: str | None = None