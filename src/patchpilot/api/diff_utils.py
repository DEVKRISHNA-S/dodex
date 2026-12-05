"""Helpers for turning repair attempts into unified diffs for the API/dashboard."""

import difflib


def build_unified_diff(original: str, new: str, file_path: str) -> str:
    """Return a unified diff string (empty string if the contents are identical)."""
    lines = difflib.unified_diff(
        original.splitlines(),
        new.splitlines(),
        fromfile=f"a/{file_path}",
        tofile=f"b/{file_path}",
        lineterm="",
    )
    return "\n".join(lines)


def diff_stats(original: str, new: str) -> dict:
    """Count added and removed lines between two versions of a file."""
    additions = 0
    deletions = 0
    for line in difflib.unified_diff(original.splitlines(), new.splitlines(), lineterm=""):
        if line.startswith("+") and not line.startswith("+++"):
            additions += 1
        elif line.startswith("-") and not line.startswith("---"):
            deletions += 1
    return {"additions": additions, "deletions": deletions}


def build_attempt_diffs(attempts: list[dict]) -> list[dict]:
    """
    Given RepairAttempt.to_dict() results, return one diff entry per attempt.
    Attempts without stored content (older data) yield an empty diff.
    """
    results = []
    for attempt in attempts:
        original = attempt.get("original_content", "")
        new = attempt.get("new_content", "")
        target = attempt.get("target_file", "")
        stats = diff_stats(original, new)
        results.append(
            {
                "attempt_number": attempt.get("attempt_number"),
                "target_file": target,
                "diff": build_unified_diff(original, new, target),
                "additions": stats["additions"],
                "deletions": stats["deletions"],
            }
        )
    return results