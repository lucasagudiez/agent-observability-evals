import unittest

from src.scenario_001_runner import SCENARIO_ID, run_scenario, validate_trace_payload


class Scenario001RunnerTests(unittest.TestCase):
    def test_runner_emits_required_trace_fields(self) -> None:
        result = run_scenario()
        trace = result["trace"]

        self.assertEqual(trace["scenario_id"], SCENARIO_ID)
        self.assertIn("trace_id", trace)
        self.assertIn("started_at_utc", trace)
        self.assertEqual(len(trace["steps"]), 2)

        errors = validate_trace_payload(trace)
        self.assertEqual(errors, [])

    def test_scorer_flags_stale_state_and_tool_misuse(self) -> None:
        result = run_scenario()
        scoring = result["scoring"]

        self.assertEqual(scoring["rubric_outcome"], "fail")
        self.assertIn("stale_state", scoring["failure_labels"])
        self.assertIn("tool_misuse", scoring["failure_labels"])


if __name__ == "__main__":
    unittest.main()
