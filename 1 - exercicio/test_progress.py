import unittest
from typing import cast

from progress import Progress, RetryStep, StartExport, Step, StepDone, reduce_progress, state_for


class ProgressReducerTests(unittest.TestCase):
    def test_duplicate_step_completion_does_not_complete_export(self):
        attempts: dict[Step, int] = {"render": 0, "upload": 0}
        start: StartExport = {"type": "START_EXPORT", "run_id": "duplicate"}
        progress = reduce_progress(Progress("", attempts, frozenset()), start)
        event: StepDone = {
            "type": "STEP_DONE",
            "run_id": "duplicate",
            "step": "render",
            "attempt": 1,
        }
        progress = reduce_progress(progress, event)
        progress = reduce_progress(progress, event)

        self.assertEqual(state_for(progress), "running")

    def test_stale_attempt_completion_is_ignored_after_retry(self):
        attempts: dict[Step, int] = {"render": 0, "upload": 0}
        start: StartExport = {"type": "START_EXPORT", "run_id": "run-1"}
        progress = reduce_progress(
            Progress("", attempts, frozenset()),
            start,
        )
        retry: RetryStep = {"type": "RETRY_STEP", "step": "render"}
        progress = reduce_progress(progress, retry)

        stale_event: StepDone = {
            "type": "STEP_DONE",
            "run_id": "run-1",
            "step": "render",
            "attempt": 1,
        }
        stale = reduce_progress(
            progress, stale_event
        )

        self.assertIs(stale, progress)
        self.assertEqual(progress.attempts["render"], 2)

    def test_attempt_mapping_is_immutable_after_progress_creation(self):
        attempts: dict[Step, int] = {"render": 1, "upload": 1}
        progress = Progress("run-1", attempts, frozenset())
        attempts["render"] = 99

        self.assertEqual(progress.attempts["render"], 1)
        with self.assertRaises(TypeError):
            cast(dict[Step, int], progress.attempts)["render"] = 2


if __name__ == "__main__":
    unittest.main()
