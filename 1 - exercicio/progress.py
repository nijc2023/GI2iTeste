from __future__ import annotations

from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Awaitable, Callable, Literal, Mapping, TypedDict

Step = Literal["render", "upload"]


class StartExport(TypedDict):
    type: Literal["START_EXPORT"]
    run_id: str


class RetryStep(TypedDict):
    type: Literal["RETRY_STEP"]
    step: Step


class StepDone(TypedDict):
    type: Literal["STEP_DONE"]
    run_id: str
    step: Step
    attempt: int


Event = StartExport | RetryStep | StepDone


@dataclass(frozen=True)
class Progress:
    run_id: str
    attempts: Mapping[Step, int]
    done: frozenset[Step]

    def __post_init__(self) -> None:
        object.__setattr__(self, "attempts", MappingProxyType(dict(self.attempts)))


def reduce_progress(current: Progress, event: Event) -> Progress:
    if event["type"] == "START_EXPORT":
        return Progress(
            run_id=event["run_id"],
            attempts={"render": 1, "upload": 1},
            done=frozenset(),
        )

    if event["type"] == "RETRY_STEP":
        step = event["step"]
        attempts: dict[Step, int] = {
            "render": current.attempts["render"],
            "upload": current.attempts["upload"],
        }
        attempts[step] += 1
        return replace(
            current,
            attempts=attempts,
            done=current.done - {step},
        )

    if event["type"] == "STEP_DONE":
        if (
            event["run_id"] != current.run_id
            or event["attempt"] != current.attempts[event["step"]]
        ):
            return current
        return replace(current, done=current.done | {event["step"]})

    raise AssertionError("unexpected event")


def state_for(current: Progress) -> Literal["running", "complete"]:
    return (
        "complete"
        if current.done == frozenset({"render", "upload"})
        else "running"
    )


@dataclass(frozen=True)
class Command:
    run_id: str
    step: Step
    attempt: int


def command_for(current: Progress, step: Step) -> Command:
    return Command(current.run_id, step, current.attempts[step])


async def run_worker(
    command: Command,
    perform: Callable[[Command], Awaitable[None]],
    report: Callable[[Event], None],
) -> None:
    await perform(command)
    event: StepDone = {
        "type": "STEP_DONE",
        "run_id": command.run_id,
        "step": command.step,
        "attempt": command.attempt,
    }
    report(event)
