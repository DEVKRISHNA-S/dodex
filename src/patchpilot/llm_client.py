import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(override=True)


PROVIDER_DEFAULTS = {
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "api_key_env": "GROQ_API_KEY",
        "model_env": "GROQ_MODEL",
        "requires_api_key": True,
    },
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "api_key_env": "OLLAMA_API_KEY",   # unused by Ollama, but SDK requires *something*
        "model_env": "OLLAMA_MODEL",
        "requires_api_key": False,
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "api_key_env": "OPENAI_API_KEY",
        "model_env": "OPENAI_MODEL",
        "requires_api_key": True,
    },
}


class LLMClient:
    """
    Provider-agnostic LLM client. Supports any OpenAI-compatible API
    (Groq, Ollama, OpenAI) via base_url switching. Anthropic is not yet
    wired (different request/response shape) -- see AnthropicNotSupported.
    """

    def __init__(
        self,
        provider: str = "groq",
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
    ):
        provider = provider.lower()

        if provider == "anthropic":
            raise NotImplementedError(
                "Anthropic support is not implemented yet. Use provider='groq', "
                "'ollama', or 'openai' for now."
            )

        if provider not in PROVIDER_DEFAULTS:
            raise ValueError(
                f"Unknown provider '{provider}'. Supported: {list(PROVIDER_DEFAULTS)}"
            )

        defaults = PROVIDER_DEFAULTS[provider]

        resolved_base_url = base_url or defaults["base_url"]
        resolved_model = model or os.getenv(defaults["model_env"])
        resolved_api_key = api_key or os.getenv(defaults["api_key_env"])

        if not resolved_model:
            raise ValueError(
                f"No model specified and {defaults['model_env']} is not set in .env. "
                f"Pass model=... or set {defaults['model_env']}."
            )

        if defaults["requires_api_key"] and not resolved_api_key:
            raise ValueError(
                f"No API key specified and {defaults['api_key_env']} is not set in .env. "
                f"Pass api_key=... or set {defaults['api_key_env']}."
            )

        # Ollama's OpenAI-compatible endpoint ignores the key but the SDK
        # requires a non-empty string.
        if not resolved_api_key:
            resolved_api_key = "not-needed"

        self.provider = provider
        self.model = resolved_model
        self.client = OpenAI(api_key=resolved_api_key, base_url=resolved_base_url)

    def generate(self, messages):
        """Returns just the text content. Kept for simple use cases."""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.2,
        )
        return response.choices[0].message.content

    def complete(self, messages: list[dict], tools: list[dict] | None = None) -> dict:
        """
        Used by AgentLoop/RepairLoop. Returns a plain dict:
        {"role": "assistant", "content": ..., "tool_calls": [...] or None}
        """
        messages = [
            {k: v for k, v in m.items() if not (k == "tool_calls" and not v)}
            for m in messages
        ]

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