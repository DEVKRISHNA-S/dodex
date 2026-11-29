import pytest

from patchpilot.security.approval import (
    ApprovalRequest,
    ApprovalGate,
    ApprovalDenied,
    AutoApproveBackend,
    AutoDenyBackend,
    RecordingApprovalBackend,
)


def make_request(action_type="file_write"):
    return ApprovalRequest(
        action_type=action_type,
        description="Overwrite sample.py with a bug fix",
        details={"file_path": "sample.py"},
    )


def test_auto_approve_backend_approves_everything():
    gate = ApprovalGate(AutoApproveBackend())
    gate.require(make_request())  # should not raise


def test_auto_deny_backend_denies_everything():
    gate = ApprovalGate(AutoDenyBackend())

    with pytest.raises(ApprovalDenied):
        gate.require(make_request())


def test_is_approved_returns_bool_without_raising():
    approve_gate = ApprovalGate(AutoApproveBackend())
    deny_gate = ApprovalGate(AutoDenyBackend())

    assert approve_gate.is_approved(make_request()) is True
    assert deny_gate.is_approved(make_request()) is False


def test_require_for_restricts_which_actions_need_approval():
    gate = ApprovalGate(AutoDenyBackend(), require_for={"command_execute"})

    # file_write is not in require_for, so it should pass even with a denying backend.
    gate.require(make_request(action_type="file_write"))  # should not raise

    # command_execute IS in require_for, so the denying backend should kick in.
    with pytest.raises(ApprovalDenied):
        gate.require(make_request(action_type="command_execute"))


def test_require_for_none_means_everything_needs_approval():
    gate = ApprovalGate(AutoDenyBackend(), require_for=None)

    with pytest.raises(ApprovalDenied):
        gate.require(make_request(action_type="anything_at_all"))


def test_require_for_empty_set_means_nothing_needs_approval():
    gate = ApprovalGate(AutoDenyBackend(), require_for=set())

    gate.require(make_request(action_type="file_write"))  # should not raise despite denying backend


def test_recording_backend_tracks_history():
    recorder = RecordingApprovalBackend(AutoApproveBackend())
    gate = ApprovalGate(recorder)

    request = make_request()
    gate.require(request)

    assert len(recorder.history) == 1
    recorded_request, decision = recorder.history[0]
    assert recorded_request is request
    assert decision is True


def test_recording_backend_tracks_denials_too():
    recorder = RecordingApprovalBackend(AutoDenyBackend())
    gate = ApprovalGate(recorder)

    with pytest.raises(ApprovalDenied):
        gate.require(make_request())

    assert len(recorder.history) == 1
    assert recorder.history[0][1] is False


def test_approval_request_to_dict_shape():
    request = make_request()
    data = request.to_dict()

    assert data["action_type"] == "file_write"
    assert data["details"]["file_path"] == "sample.py"