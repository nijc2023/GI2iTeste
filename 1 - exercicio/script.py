from dataclasses import dataclass, field
from typing import Dict, Set


@dataclass
class ExportState:
    current_run_id: str | None = None
    expected_attempts: Dict[str, int] = field(default_factory=dict)
    completed_steps: Set[str] = field(default_factory=set)

    @property
    def is_ready(self) -> bool:
        return self.completed_steps == {"render", "upload"}


def progress_reducer(state: ExportState, event: dict) -> ExportState:
    event_type = event["type"]

    if event_type == "start":
        return ExportState(
            current_run_id=event["run_id"],
            expected_attempts={"render": 1, "upload": 1},
            completed_steps=set(),
        )

    if state.current_run_id is None:
        return state

    step = event["step"]

    if event_type == "retry":
        if event.get("run_id") == state.current_run_id:
            new_attempts = dict(state.expected_attempts)
            new_attempts[step] = new_attempts.get(step, 1) + 1
            new_completed = set(state.completed_steps)
            new_completed.discard(step)
            return ExportState(
                current_run_id=state.current_run_id,
                expected_attempts=new_attempts,
                completed_steps=new_completed,
            )

    elif event_type == "end":
        is_current_run = event.get("run_id") == state.current_run_id
        is_latest_attempt = event.get("attempt") == state.expected_attempts.get(step)

        if is_current_run and is_latest_attempt:
            new_completed = set(state.completed_steps)
            new_completed.add(step)
            return ExportState(
                current_run_id=state.current_run_id,
                expected_attempts=dict(state.expected_attempts),
                completed_steps=new_completed,
            )

    return state
