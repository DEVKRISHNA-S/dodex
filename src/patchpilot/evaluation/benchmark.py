from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class BenchmarkTask:
    """
    One self-contained bug-fix task: a broken source file, a test that
    correctly exposes the bug, and the known-correct fixed content (used
    only for scoring/reference, never given to the agent).
    """
    task_id: str
    description: str
    source_file_name: str
    broken_source: str
    test_file_name: str
    test_source: str
    reference_fixed_source: str
    category: str = "general"  # e.g. "off_by_one", "wrong_operator", "logic_error"
    difficulty: str = "easy"    # "easy" | "medium" | "hard"

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "description": self.description,
            "source_file_name": self.source_file_name,
            "test_file_name": self.test_file_name,
            "category": self.category,
            "difficulty": self.difficulty,
        }


class BenchmarkDataset:
    """
    A collection of BenchmarkTasks, loadable from a directory of JSON
    files or constructed directly in code. Provides filtering by
    category/difficulty for targeted evaluation runs.
    """

    def __init__(self, tasks: list[BenchmarkTask] | None = None):
        self.tasks: list[BenchmarkTask] = tasks or []

    def add(self, task: BenchmarkTask) -> None:
        if any(t.task_id == task.task_id for t in self.tasks):
            raise ValueError(f"Duplicate task_id: {task.task_id}")
        self.tasks.append(task)

    def by_category(self, category: str) -> list[BenchmarkTask]:
        return [t for t in self.tasks if t.category == category]

    def by_difficulty(self, difficulty: str) -> list[BenchmarkTask]:
        return [t for t in self.tasks if t.difficulty == difficulty]

    def get(self, task_id: str) -> BenchmarkTask:
        for task in self.tasks:
            if task.task_id == task_id:
                return task
        raise KeyError(f"No task with task_id '{task_id}'")

    def __len__(self) -> int:
        return len(self.tasks)

    def __iter__(self):
        return iter(self.tasks)

    def materialize(self, task: BenchmarkTask, target_dir: Path) -> Path:
        """
        Writes a task's broken source + test file into a real directory
        on disk (e.g. a tmp_path), ready for the agent/repair loop to run
        against. Returns the path to the project root created.
        """
        target_dir = Path(target_dir)
        target_dir.mkdir(parents=True, exist_ok=True)

        (target_dir / task.source_file_name).write_text(
            task.broken_source, encoding="utf-8"
        )

        tests_dir = target_dir / "tests"
        tests_dir.mkdir(exist_ok=True)
        (tests_dir / task.test_file_name).write_text(
            task.test_source, encoding="utf-8"
        )

        (target_dir / "conftest.py").write_text(
            "import sys, os\n"
            "sys.path.insert(0, os.path.dirname(__file__))\n",
            encoding="utf-8",
        )

        return target_dir


def default_benchmark_tasks() -> list[BenchmarkTask]:
    """
    A small, hand-authored starter set of varied bug categories. Expand
    this over time as you find more interesting real-world bug patterns.
    """
    return [
        BenchmarkTask(
            task_id="wrong_operator_001",
            description="Addition function uses subtraction instead of addition",
            source_file_name="sample.py",
            broken_source="def add(a, b):\n    return a - b\n",
            test_file_name="test_sample.py",
            test_source="from sample import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n",
            reference_fixed_source="def add(a, b):\n    return a + b\n",
            category="wrong_operator",
            difficulty="easy",
        ),
        BenchmarkTask(
            task_id="off_by_one_001",
            description="Range excludes the last valid index",
            source_file_name="sample.py",
            broken_source=(
                "def sum_up_to(n):\n"
                "    total = 0\n"
                "    for i in range(n):\n"
                "        total += i\n"
                "    return total\n"
            ),
            test_file_name="test_sample.py",
            test_source=(
                "from sample import sum_up_to\n\n\n"
                "def test_sum_up_to_inclusive():\n"
                "    assert sum_up_to(5) == 15\n"  # 1+2+3+4+5
            ),
            reference_fixed_source=(
                "def sum_up_to(n):\n"
                "    total = 0\n"
                "    for i in range(n + 1):\n"
                "        total += i\n"
                "    return total\n"
            ),
            category="off_by_one",
            difficulty="easy",
        ),
        BenchmarkTask(
            task_id="wrong_comparison_001",
            description="Function uses the wrong comparison operator to find max",
            source_file_name="sample.py",
            broken_source=(
                "def find_max(numbers):\n"
                "    largest = numbers[0]\n"
                "    for n in numbers[1:]:\n"
                "        if n < largest:\n"
                "            largest = n\n"
                "    return largest\n"
            ),
            test_file_name="test_sample.py",
            test_source=(
                "from sample import find_max\n\n\n"
                "def test_find_max():\n"
                "    assert find_max([3, 7, 2, 9, 4]) == 9\n"
            ),
            reference_fixed_source=(
                "def find_max(numbers):\n"
                "    largest = numbers[0]\n"
                "    for n in numbers[1:]:\n"
                "        if n > largest:\n"
                "            largest = n\n"
                "    return largest\n"
            ),
            category="wrong_comparison",
            difficulty="easy",
        ),
        BenchmarkTask(
            task_id="empty_input_handling_001",
            description="Function raises an unhandled exception on empty list instead of returning a sensible default",
            source_file_name="sample.py",
            broken_source=(
                "def average(numbers):\n"
                "    return sum(numbers) / len(numbers)\n"
            ),
            test_file_name="test_sample.py",
            test_source=(
                "from sample import average\n\n\n"
                "def test_average_of_empty_list_is_zero():\n"
                "    assert average([]) == 0\n"
            ),
            reference_fixed_source=(
                "def average(numbers):\n"
                "    if not numbers:\n"
                "        return 0\n"
                "    return sum(numbers) / len(numbers)\n"
            ),
            category="edge_case",
            difficulty="medium",
        ),
    ]