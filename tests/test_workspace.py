import pytest

from patchpilot.security.workspace import WorkspaceGuard, WorkspaceViolationError


def test_resolve_allows_path_inside_workspace(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("print(1)", encoding="utf-8")

    guard = WorkspaceGuard(tmp_path)
    resolved = guard.resolve("src/main.py")

    assert resolved == (tmp_path / "src" / "main.py").resolve()


def test_resolve_rejects_directory_traversal(tmp_path):
    guard = WorkspaceGuard(tmp_path)

    with pytest.raises(WorkspaceViolationError):
        guard.resolve("../outside.py")


def test_resolve_rejects_absolute_path_outside_workspace(tmp_path, tmp_path_factory):
    other_dir = tmp_path_factory.mktemp("elsewhere")
    outside_file = other_dir / "secret.py"
    outside_file.write_text("x = 1", encoding="utf-8")

    guard = WorkspaceGuard(tmp_path)

    with pytest.raises(WorkspaceViolationError):
        guard.resolve(str(outside_file))


def test_resolve_allows_absolute_path_inside_workspace(tmp_path):
    inside_file = tmp_path / "main.py"
    inside_file.write_text("x = 1", encoding="utf-8")

    guard = WorkspaceGuard(tmp_path)
    resolved = guard.resolve(str(inside_file))

    assert resolved == inside_file.resolve()


def test_resolve_blocks_dot_git(tmp_path):
    (tmp_path / ".git").mkdir()

    guard = WorkspaceGuard(tmp_path)

    with pytest.raises(WorkspaceViolationError):
        guard.resolve(".git/config")


def test_resolve_blocks_dot_env(tmp_path):
    guard = WorkspaceGuard(tmp_path)

    with pytest.raises(WorkspaceViolationError):
        guard.resolve(".env")


def test_resolve_allows_custom_blocked_names(tmp_path):
    guard = WorkspaceGuard(tmp_path, extra_blocked_names={"secrets"})

    with pytest.raises(WorkspaceViolationError):
        guard.resolve("secrets/api_key.txt")


def test_is_safe_returns_bool_without_raising(tmp_path):
    guard = WorkspaceGuard(tmp_path)

    assert guard.is_safe("main.py") is True
    assert guard.is_safe("../outside.py") is False


def test_rejects_nonexistent_workspace_root(tmp_path):
    with pytest.raises(ValueError):
        WorkspaceGuard(tmp_path / "does_not_exist")


def test_nested_traversal_inside_subdirectory_rejected(tmp_path):
    (tmp_path / "src").mkdir()
    guard = WorkspaceGuard(tmp_path)

    with pytest.raises(WorkspaceViolationError):
        guard.resolve("src/../../outside.py")