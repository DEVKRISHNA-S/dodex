import subprocess
from pathlib import Path


class GitTools:

    def __init__(self, workspace_root, default_timeout=15):
        self.workspace_root = Path(workspace_root).resolve()
        self.default_timeout = default_timeout

        if not self.workspace_root.is_dir():
            raise ValueError("Workspace root must be an existing directory")

        if default_timeout <= 0:
            raise ValueError("Default timeout must be greater than zero")

        git_directory = self.workspace_root / ".git"

        if not git_directory.exists():
            raise RuntimeError("Workspace root is not a Git repository root")

    def _run_git(self, arguments):
        command = ["git", *arguments]

        try:
            result = subprocess.run(
                command,
                cwd=self.workspace_root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.default_timeout,
                shell=False,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {
                "return_code": -1,
                "stdout": "",
                "stderr": "Git command timed out",
                "timed_out": True,
            }

        return {
            "return_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "timed_out": False,
        }

    def status(self):
        result = self._run_git(["status", "--short", "--branch"])
        return result["stdout"]

    def diff(self, staged=False):
        arguments = ["diff"]

        if staged:
            arguments.append("--staged")

        result = self._run_git(arguments)
        return result["stdout"]

    def log(self, limit=10):
        if not isinstance(limit, int) or limit <= 0:
            raise ValueError("limit must be a positive integer")

        arguments = ["log", f"-{limit}", "--pretty=format:%H|%an|%ad|%s", "--date=iso"]
        result = self._run_git(arguments)
        return result["stdout"]

    def current_branch(self):
        result = self._run_git(["branch", "--show-current"])
        return result["stdout"].strip()

    def show_commit(self, commit_hash):
        if not commit_hash or not commit_hash.strip():
            raise ValueError("commit_hash must not be empty")

        if commit_hash.strip().startswith("-"):
            raise ValueError("commit_hash must not look like a command option")

        result = self._run_git(["show", commit_hash])
        return result["stdout"]