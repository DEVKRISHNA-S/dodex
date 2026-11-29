import subprocess
from pathlib import Path

from patchpilot.security.workspace import WorkspaceGuard
from patchpilot.security.command_policy import CommandPolicy


class DockerTerminal:
    """
    Same execute() interface as Terminal, but runs commands inside an
    isolated Docker container instead of directly on the host. The
    workspace is mounted read-write inside the container at /workspace;
    nothing outside that mount is reachable from inside the container.
    """

    ALLOWED_PREFIXES = [
        ("pytest",),
        ("uv", "run", "pytest"),
        ("uv", "run", "python", "-m", "pytest"),
        ("python", "-m", "pytest"),
        ("git", "status"),
        ("git", "diff"),
        ("git", "log"),
        ("git", "show"),
        ("git", "branch", "--show-current"),
    ]

    def __init__(
        self,
        workspace_root,
        image="patchpilot-sandbox",
        default_timeout=30,
        memory_limit="512m",
        cpu_limit="1.0",
    ):
        self.workspace_root = Path(workspace_root).resolve()
        self.image = image
        self.default_timeout = default_timeout
        self.memory_limit = memory_limit
        self.cpu_limit = cpu_limit
        self._command_policy = CommandPolicy()

        if not self.workspace_root.is_dir():
            raise ValueError("Workspace root must be an existing directory")

        if default_timeout <= 0:
            raise ValueError("Default timeout must be greater than zero")

        self._guard = WorkspaceGuard(self.workspace_root)

    def _resolve_directory(self, directory):
        target = self._guard.resolve(directory)

        if not target.is_dir():
            raise NotADirectoryError(directory)

        return target

    def _is_allowed(self, command):
        normalized = tuple(
            Path(part).name.lower() if index == 0 else part.lower()
            for index, part in enumerate(command)
        )

        return any(
            normalized[: len(prefix)] == prefix
            for prefix in self.ALLOWED_PREFIXES
        )

    def _relative_workdir(self, working_directory: Path) -> str:
        """Returns the in-container path corresponding to working_directory."""
        relative = working_directory.relative_to(self.workspace_root)
        container_path = "/workspace"
        if str(relative) != ".":
            container_path = f"/workspace/{relative.as_posix()}"
        return container_path

    def execute(
        self,
        command,
        directory=".",
        timeout=None,
        max_output_chars=10_000,
    ):
        if not isinstance(command, (list, tuple)) or not command:
            raise ValueError("Command must be a non-empty list of strings")

        if not all(
            isinstance(part, str) and part.strip() and "\x00" not in part
            for part in command
        ):
            raise ValueError("Every command argument must be a valid string")

        command = list(command)

        if not self._is_allowed(command):
            raise PermissionError("This command is not allowed")
        self._command_policy.validate(command)

        working_directory = self._resolve_directory(directory)
        container_workdir = self._relative_workdir(working_directory)

        timeout = timeout if timeout is not None else self.default_timeout

        if timeout <= 0:
            raise ValueError("Timeout must be greater than zero")

        if max_output_chars < 1:
            raise ValueError("max_output_chars must be greater than zero")

        docker_command = [
            "docker", "run",
            "--rm",
            "--network", "none",
            "--memory", self.memory_limit,
            "--cpus", self.cpu_limit,
            "--volume", f"{self.workspace_root}:/workspace",
            "--workdir", container_workdir,
            self.image,
            *command,
        ]

        try:
            result = subprocess.run(
                docker_command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                shell=False,
                check=False,
            )

            return {
                "command": command,
                "return_code": result.returncode,
                "stdout": result.stdout[:max_output_chars],
                "stderr": result.stderr[:max_output_chars],
                "timed_out": False,
            }

        except subprocess.TimeoutExpired as error:
            stdout = error.stdout or ""
            stderr = error.stderr or ""

            if isinstance(stdout, bytes):
                stdout = stdout.decode("utf-8", errors="replace")
            if isinstance(stderr, bytes):
                stderr = stderr.decode("utf-8", errors="replace")

            return {
                "command": command,
                "return_code": None,
                "stdout": stdout[:max_output_chars],
                "stderr": stderr[:max_output_chars],
                "timed_out": True,
            }