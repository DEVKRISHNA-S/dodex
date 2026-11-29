import re
from dataclasses import dataclass, field

from patchpilot.tools.terminal import Terminal


@dataclass
class CaseResult:
    """A single test's outcome, parsed from pytest output."""
    node_id: str          # e.g. "tests/test_search.py::test_case_insensitive_search"
    outcome: str           # "passed" | "failed" | "error"

    def to_dict(self) -> dict:
        return {"node_id": self.node_id, "outcome": self.outcome}


@dataclass
class RunResult:
    """Structured result of a full pytest run."""
    return_code: int
    passed_count: int
    failed_count: int
    error_count: int
    timed_out: bool
    raw_stdout: str
    raw_stderr: str
    test_cases: list = field(default_factory=list)  # list[TestCaseResult]

    @property
    def all_passed(self) -> bool:
        return self.return_code == 0 and not self.timed_out

    def failed_test_ids(self) -> list[str]:
        return [tc.node_id for tc in self.test_cases if tc.outcome in ("failed", "error")]

    def to_dict(self) -> dict:
        return {
            "return_code": self.return_code,
            "passed_count": self.passed_count,
            "failed_count": self.failed_count,
            "error_count": self.error_count,
            "timed_out": self.timed_out,
            "all_passed": self.all_passed,
            "test_cases": [tc.to_dict() for tc in self.test_cases],
        }


# Matches lines like: tests/test_search.py::test_case_insensitive_search PASSED [ 22%]
RESULT_LINE_PATTERN = re.compile(
    r"^(?P<node_id>\S+::\S+)\s+(?P<outcome>PASSED|FAILED|ERROR|SKIPPED)\b"
)

# Fallback summary line, e.g. "2 failed, 8 passed in 5.96s"
SUMMARY_PATTERN = re.compile(
    r"(?:(?P<failed>\d+) failed)?,?\s*(?:(?P<passed>\d+) passed)?,?\s*"
    r"(?:(?P<errors>\d+) error)?"
)


class PytestRunner:
    """
    Runs pytest via Terminal and parses the output into structured results.
    """

    def __init__(self, terminal: Terminal, default_timeout: int = 60):
        self.terminal = terminal
        self.default_timeout = default_timeout

        if default_timeout <= 0:
            raise ValueError("default_timeout must be greater than zero")

    def _parse_test_cases(self, stdout: str) -> list[CaseResult]:
        cases = []
        for line in stdout.splitlines():
            match = RESULT_LINE_PATTERN.match(line.strip())
            if match:
                cases.append(
                    CaseResult(
                        node_id=match.group("node_id"),
                        outcome=match.group("outcome").lower(),
                    )
                )
        return cases

    def run(self, target: str | None = None, extra_args: list[str] | None = None) -> RunResult:
        """
        Runs pytest, optionally scoped to a target path or node id
        (e.g. "tests/test_search.py" or "tests/test_search.py::test_foo").
        """
        command = ["pytest", "-v"]

        if target:
            command.append(target)

        if extra_args:
            command.extend(extra_args)

        result = self.terminal.execute(command, timeout=self.default_timeout)

        stdout = result["stdout"]
        test_cases = self._parse_test_cases(stdout)

        passed_count = sum(1 for tc in test_cases if tc.outcome == "passed")
        failed_count = sum(1 for tc in test_cases if tc.outcome == "failed")
        error_count = sum(1 for tc in test_cases if tc.outcome == "error")

        return RunResult(
            return_code=result["return_code"],
            passed_count=passed_count,
            failed_count=failed_count,
            error_count=error_count,
            timed_out=result["timed_out"],
            raw_stdout=stdout,
            raw_stderr=result["stderr"],
            test_cases=test_cases,
        )