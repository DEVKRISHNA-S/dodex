import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from patchpilot.evaluation.metric import BenchmarkRunSummary


@dataclass
class ExperimentRecord:
    """One recorded benchmark run, tagged with metadata for later comparison."""
    experiment_id: str
    label: str              # human-readable name, e.g. "qwen3.8-27b baseline"
    timestamp: str
    model_name: str | None
    summary_dict: dict       # BenchmarkRunSummary.to_dict() output
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "experiment_id": self.experiment_id,
            "label": self.label,
            "timestamp": self.timestamp,
            "model_name": self.model_name,
            "notes": self.notes,
            "summary": self.summary_dict,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ExperimentRecord":
        return cls(
            experiment_id=data["experiment_id"],
            label=data["label"],
            timestamp=data["timestamp"],
            model_name=data.get("model_name"),
            summary_dict=data["summary"],
            notes=data.get("notes", ""),
        )


class ExperimentTracker:
    """
    Persists BenchmarkRunSummary results to disk as JSON files, one per
    experiment, so results can be compared across time without re-running
    benchmarks or relying on memory.
    """

    def __init__(self, storage_dir):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    def _file_path(self, experiment_id: str) -> Path:
        return self.storage_dir / f"{experiment_id}.json"

    def record(
        self,
        label: str,
        summary: BenchmarkRunSummary,
        model_name: str | None = None,
        notes: str = "",
    ) -> ExperimentRecord:
        """Saves a new experiment record to disk and returns it."""
        experiment_id = str(uuid4())
        timestamp = datetime.now(timezone.utc).isoformat()

        record = ExperimentRecord(
            experiment_id=experiment_id,
            label=label,
            timestamp=timestamp,
            model_name=model_name,
            summary_dict=summary.to_dict(),
            notes=notes,
        )

        self._write(record)
        return record

    def _write(self, record: ExperimentRecord) -> None:
        path = self._file_path(record.experiment_id)
        path.write_text(json.dumps(record.to_dict(), indent=2), encoding="utf-8")

    def load(self, experiment_id: str) -> ExperimentRecord:
        path = self._file_path(experiment_id)

        if not path.is_file():
            raise FileNotFoundError(f"No experiment found with id '{experiment_id}'")

        data = json.loads(path.read_text(encoding="utf-8"))
        return ExperimentRecord.from_dict(data)

    def list_all(self) -> list[ExperimentRecord]:
        """Returns all recorded experiments, sorted oldest to newest."""
        records = []

        for path in self.storage_dir.glob("*.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            records.append(ExperimentRecord.from_dict(data))

        records.sort(key=lambda r: r.timestamp)
        return records

    def history_for_label(self, label: str) -> list[ExperimentRecord]:
        """All experiments recorded under a given label, oldest to newest."""
        return [r for r in self.list_all() if r.label == label]

    def compare_success_rate_trend(self, label: str) -> list[tuple[str, float]]:
        """
        Returns [(timestamp, success_rate), ...] for a given label, in
        chronological order, so you can see if success rate is improving,
        declining, or flat over time as you make changes.
        """
        history = self.history_for_label(label)
        return [
            (r.timestamp, r.summary_dict.get("success_rate", 0.0))
            for r in history
        ]