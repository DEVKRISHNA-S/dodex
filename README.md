# PatchPilot

An autonomous coding agent that understands a codebase, diagnoses failing tests, generates a fix using an LLM, applies it inside a sandboxed environment, verifies the fix by re-running tests, and reports the result — through a REST API, a live dashboard, **or a direct interactive CLI session in your own terminal, against your own local or cloud model.**

## Two ways to use it

### 1. Interactive CLI (`patchpilot chat`)

The primary way to use PatchPilot day-to-day: open a conversational session directly in any project directory, powered by a local model (Ollama), or a cloud API (Groq, OpenAI).

```bash
patchpilot chat --dir /path/to/your/project --provider ollama --model qwen2.5:3b-instruct
```

```
============================================================
  ____         ____
 /. . \       / . .\
/ .-~-.\ \_/ /.-~-. \
\ '._.'.\(_)/.'._.' /
 \. ..-. |=| .-.. ./
  \  `-' |=| `-'  /
   \____/|=|\____/
    /.-..|=|..-.\
   /.`-'./^\.`-'.\
   \____/   \____/
               PatchPilot — your coding agent
============================================================
  workspace : /path/to/your/project
  provider  : ollama
  model     : qwen2.5:3b-instruct
============================================================
Type a task, or /help for commands.

patchpilot> there's a bug in sample.py, can you find and fix it
...
patchpilot> now run the tests to confirm
...
patchpilot> what did you change?
```

Multi-turn, stateful — the agent remembers earlier turns in the same session. Commands: `/help`, `/tools`, `/history`, `/clear`, `/exit`.

Providers:
```bash
patchpilot chat --dir . --provider ollama --model llama3          # local, no API key
patchpilot chat --dir . --provider groq --model qwen/qwen3.8-27b  # cloud
patchpilot chat --dir . --provider openai --model gpt-4o-mini --api-key sk-...
```

### 2. One-shot fix (`patchpilot fix`)

For CI pipelines or scripted use — point it at a directory, it diagnoses and fixes failing tests, prints a summary, exits with a status code.

```bash
patchpilot fix --dir . --provider groq --model qwen/qwen3.8-27b
```

### 3. API + Dashboard

For programmatic or remote use — submit tasks over HTTP, watch progress live in a browser.

```bash
uv run uvicorn patchpilot.api.app:app --reload
```
- Dashboard: http://127.0.0.1:8000/
- API docs: http://127.0.0.1:8000/docs

```bash
curl -X POST http://127.0.0.1:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{"description": "fix the failing test", "workspace_path": "/path/to/project", "test_target": "tests"}'
```

## Architecture

```
                        ┌─────────────────────┐
                        │     LLMClient        │
                        │ (groq / ollama /     │
                        │  openai — one class)  │
                        └──────────┬───────────┘
                                   │
          ┌────────────────────────┼────────────────────────┐
          ▼                        ▼                        ▼
┌──────────────────┐   ┌──────────────────────┐   ┌──────────────────┐
│  patchpilot chat  │   │   patchpilot fix      │   │  FastAPI + Dash  │
│  (AgentLoop,       │   │   (RepairLoop,        │   │  (TaskManager,    │
│   multi-turn)      │   │    single-shot)       │   │   background      │
│                    │   │                       │   │   threads)        │
└─────────┬──────────┘   └───────────┬───────────┘   └─────────┬─────────┘
          │                          │                          │
          └──────────────────────────┼──────────────────────────┘
                                     ▼
                     ┌───────────────────────────────┐
                     │        Security Layer           │
                     │  WorkspaceGuard · CommandPolicy  │
                     │  DockerTerminal · ApprovalGate   │
                     └───────────────┬───────────────┘
                                     ▼
                     ┌───────────────────────────────┐
                     │   FileReader · FileEditor        │
                     │   Terminal · GitTools             │
                     │   PytestRunner · ErrorParser       │
                     └───────────────────────────────┘
```

### Module map

| Package | Responsibility |
|---|---|
| `cli/` | `patchpilot chat` — ASCII banner, multi-turn `ChatSession`, `AgentLoop`-driven REPL |
| `tools/` | `FileReader`, `FileEditor`, `Terminal`, `DockerTerminal`, `GitTools` — sandboxed, allowlisted primitives |
| `security/` | `WorkspaceGuard` (path boundary), `CommandPolicy` (dangerous flags), `ApprovalGate` (human-in-the-loop) |
| `agent/` | `AgentLoop` — generic tool-calling loop (schema conversion, tool-call parsing/execution, retries) |
| `codebase/` | Repository scanning, file filtering, tree-sitter parsing, symbol extraction, context selection |
| `planning/` | `Plan`, `TaskState` (status/step tracking), `ExecutionHistoryView` |
| `testing/` | `PytestRunner`, `ErrorParser`, `FailureAnalyzer`, **`RepairLoop`** (core single-shot repair cycle) |
| `evaluation/` | `BenchmarkDataset`, `BenchmarkRunner`, `ModelComparison`, `PipelineFailureAnalyzer`, `ExperimentTracker` |
| `api/` | FastAPI app, `TaskManager` (background execution), dashboard (static HTML/JS) |

## Setup

```bash
uv sync
```

`.env` (for cloud providers):
```
GROQ_API_KEY=your_key_here
GROQ_MODEL=qwen/qwen3.8-27b
```

For local models, install [Ollama](https://ollama.com) and pull a model:
```bash
ollama pull llama3
```

(Optional) Docker sandbox for isolated command execution:
```bash
docker build -t patchpilot-sandbox -f docker/patchpilot-sandbox/Dockerfile docker/patchpilot-sandbox
```

## Running the test suite

```bash
uv run pytest -m "not integration and not docker"   # fast unit tests
uv run pytest -m integration                        # real Groq API calls
uv run pytest -m docker                              # real Docker sandbox
uv run pytest                                        # everything
```

## Evaluation

A benchmark suite of hand-authored bug-fix tasks (wrong operator, off-by-one, wrong comparison, missing edge-case handling), scored on success rate, attempts, and duration, with multi-model comparison support.

| Model | Success rate | Avg attempts | Avg duration |
|---|---|---|---|
| `qwen/qwen3.8-27b` | 100% | 1.25 | 3.29s |
| `openai/gpt-oss-120b` | 100% | 1.00 | 3.22s |

## Security model

- **Workspace isolation** — all file/command operations confined to the given root; `.git`, `.env`, `.venv` protected even inside it
- **Command allowlisting** — only pytest, uv, and read-only git operations can run at all
- **Command policy** — allowed commands still checked for dangerous flags (`-c`, `--output`, path traversal)
- **Docker sandbox (optional)** — no network access, mounted-only filesystem, enforced memory/CPU limits
- **Approval gate (optional)** — file writes can require explicit human approval before being applied

## Known limitations

- Benchmark dataset currently covers 4 single-function, easy-to-medium tasks — not yet stress-tested on multi-file or ambiguous bugs
- Small local models (e.g. 3B parameter) may not reliably follow the tool-calling prompt format and can produce confident-sounding answers without actually invoking tools — verify with `/history` in chat mode
- `ExperimentTracker` verified for correctness but not yet used with a permanent storage path for long-term trend tracking
- Anthropic (Claude API) provider is stubbed, not implemented — different request/response shape than the OpenAI-compatible APIs
- `ContextSelector` uses keyword/whole-word overlap, not semantic search
- Tree-sitter parsing/symbol extraction currently supports Python only

