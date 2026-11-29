import pytest

from patchpilot.planning.plan import Plan
from patchpilot.planning.task_state import TaskState


def make_plan(steps=None):
    steps = steps or ["Find the bug", "Write a fix", "Run tests"]
    return Plan.from_dict({"goal": "Fix the bug", "steps": steps})


def test_task_state_initial_status_is_planning():
    state = TaskState("fix the bug", make_plan())

    assert state.status == "planning"
    assert state.current_step_index == 0
    assert state.history == []


def test_task_state_rejects_empty_description():
    with pytest.raises(ValueError):
        TaskState("", make_plan())


def test_task_state_rejects_plan_without_steps():
    empty_plan = Plan(goal="nothing", steps=[])
    with pytest.raises(ValueError):
        TaskState("do something", empty_plan)


def test_start_transitions_to_in_progress():
    state = TaskState("fix the bug", make_plan())
    state.start()

    assert state.status == "in_progress"
    assert state.plan.steps[0].status == "in_progress"


def test_start_twice_raises():
    state = TaskState("fix the bug", make_plan())
    state.start()

    with pytest.raises(ValueError):
        state.start()


def test_record_action_appends_history():
    state = TaskState("fix the bug", make_plan())
    state.start()
    state.record_action(0, "search_tool", "found bug at line 42", success=True)

    assert len(state.history) == 1
    assert state.history[0].action == "search_tool"
    assert state.history[0].success is True


def test_complete_step_advances_to_next_step():
    state = TaskState("fix the bug", make_plan())
    state.start()
    state.complete_step(0)

    assert state.plan.steps[0].status == "done"
    assert state.current_step_index == 1
    assert state.plan.steps[1].status == "in_progress"
    assert state.status == "in_progress"


def test_complete_last_step_marks_task_completed():
    state = TaskState("fix the bug", make_plan(["only step"]))
    state.start()
    state.complete_step(0)

    assert state.status == "completed"


def test_fail_step_marks_task_failed():
    state = TaskState("fix the bug", make_plan())
    state.start()
    state.fail_step(0, "tests kept failing")

    assert state.plan.steps[0].status == "failed"
    assert state.status == "failed"
    assert state.history[-1].action == "step_failed"
    assert state.history[-1].success is False


def test_cannot_complete_step_before_start():
    state = TaskState("fix the bug", make_plan())

    with pytest.raises(ValueError):
        state.complete_step(0)


def test_revise_remaining_plan_preserves_completed_steps():
    state = TaskState("fix the bug", make_plan(["Step A", "Step B", "Step C"]))
    state.start()
    state.complete_step(0)  # Step A done, Step B in_progress

    state.revise_remaining_plan(["New Step B", "New Step C"])

    descriptions = [s.description for s in state.plan.steps]
    assert descriptions == ["Step A", "New Step B", "New Step C"]
    assert state.plan.steps[0].status == "done"
    assert state.plan.steps[1].status == "in_progress"


def test_revise_remaining_plan_rejects_empty_steps():
    state = TaskState("fix the bug", make_plan())
    state.start()

    with pytest.raises(ValueError):
        state.revise_remaining_plan([])


def test_to_dict_shape():
    state = TaskState("fix the bug", make_plan(["only step"]))
    state.start()
    state.record_action(0, "tool_x", "did something", success=True)

    result = state.to_dict()

    assert result["status"] == "in_progress"
    assert "task_id" in result
    assert len(result["history"]) == 1
    assert result["plan"]["goal"] == "Fix the bug"