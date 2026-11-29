from pathlib import Path


class WorkspaceViolationError(PermissionError):
    """Raised when an operation attempts to access a path outside the workspace."""


class WorkspaceGuard:
    """
    Central authority for "is this path allowed?" Wraps a workspace root
    and validates any path before tools (FileReader, FileEditor, Terminal,
    GitTools) are allowed to touch it — closing the gap where each tool
    currently does its own ad-hoc path-resolution checks independently.
    """

    def __init__(self, workspace_root, extra_blocked_names=None):
        self.workspace_root = Path(workspace_root).resolve()

        if not self.workspace_root.is_dir():
            raise ValueError("Workspace root must be an existing directory")

        # Names that should never be writable/readable even inside the
        # workspace, e.g. the agent should not edit its own git internals
        # or environment secrets sitting in the project folder.
        self.blocked_names = {".git", ".env", ".venv"}
        if extra_blocked_names:
            self.blocked_names.update(extra_blocked_names)

    def resolve(self, relative_or_absolute_path) -> Path:
        """
        Resolves a path against the workspace root and validates it stays
        inside the workspace boundary. Raises WorkspaceViolationError if
        the resolved path escapes the workspace (via "..", symlinks,
        absolute paths pointing elsewhere, etc).
        """
        candidate = Path(relative_or_absolute_path)

        if candidate.is_absolute():
            target = candidate.resolve()
        else:
            target = (self.workspace_root / candidate).resolve()

        if not self._is_inside_workspace(target):
            raise WorkspaceViolationError(
                f"Path '{relative_or_absolute_path}' resolves outside the "
                f"workspace root ({self.workspace_root})"
            )

        if self._touches_blocked_name(target):
            raise WorkspaceViolationError(
                f"Path '{relative_or_absolute_path}' touches a protected "
                f"location (one of {sorted(self.blocked_names)})"
            )

        return target

    def _is_inside_workspace(self, target: Path) -> bool:
        try:
            return target.is_relative_to(self.workspace_root)
        except ValueError:
            return False

    def _touches_blocked_name(self, target: Path) -> bool:
        try:
            relative = target.relative_to(self.workspace_root)
        except ValueError:
            return True  # not inside workspace at all; treat as blocked

        return any(part in self.blocked_names for part in relative.parts)

    def is_safe(self, relative_or_absolute_path) -> bool:
        """Non-raising variant of resolve(), for callers that want a bool check."""
        try:
            self.resolve(relative_or_absolute_path)
            return True
        except WorkspaceViolationError:
            return False