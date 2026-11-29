import time

from patchpilot.agent.schema import build_groq_tools
from patchpilot.agent.tool_calling import parse_tool_calls, execute_tool_calls
from patchpilot.tools.registry import ToolRegistry


class AgentLoopError(Exception):
    """Raised when the loop cannot continue (e.g. max steps exceeded)."""


class AgentLoop:
    """
    Drives the request -> tool_calls -> tool_results -> request cycle
    against a Groq-style chat completion client.

    The llm_client passed in must expose:
        llm_client.complete(messages: list[dict], tools: list[dict]) -> dict

    where the returned dict is the assistant message, e.g.:
        {"role": "assistant", "content": "...", "tool_calls": [...] or None}
    """

    def __init__(
        self,
        llm_client,
        registry: ToolRegistry,
        max_steps: int = 15,
        max_retries: int = 3,
        retry_backoff_seconds: float = 2.0,
    ):
        self.llm_client = llm_client
        self.registry = registry
        self.max_steps = max_steps
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds

        if max_steps <= 0:
            raise ValueError("max_steps must be greater than zero")
        if max_retries < 0:
            raise ValueError("max_retries must be zero or greater")

    def _call_llm_with_retry(self, messages: list[dict], tools: list[dict]) -> dict:
        """
        Calls the LLM client, retrying on transient failures with backoff.
        Raises AgentLoopError if all retries are exhausted.
        """
        last_error = None

        for attempt in range(self.max_retries + 1):
            try:
                return self.llm_client.complete(messages=messages, tools=tools)
            except Exception as exc:
                last_error = exc
                if attempt < self.max_retries:
                    time.sleep(self.retry_backoff_seconds * (attempt + 1))

        raise AgentLoopError(
            f"LLM call failed after {self.max_retries + 1} attempts: {last_error}"
        )

    def run(self, messages: list[dict]) -> dict:
        """
        Runs the agent loop until the model responds without tool calls,
        or until max_steps is reached.

        Returns a dict:
        {
            "final_message": {...},   # the last assistant message (no tool_calls)
            "messages": [...],        # full conversation history including tool turns
            "steps_used": int,
        }
        """
        conversation = list(messages)
        tools = build_groq_tools(self.registry)

        for step in range(1, self.max_steps + 1):
            assistant_message = self._call_llm_with_retry(conversation, tools)
            conversation.append(assistant_message)

            tool_calls = parse_tool_calls(assistant_message)

            # Termination: no tool calls means the model gave a final answer.
            if not tool_calls:
                return {
                    "final_message": assistant_message,
                    "messages": conversation,
                    "steps_used": step,
                }

            tool_results = execute_tool_calls(tool_calls, self.registry)
            conversation.extend(tool_results)

        # Max steps exceeded without a final answer.
        raise AgentLoopError(
            f"Agent loop exceeded max_steps={self.max_steps} without a final response"
        )