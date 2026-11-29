import json

import pytest

from patchpilot.planning.planner import Planner, PlanGenerationError


class FakeLLMClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.call_count = 0

    def complete(self, messages, tools=None):
        self.call_count += 1
        if not self.responses:
            raise RuntimeError("FakeLLMClient ran out of scripted responses")
        content = self.responses.pop(0)
        return {"role": "assistant", "content": content, "tool_calls": None}


def test_generate_plan_parses_clean_json():
    plan_json = json.dumps({
        "goal": "Fix the search bug",
        "steps": ["Find the bug", "Write a fix", "Run tests"],
    })
    client = FakeLLMClient([plan_json])
    planner = Planner(client)

    plan = planner.generate_plan("fix the search bug")

    assert plan.goal == "Fix the search bug"
    assert len(plan.steps) == 3
    assert client.call_count == 1


def test_generate_plan_handles_markdown_fenced_json():
    plan_json = (
        "Here is the plan:\n```json\n"
        + json.dumps({"goal": "Fix it", "steps": ["Step one", "Step two"]})
        + "\n```"
    )
    client = FakeLLMClient([plan_json])
    planner = Planner(client)

    plan = planner.generate_plan("fix it")

    assert plan.goal == "Fix it"
    assert len(plan.steps) == 2


def test_generate_plan_retries_on_invalid_json_then_succeeds():
    valid_json = json.dumps({"goal": "Fix it", "steps": ["Step one"]})
    client = FakeLLMClient(["not valid json at all", valid_json])
    planner = Planner(client, max_retries=2)

    plan = planner.generate_plan("fix it")

    assert plan.goal == "Fix it"
    assert client.call_count == 2


def test_generate_plan_raises_after_exhausting_retries():
    client = FakeLLMClient(["garbage", "still garbage", "more garbage"])
    planner = Planner(client, max_retries=2)

    with pytest.raises(PlanGenerationError):
        planner.generate_plan("fix it")

    assert client.call_count == 3  # 1 initial + 2 retries


def test_generate_plan_rejects_empty_steps_and_retries():
    bad_json = json.dumps({"goal": "Fix it", "steps": []})
    good_json = json.dumps({"goal": "Fix it", "steps": ["Step one"]})
    client = FakeLLMClient([bad_json, good_json])
    planner = Planner(client, max_retries=1)

    plan = planner.generate_plan("fix it")

    assert len(plan.steps) == 1
    assert client.call_count == 2


def test_invalid_max_retries_rejected():
    with pytest.raises(ValueError):
        Planner(FakeLLMClient([]), max_retries=-1)