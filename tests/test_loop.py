import pytest

from patchpilot.agent.loop import AgentLoop, AgentLoopError
from patchpilot.tools.base import Tool, ToolResult
from patchpilot.tools.registry import ToolRegistry


class EchoTool(Tool):
    name = "echo"
    description = "Echoes back the given text"

    def get_schema(self):
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {"text": {"type": "string"}},
                "required": ["text"],
            },
        }

    def run(self, text):
        return ToolResult(success=True, output=text)


class FakeLLMClient:
    """
    Returns a scripted sequence of assistant messages, one per call,
    so we can simulate multi-step tool-calling conversations deterministically.
    """

    def __init__(self, responses, fail_times=0):
        self.responses = list(responses)
        self.call_count = 0
        self.fail_times = fail_times

    def complete(self, messages, tools):
        self.call_count += 1

        if self.fail_times > 0:
            self.fail_times -= 1
            raise ConnectionError("simulated transient failure")

        if not self.responses:
            raise RuntimeError("FakeLLMClient ran out of scripted responses")

        return self.responses.pop(0)


def test_loop_terminates_with_no_tool_calls():
    client = FakeLLMClient([
        {"role": "assistant", "content": "final answer", "tool_calls": None},
    ])
    registry = ToolRegistry()
    loop = AgentLoop(client, registry, max_steps=5, max_retries=0)

    result = loop.run([{"role": "user", "content": "hi"}])

    assert result["steps_used"] == 1
    assert result["final_message"]["content"] == "final answer"


def test_loop_executes_tool_call_then_terminates():
    client = FakeLLMClient([
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "echo", "arguments": '{"text": "hello"}'},
                }
            ],
        },
        {"role": "assistant", "content": "done", "tool_calls": None},
    ])
    registry = ToolRegistry()
    registry.register(EchoTool())
    loop = AgentLoop(client, registry, max_steps=5, max_retries=0)

    result = loop.run([{"role": "user", "content": "echo hello"}])

    assert result["steps_used"] == 2
    assert result["final_message"]["content"] == "done"
    # messages should contain: user, assistant(tool_call), tool(result), assistant(final)
    roles = [m["role"] for m in result["messages"]]
    assert roles == ["user", "assistant", "tool", "assistant"]


def test_loop_raises_on_max_steps_exceeded():
    always_calls_tool = {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "call_x",
                "type": "function",
                "function": {"name": "echo", "arguments": '{"text": "loop"}'},
            }
        ],
    }
    client = FakeLLMClient([always_calls_tool, always_calls_tool, always_calls_tool])
    registry = ToolRegistry()
    registry.register(EchoTool())
    loop = AgentLoop(client, registry, max_steps=3, max_retries=0)

    with pytest.raises(AgentLoopError, match="exceeded max_steps"):
        loop.run([{"role": "user", "content": "go forever"}])


def test_loop_retries_on_transient_failure_then_succeeds():
    client = FakeLLMClient(
        [{"role": "assistant", "content": "recovered", "tool_calls": None}],
        fail_times=2,
    )
    loop = AgentLoop(client, ToolRegistry(), max_steps=5, max_retries=3,
                      retry_backoff_seconds=0.01)

    result = loop.run([{"role": "user", "content": "hi"}])

    assert result["final_message"]["content"] == "recovered"
    assert client.call_count == 3  # 2 failures + 1 success


def test_loop_raises_after_exhausting_retries():
    client = FakeLLMClient([], fail_times=10)
    loop = AgentLoop(client, ToolRegistry(), max_steps=5, max_retries=2,
                      retry_backoff_seconds=0.01)

    with pytest.raises(AgentLoopError, match="failed after 3 attempts"):
        loop.run([{"role": "user", "content": "hi"}])


def test_invalid_max_steps_rejected():
    with pytest.raises(ValueError):
        AgentLoop(FakeLLMClient([]), ToolRegistry(), max_steps=0)


def test_invalid_max_retries_rejected():
    with pytest.raises(ValueError):
        AgentLoop(FakeLLMClient([]), ToolRegistry(), max_retries=-1)