import fnmatch
from pathlib import Path


# Extension -> language name, used for tagging and for default inclusion.
LANGUAGE_EXTENSIONS = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".rb": "ruby",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".cs": "csharp",
}

DEFAULT_CONFIG_EXTENSIONS = {
    ".toml",
    ".yaml",
    ".yml",
    ".json",
    ".ini",
    ".cfg",
}


class FileFilter:
    """
    Takes a flat list of relative file paths (as produced by
    RepositoryScanner.scan_relative()) and narrows it down based on
    language, explicit include/exclude glob patterns, and filename.
    """

    def __init__(
        self,
        languages: set[str] | None = None,
        include_patterns: list[str] | None = None,
        exclude_patterns: list[str] | None = None,
        include_config_files: bool = False,
    ):
        self.languages = languages  # None means "all known languages"
        self.include_patterns = include_patterns or []
        self.exclude_patterns = exclude_patterns or []
        self.include_config_files = include_config_files

    def _language_for(self, path: Path) -> str | None:
        return LANGUAGE_EXTENSIONS.get(path.suffix)

    def _matches_any(self, path: Path, patterns: list[str]) -> bool:
     path_str = path.as_posix()
     return any(fnmatch.fnmatch(path_str, pattern) for pattern in patterns)

    def _is_relevant_extension(self, path: Path) -> bool:
        language = self._language_for(path)

        if language is not None:
            if self.languages is None:
                return True
            return language in self.languages

        if self.include_config_files and path.suffix in DEFAULT_CONFIG_EXTENSIONS:
            return True

        return False

    def filter(self, relative_paths: list[str]) -> list[str]:
        """
        Returns the subset of relative_paths that pass all filtering rules:
          1. Must match a known/requested language (or config, if enabled)
          2. Must not match any exclude_patterns
          3. If include_patterns is non-empty, must match at least one of them
        """
        results = []

        for raw_path in relative_paths:
            path = Path(raw_path)

            if self.exclude_patterns and self._matches_any(path, self.exclude_patterns):
                continue

            if self.include_patterns and not self._matches_any(path, self.include_patterns):
                continue

            if not self._is_relevant_extension(path):
                continue

            results.append(raw_path)

        return sorted(results)

    def group_by_language(self, relative_paths: list[str]) -> dict[str, list[str]]:
        """
        Filters relative_paths, then groups the survivors by detected language.
        Config files (if included) are grouped under the key "config".
        """
        filtered = self.filter(relative_paths)
        grouped: dict[str, list[str]] = {}

        for raw_path in filtered:
            path = Path(raw_path)
            language = self._language_for(path) or "config"
            grouped.setdefault(language, []).append(raw_path)

        return grouped