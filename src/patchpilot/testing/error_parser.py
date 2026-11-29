import re
from dataclasses import dataclass, field


@dataclass
class ParsedFailure:
    """Structured info extracted from one pytest failure's traceback."""
    node_id: str
    exception_type: str | None = None
    exception_message: str | None = None
    file_path: str | None = None
    line_number: int | None = None
    assertion_detail: str | None = None
    raw_traceback: str = ""

    def to_dict(self) -> dict:
        return {
            "node_id": self.node_id,
            "exception_type": self.exception_type,
            "exception_message": self.exception_message,
            "file_path": self.file_path,
            "line_number": self.line_number,
            "assertion_detail": self.assertion_detail,
            "raw_traceback": self.raw_traceback,
        }


# Matches the "FAILED" summary-section headers pytest prints per test, e.g.:
# ________________________________ test_two _________________________________
FAILURE_HEADER_PATTERN = re.compile(r"^_{5,}\s*(?P<test_name>\S.*?)\s*_{5,}$")

# Matches a location line like: tests/test_sample.py:7: AssertionError
LOCATION_PATTERN = re.compile(
    r"^(?P<file_path>[\w./\\-]+\.py):(?P<line_number>\d+):\s*(?P<exception_type>\w+)"
)

# Matches "E   AssertionError: assert 1 == 2" or "E   assert 1 == 2"
ERROR_LINE_PATTERN = re.compile(
    r"^E\s+(?:(?P<exc_type>\w+(?:\.\w+)*):\s*)?(?P<message>.*)$"
)


class ErrorParser:
    """
    Parses pytest's raw stdout into a list of ParsedFailure objects,
    one per failing/erroring test, by splitting on pytest's own
    "FAILURES" section header blocks.
    """

    def _split_failure_blocks(self, stdout: str) -> dict[str, str]:
        """
        Returns {test_name: block_text} for each failure block found
        between FAILURE_HEADER_PATTERN markers in the FAILURES section.
        """
        lines = stdout.splitlines()
        blocks: dict[str, str] = {}
        current_name = None
        current_lines: list[str] = []

        for line in lines:
            match = FAILURE_HEADER_PATTERN.match(line.strip())
            if match:
                if current_name is not None:
                    blocks[current_name] = "\n".join(current_lines)
                current_name = match.group("test_name")
                current_lines = []
            elif current_name is not None:
                if line.strip().startswith("==="):
                    break  # reached the short summary section, stop collecting
                current_lines.append(line)

        if current_name is not None:
            blocks[current_name] = "\n".join(current_lines)

        return blocks

    def _parse_block(self, test_name: str, block: str, failed_node_ids: list[str]) -> ParsedFailure:
        node_id = next((nid for nid in failed_node_ids if nid.endswith(test_name)), test_name)

        file_path = None
        line_number = None
        exception_type = None

        for line in block.splitlines():
            location_match = LOCATION_PATTERN.match(line.strip())
            if location_match:
                file_path = location_match.group("file_path")
                line_number = int(location_match.group("line_number"))
                exception_type = location_match.group("exception_type")
                break  # take the first/innermost location line

        exception_message = None
        assertion_detail = None

        for line in block.splitlines():
            error_match = ERROR_LINE_PATTERN.match(line.strip())
            if error_match:
                exc_type_in_line = error_match.group("exc_type")
                message = error_match.group("message")

                if exc_type_in_line and exception_type is None:
                    exception_type = exc_type_in_line

                if message.strip().startswith("assert"):
                    assertion_detail = message.strip()
                elif exception_message is None:
                    exception_message = message.strip()

        return ParsedFailure(
            node_id=node_id,
            exception_type=exception_type,
            exception_message=exception_message,
            file_path=file_path,
            line_number=line_number,
            assertion_detail=assertion_detail,
            raw_traceback=block.strip(),
        )

    def parse(self, stdout: str, failed_node_ids: list[str] | None = None) -> list[ParsedFailure]:
        """
        failed_node_ids: optional list of full node ids (e.g.
        "tests/test_sample.py::test_two") from TestRunner.failed_test_ids(),
        used to map short test names back to full node ids where possible.
        """
        failed_node_ids = failed_node_ids or []
        blocks = self._split_failure_blocks(stdout)

        return [
            self._parse_block(test_name, block, failed_node_ids)
            for test_name, block in blocks.items()
        ]