# PatchPilot

An autonomous coding agent that understands a codebase, diagnoses failing tests, generates a fix using an LLM, applies it inside a sandboxed environment, verifies the fix by re-running tests, and reports the result through a web API and dashboard.

## What it does

Give PatchPilot a project with a failing test. It will:

1. Run the test suite and parse the failure
2. Classify what kind of failure it is (assertion mismatch, structural error, etc.)
3. Ask an LLM (via Groq) to generate a fix, scoped to the relevant file
4. Apply the fix inside a sandboxed workspace (path isolation, optional Docker container, resource limits, command allowlisting)
5. Re-run the tests to verify
6. Repeat (bounded by a retry limit) if the fix didn't work
7. Report the outcome — including a before/after diff and a full execution trace — through a REST API and a live dashboard

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌───────────────┐
│  FastAPI     │────▶│  TaskManager │────▶│  RepairLoop   │
│  (api/)      │     │ (background  │     │ (testing/)    │
│              │◀────│   thread)    │◀────│               │
└──────┬───────┘     └──────────────┘     └───────┬───────┘
       │                                           │
       ▼                                           ▼
┌─────────────┐                          ┌───────────────────┐
│  Dashboard   │                          │  PytestRunner      │
│ (static html)│                          │  ErrorParser        │
└─────────────┘                          │  FailureAnalyzer    │
                                          └─────────┬───────────┘
                                                    │
                                                    ▼
                                          ┌───────────────────┐
                                          │  LLMClient (Groq)  │
                                          └─────────┬───────────┘
                                                    │
                                                    ▼
                                    ┌───────────────────────────────┐
                                    │  Security Layer                │
                                    │  WorkspaceGuard · CommandPolicy │
                                    │  DockerTerminal · ApprovalGate  │
                                    └───────────────────────────────┘
```

### Module map

| Package | Responsibility |
|---|---|
| `tools/` | `FileReader`, `FileEditor`, `Terminal`, `DockerTerminal`, `GitTools` — sandboxed, allowlisted primitives |
| `security/` | `WorkspaceGuard` (path boundary), `CommandPolicy` (dangerous flags), `ApprovalGate` (human-in-the-loop) |
| `agent/` | `AgentLoop` — generic tool-calling loop for an LLM (schema conversion, tool-call parsing/execution, retries) |
| `codebase/` | Repository scanning, file filtering, tree-sitter parsing, symbol extraction, keyword-based context selection |
| `planning/` | `Plan`, `TaskState` (status/step tracking), `ExecutionHistoryView` |
| `testing/` | `PytestRunner`, `ErrorParser`, `FailureAnalyzer`, **`RepairLoop`** (the core repair cycle) |
| `evaluation/` | `BenchmarkDataset`, `BenchmarkRunner`, `ModelComparison`, `PipelineFailureAnalyzer`, `ExperimentTracker` |
| `api/` | FastAPI app, `TaskManager` (background execution), dashboard (static HTML/JS) |

## Setup

```bash
uv sync
```

Create a `.env` file:
```
GROQ_API_KEY=your_key_here
GROQ_MODEL=qwen/qwen3.8-27b
```

(Optional) Build the Docker sandbox image, for isolated command execution:
```bash
docker build -t patchpilot-sandbox -f docker/patchpilot-sandbox/Dockerfile docker/patchpilot-sandbox
```

## Running the API + dashboard

```bash
uv run uvicorn patchpilot.api.app:app --reload
```

- Dashboard: http://127.0.0.1:8000/
- API docs (Swagger): http://127.0.0.1:8000/docs

### Submit a repair task

```bash
curl -X POST http://127.0.0.1:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{
        "description": "fix the failing test",
        "workspace_path": "C:/path/to/your/project",
        "test_target": "tests"
      }'
```

Response:
```json
{"task_id": "...", "status": "queued"}
```

Poll for status:
```bash
curl http://127.0.0.1:8000/tasks/{task_id}
```

Get the full execution trace:
```bash
curl http://127.0.0.1:8000/tasks/{task_id}/trace
```

Or just open the dashboard and watch it live.

## Running the test suite

```bash
# Fast unit tests only (no API calls, no Docker)
uv run pytest -m "not integration and not docker"

# Include real Groq API tests (requires GROQ_API_KEY)
uv run pytest -m integration

# Include Docker sandbox tests (requires Docker running + image built)
uv run pytest -m docker

# Everything
uv run pytest
```

## Evaluation

PatchPilot includes a small benchmark suite of hand-authored bug-fix tasks (wrong operator, off-by-one, wrong comparison, missing edge-case handling), a runner that scores success rate / attempts / duration, and a model comparison tool.

```bash
uv run pytest tests/test_integration_benchmark.py -v -m integration -s
uv run pytest tests/test_integration_model_comparison.py -v -m integration -s
```

**Current results** (4-task benchmark, single attempt average):

| Model | Success rate | Avg attempts | Avg duration |
|---|---|---|---|
| `qwen/qwen3.8-27b` | 100% | 1.25 | 3.29s |
| `openai/gpt-oss-120b` | 100% | 1.00 | 3.22s |

## Security model

PatchPilot is designed to be safe to point at a real (non-disposable) codebase:

- **Workspace isolation** — all file/command operations are confined to the given workspace root; `.git`, `.env`, `.venv` are explicitly protected even inside it.
- **Command allowlisting** — only a small, fixed set of commands (pytest, uv, git read-only ops) can run at all.
- **Command policy** — even allowed commands are checked for dangerous flags (`-c`, `--output`, path traversal patterns) before execution.
- **Docker sandbox (optional)** — commands can run inside a container with no network access, a mounted-only filesystem view, and enforced memory/CPU limits.
- **Approval gate (optional)** — file writes can require explicit human approval (console prompt by default) before being applied.

## Known limitations

- The benchmark dataset currently has 4 tasks, all single-function, easy-to-medium difficulty. It has not been stress-tested against multi-file or ambiguous bugs.
- `ExperimentTracker` has been verified for correctness but not yet used with a permanent storage location for long-term trend tracking.
- `ContextSelector` (codebase understanding) uses keyword/whole-word overlap, not semantic search — it won't connect a task description like "fix the login bug" to a function named `check_credentials` unless the words literally overlap.
- Tree-sitter parsing/symbol extraction currently supports Python only.

## License

(add your license here)