from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class ApprovalRequest:
    """Describes one action awaiting approval."""
    action_type: str       # e.g. "file_write", "command_execute"
    description: str       # human-readable summary of what will happen
    details: dict          # action-specific info (file path, command, etc.)

    def to_dict(self) -> dict:
        return {
            "action_type": self.action_type,
            "description": self.description,
            "details": self.details,
        }


class ApprovalDenied(Exception):
    """Raised when an action is rejected by the approval gate."""


class ApprovalBackend(ABC):
    """Interface for how approval decisions are actually obtained."""

    @abstractmethod
    def request_approval(self, request: ApprovalRequest) -> bool:
        """Returns True if approved, False if denied."""
        raise NotImplementedError


class ConsoleApprovalBackend(ApprovalBackend):
    """Prompts a human via stdin/stdout. Simplest real implementation."""

    def request_approval(self, request: ApprovalRequest) -> bool:
        print("\n--- APPROVAL REQUIRED ---")
        print(f"Action: {request.action_type}")
        print(f"Description: {request.description}")
        for key, value in request.details.items():
            print(f"  {key}: {value}")
        print("-------------------------")

        answer = input("Approve this action? [y/N]: ").strip().lower()
        return answer == "y"


class AutoApproveBackend(ApprovalBackend):
    """Approves everything automatically. Useful for tests/CI/non-interactive runs."""

    def request_approval(self, request: ApprovalRequest) -> bool:
        return True


class AutoDenyBackend(ApprovalBackend):
    """Denies everything automatically. Useful for testing the denial path."""

    def request_approval(self, request: ApprovalRequest) -> bool:
        return False


class RecordingApprovalBackend(ApprovalBackend):
    """
    Wraps another backend and records every request/decision made,
    for audit trails and testing assertions.
    """

    def __init__(self, wrapped: ApprovalBackend):
        self.wrapped = wrapped
        self.history: list[tuple[ApprovalRequest, bool]] = []

    def request_approval(self, request: ApprovalRequest) -> bool:
        decision = self.wrapped.request_approval(request)
        self.history.append((request, decision))
        return decision


class ApprovalGate:
    """
    Central checkpoint actions pass through before executing. Wraps an
    ApprovalBackend and raises ApprovalDenied if the action is rejected,
    so callers can just do:

        approval_gate.require(request)
        # ... proceed with the action, confident it was approved

    instead of checking a bool everywhere.
    """

    def __init__(self, backend: ApprovalBackend, require_for: set[str] | None = None):
        """
        require_for: set of action_type strings that need approval.
        If None, ALL action types require approval (safest default).
        If an empty set, nothing requires approval (approval effectively off).
        """
        self.backend = backend
        self.require_for = require_for

    def _requires_approval(self, action_type: str) -> bool:
        if self.require_for is None:
            return True
        return action_type in self.require_for

    def require(self, request: ApprovalRequest) -> None:
        """Raises ApprovalDenied if the action is rejected. Returns None if approved."""
        if not self._requires_approval(request.action_type):
            return

        approved = self.backend.request_approval(request)

        if not approved:
            raise ApprovalDenied(
                f"Action '{request.action_type}' was denied: {request.description}"
            )

    def is_approved(self, request: ApprovalRequest) -> bool:
        """Non-raising variant of require()."""
        try:
            self.require(request)
            return True
        except ApprovalDenied:
            return False