import json

from patchpilot.tools.base import Tool, ToolResult
from patchpilot.tools.registry import ToolRegistry
from patchpilot.agent.tool_calling import parse_tool_calls, execute_tool_calls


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


def make_message(name="echo", arguments='{"text": "hello"}', call_id="call_1"):
    return {
        "tool_calls": [
            {
                "id": call_id,
                "type": "function",
                "function": {"name": name, "arguments": arguments},
            }
        ]
    }


def test_parse_tool_calls_basic():
    message = make_message()
    parsed = parse_tool_calls(message)

    assert len(parsed) == 1
    assert parsed[0]["name"] == "echo"
    assert parsed[0]["arguments"] == {"text": "hello"}
    assert parsed[0]["parse_error"] is None


def test_parse_tool_calls_no_tool_calls():
    assert parse_tool_calls({"content": "no tools here"}) == []


def test_parse_tool_calls_malformed_json():
    message = make_message(arguments="{not valid json")
    parsed = parse_tool_calls(message)

    assert parsed[0]["arguments"] == {}
    assert parsed[0]["parse_error"] is not None


def test_execute_tool_calls_success():
    registry = ToolRegistry()
    registry.register(EchoTool())

    parsed = parse_tool_calls(make_message())
    results = execute_tool_calls(parsed, registry)

    assert len(results) == 1
    result = results[0]
    assert result["role"] == "tool"
    assert result["tool_call_id"] == "call_1"

    content = json.loads(result["content"])
    assert content["success"] is True
    assert content["output"] == "hello"


def test_execute_tool_calls_unknown_tool():
    registry = ToolRegistry()
    parsed = parse_tool_calls(make_message(name="does_not_exist"))

    results = execute_tool_calls(parsed, registry)
    content = json.loads(results[0]["content"])

    assert content["success"] is False
    assert "not registered" in content["error"]


def test_execute_tool_calls_bad_json_reported_not_raised():
    registry = ToolRegistry()
    registry.register(EchoTool())

    parsed = parse_tool_calls(make_message(arguments="{bad"))
    results = execute_tool_calls(parsed, registry)
    content = json.loads(results[0]["content"])

    assert content["success"] is False
    assert "Invalid JSON" in content["error"]