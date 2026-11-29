# Flags that are dangerous regardless of which allowed command they're
# attached to — because they can redirect output, execute arbitrary code,
# or escape the sandbox in ways prefix-matching alone can't catch.
DANGEROUS_FLAGS = {
    "--output",
    "-o",
    "--exec",
    "-x",
    "--rootdir",
    "-c",            # e.g. git -c core.pager=... or python -c "..."
    "--upgrade",
    "--system",
    "-p",            # pytest plugin loading, e.g. -p no:cacheprovider is fine,
                      # but -p can also load arbitrary third-party plugins
}

# Argument patterns that look like they're trying to write/read outside
# the workspace via flag values, independent of the flag name itself.
SUSPICIOUS_PATH_MARKERS = ("..", "/etc/", "/root/", "~")


class CommandPolicyViolation(Exception):
    """Raised when a command, though prefix-allowed, contains a disallowed flag or pattern."""


class CommandPolicy:
    """
    Second layer of command validation, applied after prefix-allowlist
    checks (e.g. Terminal._is_allowed). Rejects dangerous flags and
    suspicious path-like arguments even on otherwise-permitted commands.
    """

    def __init__(self, dangerous_flags=None, suspicious_path_markers=None):
        self.dangerous_flags = set(dangerous_flags) if dangerous_flags is not None else set(DANGEROUS_FLAGS)
        self.suspicious_path_markers = (
            tuple(suspicious_path_markers)
            if suspicious_path_markers is not None
            else SUSPICIOUS_PATH_MARKERS
        )

    def _flag_name(self, argument: str) -> str | None:
        """Extracts the flag name from args like '--output=/x' or '-o'."""
        if not argument.startswith("-"):
            return None
        return argument.split("=", 1)[0]

    def validate(self, command: list[str]) -> None:
        """
        Raises CommandPolicyViolation if any argument in `command` uses a
        dangerous flag or contains a suspicious path marker. Returns None
        (no exception) if the command passes.
        """
        for argument in command:
            flag_name = self._flag_name(argument)

            if flag_name is not None and flag_name in self.dangerous_flags:
                raise CommandPolicyViolation(
                    f"Flag '{flag_name}' is not permitted (in argument '{argument}')"
                )

            if any(marker in argument for marker in self.suspicious_path_markers):
                raise CommandPolicyViolation(
                    f"Argument '{argument}' contains a disallowed path pattern"
                )

    def is_valid(self, command: list[str]) -> bool:
        try:
            self.validate(command)
            return True
        except CommandPolicyViolation:
            return False