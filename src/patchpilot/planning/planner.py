import json
import re

from patchpilot.planning.plan import Plan


PLANNING_SYSTEM_PROMPT = """You are a software engineering planning assistant.
Given a task, produce a short, concrete, ordered plan to accomplish it.

Respond with ONLY a JSON object in this exact shape, no other text:

{
  "goal": "<one sentence restating the task>",
  "steps": ["<step 1>", "<step 2>", ...]
}

Rules:
- 3 to 8 steps. Prefer fewer, concrete steps over many vague ones.
- Each step must be a concrete action (e.g. "Locate the function handling X",
  "Write a failing test reproducing the bug", "Run the test suite").
- Do not include explanations outside the JSON.
"""


class PlanGenerationError(Exception):
    """Raised when the LLM response cannot be turned into a valid Plan."""


class Planner:
    """
    Uses an LLM client to turn a task description into a structured Plan.
    """

    def __init__(self, llm_client, max_retries: int = 2):
        self.llm_client = llm_client
        self.max_retries = max_retries

        if max_retries < 0:
            raise ValueError("max_retries must be zero or greater")

    def _extract_json(self, raw_text: str) -> dict:
        """
        Models sometimes wrap JSON in markdown fences or add stray text.
        This pulls out the first {...} block and parses it.
        """
        if raw_text is None:
            raise PlanGenerationError("LLM returned empty content")

        match = re.search(r"\{.*\}", raw_text, re.DOTALL)
        if not match:
            raise PlanGenerationError(f"No JSON object found in response: {raw_text!r}")

        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise PlanGenerationError(f"Invalid JSON in response: {exc}")

    def generate_plan(self, task_description: str) -> Plan:
        """
        Calls the LLM to generate a plan, retrying on parse/validation
        failure up to max_retries times before giving up.
        """
        messages = [
            {"role": "system", "content": PLANNING_SYSTEM_PROMPT},
            {"role": "user", "content": task_description},
        ]

        last_error = None

        for attempt in range(self.max_retries + 1):
            response = self.llm_client.complete(messages=messages, tools=None)
            content = response.get("content")

            try:
                data = self._extract_json(content)
                return Plan.from_dict(data)
            except (PlanGenerationError, ValueError) as exc:
                last_error = exc
                messages.append({"role": "assistant", "content": content or ""})
                messages.append({
                    "role": "user",
                    "content": (
                        f"That response was invalid: {exc}. "
                        "Respond again with ONLY the valid JSON object, nothing else."
                    ),
                })

        raise PlanGenerationError(
            f"Failed to generate a valid plan after {self.max_retries + 1} attempts: {last_error}"
        )