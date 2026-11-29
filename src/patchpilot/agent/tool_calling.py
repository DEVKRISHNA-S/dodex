import json

from patchpilot.tools.base import ToolResult
from patchpilot.tools.registry import ToolRegistry


def parse_tool_calls(message: dict) -> list[dict]:
    """
    Extract tool calls from a Groq/OpenAI-style assistant message.

    Returns a list of dicts: [{"id": ..., "name": ..., "arguments": {...}}, ...]
    If a tool call's arguments can't be parsed as JSON, "arguments" is set
    to {} and "parse_error" holds the error string, so the caller can
    decide how to report it back to the model instead of crashing.
    """
    raw_calls = message.get("tool_calls") or []
    parsed = []

    for call in raw_calls:
        function = call.get("function", {})
        name = function.get("name")
        raw_arguments = function.get("arguments", "{}")

        entry = {
            "id": call.get("id"),
            "name": name,
            "arguments": {},
            "parse_error": None,
        }

        try:
            entry["arguments"] = json.loads(raw_arguments)
        except json.JSONDecodeError as exc:
            entry["parse_error"] = f"Invalid JSON arguments: {exc}"

        parsed.append(entry)

    return parsed


def execute_tool_calls(tool_calls: list[dict], registry: ToolRegistry) -> list[dict]:
    """
    Run each parsed tool call against the registry and format the results
    as tool-result messages ready to append back into the conversation
    (role="tool", tool_call_id=..., content=...).
    """
    results = []

    for call in tool_calls:
        call_id = call["id"]
        name = call["name"]

        if call["parse_error"]:
            tool_result = ToolResult(success=False, error=call["parse_error"])
        elif not name:
            tool_result = ToolResult(success=False, error="Tool call missing a name")
        else:
            tool_result = registry.invoke(name, **call["arguments"])

        results.append({
            "role": "tool",
            "tool_call_id": call_id,
            "name": name,
            "content": json.dumps(tool_result.to_dict()),
        })

    return results