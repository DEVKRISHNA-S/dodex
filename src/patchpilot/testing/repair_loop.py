from dataclasses import dataclass, field

from patchpilot.testing.test_runner import PytestRunner, RunResult
from patchpilot.testing.error_parser import ErrorParser
from patchpilot.testing.failure_analysis import FailureAnalyzer, FailureAnalysis
from patchpilot.planning.task_state import TaskState
from patchpilot.security.approval import ApprovalDenied
from patchpilot.security.approval import ApprovalDenied, ApprovalRequest

REPAIR_SYSTEM_PROMPT = """You are a code repair assistant. You will be shown:
1. The contents of a source file
2. A failing test's analysis (category, summary, suggested focus)

Respond with ONLY a JSON object in this exact shape, no other text:

{
  "file_path": "<the file path you are fixing>",
  "new_content": "<the FULL corrected file contents>",
  "explanation": "<one sentence on what you changed and why>"
}

Rules:
- Return the complete file content, not a diff or partial snippet.
- Make the minimal change needed to fix the described failure.
- Do not modify unrelated code.
"""

@dataclass
class RepairDiff:
    """Before/after content for one file changed during a repair attempt."""
    file_path: str
    before: str
    after: str

    def to_dict(self) -> dict:
        return {"file_path": self.file_path, "before": self.before, "after": self.after}

@dataclass
class RepairAttempt:
    """Record of a single repair attempt: what was tried and the outcome."""
    attempt_number: int
    target_file: str
    explanation: str
    test_result: RunResult
    succeeded: bool
    diff: RepairDiff | None = None   # NEW

    def to_dict(self) -> dict:
        return {
            "attempt_number": self.attempt_number,
            "target_file": self.target_file,
            "explanation": self.explanation,
            "succeeded": self.succeeded,
            "test_result": self.test_result.to_dict(),
            "diff": self.diff.to_dict() if self.diff else None,  # NEW
        }


@dataclass
class RepairOutcome:
    """Final result of running the repair loop to completion."""
    success: bool
    attempts: list = field(default_factory=list)   # list[RepairAttempt]
    final_result: RunResult | None = None
    stop_reason: str = ""

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "stop_reason": self.stop_reason,
            "attempts": [a.to_dict() for a in self.attempts],
            "final_result": self.final_result.to_dict() if self.final_result else None,
        }


class RepairLoopError(Exception):
    """Raised when the LLM's repair response can't be parsed/applied."""


class RepairLoop:
    """
    Drives: run tests -> parse failures -> analyze -> ask LLM for a fix ->
    apply fix -> re-run tests -> repeat, bounded by max_attempts.

    Requires:
        llm_client with .complete(messages, tools=None) -> {"content": ..., ...}
        file_reader with .read(path) -> str
        file_editor with .write(path, content) -> None  (adjust to your real API)
    """

    def __init__(
        self,
        llm_client,
        test_runner: PytestRunner,
        file_reader,
        file_editor,
        max_attempts: int = 3,
        test_target: str | None = None,
        approval_gate=None,
    ):
        self.llm_client = llm_client
        self.test_runner = test_runner
        self.file_reader = file_reader
        self.file_editor = file_editor
        self.max_attempts = max_attempts
        self.test_target = test_target
        self.approval_gate = approval_gate

        self.error_parser = ErrorParser()
        self.failure_analyzer = FailureAnalyzer()

        if max_attempts <= 0:
            raise ValueError("max_attempts must be greater than zero")

    def _build_repair_messages(self, analysis: FailureAnalysis, file_content: str) -> list[dict]:
        user_content = (
            f"Failing test: {analysis.node_id}\n"
            f"Category: {analysis.category}\n"
            f"Summary: {analysis.summary}\n"
            f"Suggested focus: {analysis.suggested_focus}\n\n"
            f"File: {analysis.likely_location}\n"
            f"--- FILE CONTENT ---\n{file_content}\n--- END FILE CONTENT ---"
        )
        return [
            {"role": "system", "content": REPAIR_SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ]

    def _parse_repair_response(self, raw_content: str) -> dict:
        import json
        import re

        if raw_content is None:
            raise RepairLoopError("LLM returned empty content")

        match = re.search(r"\{.*\}", raw_content, re.DOTALL)
        if not match:
            raise RepairLoopError(f"No JSON object found in repair response: {raw_content!r}")

        try:
            data = json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise RepairLoopError(f"Invalid JSON in repair response: {exc}")

        for key in ("file_path", "new_content"):
            if key not in data or not data[key]:
                raise RepairLoopError(f"Repair response missing required key: {key}")

        return data

    def _attempt_repair(self, analysis: FailureAnalysis) -> dict:
        if not analysis.likely_location:
            raise RepairLoopError(
                f"No file location available for failure {analysis.node_id}; cannot target a repair"
            )

        file_path = analysis.likely_location.rsplit(":", 1)[0]
        file_content = self.file_reader.read_file(file_path)

        messages = self._build_repair_messages(analysis, file_content)
        response = self.llm_client.complete(messages=messages, tools=None)
        repair_data = self._parse_repair_response(response.get("content"))

        if self.approval_gate is not None:
            request = ApprovalRequest(
                action_type="file_write",
                description=f"Apply repair to {repair_data['file_path']}: {repair_data.get('explanation', '')}",
                details={
                    "file_path": repair_data["file_path"],
                    "new_content_preview": repair_data["new_content"][:200],
                },
            )
            self.approval_gate.require(request)

        self.file_editor.write_file(
            repair_data["file_path"], repair_data["new_content"], overwrite=True
        )

        repair_data["_before_content"] = file_content  # NEW: stash for diff building
        return repair_data

    def run(self, task_state: TaskState | None = None) -> RepairOutcome:
        """
        Runs the full repair cycle. If task_state is provided, each attempt
        is recorded via task_state.record_action() for the execution history.
        """
        attempts: list[RepairAttempt] = []

        for attempt_number in range(1, self.max_attempts + 1):
            result = self.test_runner.run(target=self.test_target)

            if result.all_passed:
                if task_state:
                    task_state.record_action(
                        task_state.current_step_index,
                        "test_run",
                        f"All tests passed on attempt {attempt_number}",
                        success=True,
                    )
                return RepairOutcome(
                    success=True,
                    attempts=attempts,
                    final_result=result,
                    stop_reason="all_tests_passed",
                )

            failures = self.error_parser.parse(result.raw_stdout, failed_node_ids=result.failed_test_ids())

            if not failures:
                if task_state:
                    task_state.record_action(
                        task_state.current_step_index,
                        "test_run",
                        "Tests failed but no parseable failure found",
                        success=False,
                    )
                return RepairOutcome(
                    success=False,
                    attempts=attempts,
                    final_result=result,
                    stop_reason="unparseable_failure",
                )

            analyses = self.failure_analyzer.analyze_all(failures)
            primary_analysis = analyses[0]  # repair one failure at a time, highest-priority first

            try:
                repair_data = self._attempt_repair(primary_analysis)
                explanation = repair_data.get("explanation", "")
                target_file = repair_data["file_path"]
               
            except (RepairLoopError, ApprovalDenied) as exc:
                if task_state:
                    task_state.record_action(
                        task_state.current_step_index,
                        "repair_attempt",
                        f"Repair attempt {attempt_number} failed: {exc}",
                        success=False,
                    )
                return RepairOutcome(
                    success=False,
                    attempts=attempts,
                    final_result=result,
                    stop_reason=f"repair_generation_failed: {exc}",
                )

            attempts.append(
                RepairAttempt(
                    attempt_number=attempt_number,
                    target_file=target_file,
                    explanation=explanation,
                    test_result=result,
                    succeeded=False,  # unknown until next loop iteration re-runs tests
                    diff=RepairDiff(
            file_path=target_file,
            before=repair_data.get("_before_content", ""),
            after=repair_data["new_content"],
        ),
                )
            )

            if task_state:
                task_state.record_action(
                    task_state.current_step_index,
                    "repair_attempt",
                    f"Attempt {attempt_number}: edited {target_file} - {explanation}",
                    success=True,
                )

        # Exhausted max_attempts without passing tests. Run once more to report final state.
        final_result = self.test_runner.run(target=self.test_target)
        return RepairOutcome(
            success=final_result.all_passed,
            attempts=attempts,
            final_result=final_result,
            stop_reason="max_attempts_exhausted",
        )
        
