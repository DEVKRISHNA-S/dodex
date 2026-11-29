from dataclasses import dataclass, field

from patchpilot.testing.error_parser import ParsedFailure


# Exception types that typically indicate the code never even ran correctly
# (syntax/import problems), as opposed to a logic mismatch caught by an assertion.
STRUCTURAL_EXCEPTIONS = {
    "SyntaxError",
    "IndentationError",
    "ImportError",
    "ModuleNotFoundError",
    "NameError",
}

# Exception types that usually point to a type/contract mismatch in the
# implementation itself (wrong argument count, wrong type passed, etc).
CONTRACT_EXCEPTIONS = {
    "TypeError",
    "AttributeError",
    "KeyError",
    "IndexError",
}


@dataclass
class FailureAnalysis:
    """A classification of one ParsedFailure, to guide repair strategy."""
    node_id: str
    category: str          # "assertion_mismatch" | "structural_error" | "contract_error" | "unknown_exception" | "timeout"
    confidence: str         # "high" | "medium" | "low"
    likely_location: str | None   # "file_path:line_number" or None
    summary: str
    suggested_focus: str    # short hint for the repair loop on where to look

    def to_dict(self) -> dict:
        return {
            "node_id": self.node_id,
            "category": self.category,
            "confidence": self.confidence,
            "likely_location": self.likely_location,
            "summary": self.summary,
            "suggested_focus": self.suggested_focus,
        }


class FailureAnalyzer:
    """
    Takes ParsedFailure objects and classifies each one into a category
    the repair loop can act on, rather than just raw traceback text.
    """

    def _classify(self, failure: ParsedFailure) -> tuple[str, str]:
        """Returns (category, confidence)."""
        exc_type = failure.exception_type

        if exc_type is None:
            return "unknown_exception", "low"

        if exc_type in STRUCTURAL_EXCEPTIONS:
            return "structural_error", "high"

        if exc_type == "AssertionError":
            return "assertion_mismatch", "high"

        if exc_type in CONTRACT_EXCEPTIONS:
            return "contract_error", "medium"

        return "unknown_exception", "low"

    def _build_summary(self, failure: ParsedFailure, category: str) -> str:
        if category == "assertion_mismatch" and failure.assertion_detail:
            return f"Assertion failed: {failure.assertion_detail}"

        if category == "structural_error":
            return f"{failure.exception_type} prevented the test from running: {failure.exception_message or 'no message'}"

        if category == "contract_error":
            return f"{failure.exception_type} raised during execution: {failure.exception_message or 'no message'}"

        if failure.exception_type:
            return f"Unrecognized failure type {failure.exception_type}: {failure.exception_message or 'no message'}"

        return "Failure could not be matched to a known exception type"

    def _build_suggested_focus(self, failure: ParsedFailure, category: str) -> str:
        location = (
            f"{failure.file_path}:{failure.line_number}"
            if failure.file_path and failure.line_number
            else "the failing test's traceback"
        )

        if category == "structural_error":
            return f"Check for syntax/import issues near {location} before touching test logic"

        if category == "assertion_mismatch":
            return f"Compare expected vs actual values at {location}; likely a logic bug in the implementation"

        if category == "contract_error":
            return f"Check function signatures/argument types used near {location}"

        return f"Inspect the raw traceback manually near {location}; failure type not recognized"

    def analyze(self, failure: ParsedFailure) -> FailureAnalysis:
        category, confidence = self._classify(failure)
        summary = self._build_summary(failure, category)
        suggested_focus = self._build_suggested_focus(failure, category)

        likely_location = (
            f"{failure.file_path}:{failure.line_number}"
            if failure.file_path and failure.line_number
            else None
        )

        return FailureAnalysis(
            node_id=failure.node_id,
            category=category,
            confidence=confidence,
            likely_location=likely_location,
            summary=summary,
            suggested_focus=suggested_focus,
        )

    def analyze_all(self, failures: list[ParsedFailure]) -> list[FailureAnalysis]:
        return [self.analyze(f) for f in failures]

    def group_by_category(self, analyses: list[FailureAnalysis]) -> dict[str, list[FailureAnalysis]]:
        grouped: dict[str, list[FailureAnalysis]] = {}
        for analysis in analyses:
            grouped.setdefault(analysis.category, []).append(analysis)
        return grouped