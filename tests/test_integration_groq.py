import os
import pytest

from patchpilot.agent.loop import AgentLoop
from patchpilot.tools.base import Tool, ToolResult
from patchpilot.tools.registry import ToolRegistry
from patchpilot.llm_client import LLMClient  # adjust to your actual Week-1 client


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
        return ToolResult(success=True, output=f"echoed: {text}")


@pytest.mark.integration
@pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY"),
    reason="Requires GROQ_API_KEY to run real API integration test",
)
def test_real_groq_tool_call_round_trip():
    client = LLMClient()  # uses your real Week-1 wrapper
    registry = ToolRegistry()
    registry.register(EchoTool())

    loop = AgentLoop(client, registry, max_steps=5, max_retries=1)

    result = loop.run([
        {
            "role": "user",
            "content": "Call the echo tool with text='hello world', then tell me what it returned.",
        }
    ])

    assert result["final_message"]["content"] is not None
    roles = [m["role"] for m in result["messages"]]
    assert "tool" in roles  # confirms a real tool call actually happened