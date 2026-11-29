import pytest

from patchpilot.security.command_policy import CommandPolicy, CommandPolicyViolation


def test_allows_clean_pytest_command():
    policy = CommandPolicy()
    policy.validate(["pytest", "-v", "tests/test_sample.py"])  # should not raise


def test_allows_clean_git_command():
    policy = CommandPolicy()
    policy.validate(["git", "status"])  # should not raise


def test_rejects_output_flag():
    policy = CommandPolicy()

    with pytest.raises(CommandPolicyViolation):
        policy.validate(["git", "show", "--output=/etc/passwd"])


def test_rejects_short_output_flag():
    policy = CommandPolicy()

    with pytest.raises(CommandPolicyViolation):
        policy.validate(["git", "log", "-o", "/tmp/out"])


def test_rejects_dash_c_flag():
    policy = CommandPolicy()

    with pytest.raises(CommandPolicyViolation):
        policy.validate(["python", "-c", "import os; os.system('rm -rf /')"])


def test_rejects_directory_traversal_in_argument():
    policy = CommandPolicy()

    with pytest.raises(CommandPolicyViolation):
        policy.validate(["pytest", "../../etc/passwd"])


def test_rejects_etc_path_reference():
    policy = CommandPolicy()

    with pytest.raises(CommandPolicyViolation):
        policy.validate(["git", "show", "/etc/shadow"])


def test_rejects_home_tilde_reference():
    policy = CommandPolicy()

    with pytest.raises(CommandPolicyViolation):
        policy.validate(["pytest", "~/.ssh/id_rsa"])


def test_is_valid_returns_bool_without_raising():
    policy = CommandPolicy()

    assert policy.is_valid(["pytest", "-v"]) is True
    assert policy.is_valid(["git", "show", "--output=/etc/passwd"]) is False


def test_custom_dangerous_flags():
    policy = CommandPolicy(dangerous_flags={"--custom-bad-flag"})

    with pytest.raises(CommandPolicyViolation):
        policy.validate(["pytest", "--custom-bad-flag"])

    # Default dangerous flags are NOT used when a custom set is provided.
    policy.validate(["pytest", "--output=foo"])  # should not raise, since overridden


def test_empty_command_list_passes_trivially():
    policy = CommandPolicy()
    policy.validate([])  # nothing to check, should not raise