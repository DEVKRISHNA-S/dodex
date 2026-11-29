import pytest

from patchpilot.planning.plan import Plan, PlanStep


def test_plan_from_dict_with_string_steps():
    data = {
        "goal": "Fix the search bug",
        "steps": ["Find the bug", "Write a fix", "Run tests"],
    }
    plan = Plan.from_dict(data)

    assert plan.goal == "Fix the search bug"
    assert len(plan.steps) == 3
    assert plan.steps[0].description == "Find the bug"
    assert plan.steps[0].index == 0
    assert plan.steps[0].status == "pending"


def test_plan_from_dict_with_dict_steps():
    data = {
        "goal": "Fix the bug",
        "steps": [{"description": "Find the bug"}, {"description": "Fix it"}],
    }
    plan = Plan.from_dict(data)

    assert len(plan.steps) == 2
    assert plan.steps[1].description == "Fix it"


def test_plan_from_dict_missing_goal_raises():
    with pytest.raises(ValueError):
        Plan.from_dict({"steps": ["a step"]})


def test_plan_from_dict_empty_steps_raises():
    with pytest.raises(ValueError):
        Plan.from_dict({"goal": "do something", "steps": []})


def test_plan_from_dict_invalid_step_type_raises():
    with pytest.raises(ValueError):
        Plan.from_dict({"goal": "do something", "steps": [123]})


def test_plan_to_dict_round_trip():
    plan = Plan.from_dict({"goal": "Fix it", "steps": ["Step one", "Step two"]})
    result = plan.to_dict()

    assert result["goal"] == "Fix it"
    assert result["steps"][0]["description"] == "Step one"
    assert result["steps"][0]["status"] == "pending"