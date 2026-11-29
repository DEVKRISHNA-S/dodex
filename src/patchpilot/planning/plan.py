from dataclasses import dataclass, field


@dataclass
class PlanStep:
    """A single discrete step within a plan."""
    index: int
    description: str
    status: str = "pending"  # pending | in_progress | done | failed | skipped

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "description": self.description,
            "status": self.status,
        }


@dataclass
class Plan:
    """An ordered sequence of steps meant to accomplish a task."""
    goal: str
    steps: list[PlanStep] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "goal": self.goal,
            "steps": [step.to_dict() for step in self.steps],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Plan":
        goal = data.get("goal")
        raw_steps = data.get("steps")

        if not goal or not isinstance(goal, str):
            raise ValueError("Plan data must include a non-empty 'goal' string")

        if not isinstance(raw_steps, list) or len(raw_steps) == 0:
            raise ValueError("Plan data must include a non-empty 'steps' list")

        steps = []
        for i, raw_step in enumerate(raw_steps):
            if isinstance(raw_step, str):
                description = raw_step
            elif isinstance(raw_step, dict) and "description" in raw_step:
                description = raw_step["description"]
            else:
                raise ValueError(
                    f"Step at position {i} must be a string or have a 'description' key"
                )

            if not description or not isinstance(description, str):
                raise ValueError(f"Step at position {i} has an empty/invalid description")

            steps.append(PlanStep(index=i, description=description))

        return cls(goal=goal, steps=steps)