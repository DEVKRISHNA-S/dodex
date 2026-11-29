import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(override=True)


class LLMClient:
    def __init__(self, model: str | None = None):
        api_key = os.getenv("GROQ_API_KEY")
        resolved_model = model or os.getenv("GROQ_MODEL")

        if not api_key:
            raise ValueError("GROQ_API_KEY is missing from .env")

        if not resolved_model:
            raise ValueError("GROQ_MODEL is missing from .env, and no model override was given")

        self.model = resolved_model 

        self.client = OpenAI(
            api_key=api_key,
            base_url="https://api.groq.com/openai/v1",
        )

    def generate(self, messages):
        """Kept for backward compatibility: returns just the text content."""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.2,
        )
        return response.choices[0].message.content

    def complete(self, messages: list[dict], tools: list[dict] | None = None) -> dict:
        """
        Used by AgentLoop. Sends messages (and optional tool schemas) to Groq
        and returns a plain dict shaped like:

        {
            "role": "assistant",
            "content": "..." or None,
            "tool_calls": [
                {
                    "id": "...",
                    "type": "function",
                    "function": {"name": "...", "arguments": "..."}
                },
                ...
            ] or None
        }

        This matches exactly what parse_tool_calls() in tool_calling.py expects.
        """
        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2,
        }

        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        response = self.client.chat.completions.create(**kwargs)
        message = response.choices[0].message

        tool_calls = None
        if message.tool_calls:
            tool_calls = [
                {
                    "id": tc.id,
                    "type": tc.type,
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in message.tool_calls
            ]

        return {
            "role": "assistant",
            "content": message.content,
            "tool_calls": tool_calls,
        }