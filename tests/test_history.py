from patchpilot.planning.plan import Plan
from patchpilot.planning.task_state import TaskState
from patchpilot.planning.history import ExecutionHistoryView


def make_state():
    plan = Plan.from_dict({"goal": "Fix the bug", "steps": ["Step A", "Step B"]})
    state = TaskState("fix the bug", plan)
    state.start()
    return state


def test_all_records_returns_full_history():
    state = make_state()
    state.record_action(0, "search_tool", "found it", success=True)
    state.record_action(0, "edit_tool", "patched it", success=True)

    view = ExecutionHistoryView(state)
    records = view.all_records()

    assert len(records) == 2
    assert records[0].action == "search_tool"


def test_for_step_filters_by_step_index():
    state = make_state()
    state.record_action(0, "search_tool", "found it", success=True)
    state.complete_step(0)
    state.record_action(1, "terminal", "ran tests", success=True)

    view = ExecutionHistoryView(state)

    assert len(view.for_step(0)) == 1
    assert len(view.for_step(1)) == 1
    assert view.for_step(0)[0].action == "search_tool"
    assert view.for_step(1)[0].action == "terminal"


def test_failures_and_successes_split_correctly():
    state = make_state()
    state.record_action(0, "search_tool", "found it", success=True)
    state.record_action(0, "edit_tool", "syntax error", success=False)

    view = ExecutionHistoryView(state)

    assert len(view.failures()) == 1
    assert len(view.successes()) == 1
    assert view.failures()[0].action == "edit_tool"


def test_last_failure_returns_most_recent():
    state = make_state()
    state.record_action(0, "edit_tool", "first failure", success=False)
    state.record_action(0, "edit_tool", "second failure", success=False)

    view = ExecutionHistoryView(state)
    last = view.last_failure()

    assert last.detail == "second failure"


def test_last_failure_returns_none_when_no_failures():
    state = make_state()
    state.record_action(0, "edit_tool", "all good", success=True)

    view = ExecutionHistoryView(state)
    assert view.last_failure() is None


def test_action_counts_tallies_correctly():
    state = make_state()
    state.record_action(0, "terminal", "ran once", success=True)
    state.record_action(0, "terminal", "ran twice", success=True)
    state.record_action(0, "search_tool", "searched", success=True)

    view = ExecutionHistoryView(state)
    counts = view.action_counts()

    assert counts == {"terminal": 2, "search_tool": 1}


def test_as_timeline_format():
    state = make_state()
    state.record_action(0, "search_tool", "found the bug", success=True)
    state.record_action(0, "edit_tool", "patch failed", success=False)

    view = ExecutionHistoryView(state)
    lines = view.as_timeline()

    assert lines[0] == "[step 0] search_tool - OK: found the bug"
    assert lines[1] == "[step 0] edit_tool - FAILED: patch failed"


def test_to_dict_summary_shape():
    state = make_state()
    state.record_action(0, "search_tool", "found it", success=True)
    state.record_action(0, "edit_tool", "broke it", success=False)

    view = ExecutionHistoryView(state)
    summary = view.to_dict()

    assert summary["total_records"] == 2
    assert summary["failure_count"] == 1
    assert summary["success_count"] == 1
    assert summary["action_counts"] == {"search_tool": 1, "edit_tool": 1}
    assert len(summary["records"]) == 2


def test_empty_history_returns_empty_views():
    state = make_state()
    view = ExecutionHistoryView(state)

    assert view.all_records() == []
    assert view.failures() == []
    assert view.last_failure() is None
    assert view.action_counts() == {}
    assert view.as_timeline() == []