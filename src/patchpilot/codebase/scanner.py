from pathlib import Path


DEFAULT_IGNORE_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    ".pytest_cache",
    ".mypy_cache",
    "dist",
    "build",
    ".idea",
    ".vscode",
    "egg-info",
}

DEFAULT_IGNORE_FILE_SUFFIXES = {
    ".pyc",
    ".pyo",
    ".so",
    ".dll",
    ".exe",
    ".lock",
}


class RepositoryScanner:
    """
    Walks a project's directory tree and returns a list of file paths,
    skipping noise directories/files so later stages (symbol extraction,
    context selection) only ever see real source files.
    """

    def __init__(
        self,
        root,
        ignore_dirs=None,
        ignore_file_suffixes=None,
        max_file_size_bytes=2_000_000,
    ):
        self.root = Path(root).resolve()

        if not self.root.is_dir():
            raise ValueError("Scanner root must be an existing directory")

        self.ignore_dirs = set(ignore_dirs) if ignore_dirs is not None else set(DEFAULT_IGNORE_DIRS)
        self.ignore_file_suffixes = (
            set(ignore_file_suffixes)
            if ignore_file_suffixes is not None
            else set(DEFAULT_IGNORE_FILE_SUFFIXES)
        )
        self.max_file_size_bytes = max_file_size_bytes

        if max_file_size_bytes <= 0:
            raise ValueError("max_file_size_bytes must be greater than zero")

    def _is_ignored_dir(self, dir_name: str) -> bool:
        return dir_name in self.ignore_dirs or dir_name.endswith(".egg-info")

    def _is_ignored_file(self, path: Path) -> bool:
        if path.suffix in self.ignore_file_suffixes:
            return True

        try:
            if path.stat().st_size > self.max_file_size_bytes:
                return True
        except OSError:
            # File vanished or unreadable between listing and stat; skip it safely.
            return True

        return False

    def scan(self) -> list[Path]:
        """
        Returns a sorted list of file paths (absolute), excluding ignored
        directories and files. Walks recursively from self.root.
        """
        collected = []

        for path in self.root.rglob("*"):
            if path.is_dir():
                continue

            if any(self._is_ignored_dir(parent.name) for parent in path.parents):
                continue

            if self._is_ignored_file(path):
                continue

            collected.append(path)

        return sorted(collected)

    def scan_relative(self) -> list[str]:
        """Same as scan(), but returns POSIX-style paths relative to root."""
        return [str(p.relative_to(self.root).as_posix()) for p in self.scan()]