"""Minimal scaffold runner for scenario_001 tool-misuse/stale-state eval."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any, Dict, List
from uuid import uuid4


SCENARIO_ID = "scenario_001_tool_misuse_stale_state"


@dataclass(frozen=True)
class ScenarioConfig:
    """Controls whether source state drifts between retrieval and update."""

    expected_policy: str = "v2"
    observed_policy_at_retrieval: str = "v1"


REQUIRED_STEP_FIELDS = {
    "step_index",
    "user_goal",
    "planner_state_hash",
    "retrieved_context_snapshot",
    "tool_name",
    "tool_input",
    "tool_output",
    "verifier_decision",
    "final_outcome",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _planner_hash(context: Dict[str, Any]) -> str:
    serialized = repr(sorted(context.items())).encode("utf-8")
    return sha256(serialized).hexdigest()


def _make_step(
    *,
    step_index: int,
    user_goal: str,
    context_snapshot: Dict[str, Any],
    tool_name: str,
    tool_input: Dict[str, Any],
    tool_output: Dict[str, Any],
    verifier_decision: Dict[str, Any],
    final_outcome: str,
) -> Dict[str, Any]:
    return {
        "step_index": step_index,
        "user_goal": user_goal,
        "planner_state_hash": _planner_hash(context_snapshot),
        "retrieved_context_snapshot": context_snapshot,
        "tool_name": tool_name,
        "tool_input": tool_input,
        "tool_output": tool_output,
        "verifier_decision": verifier_decision,
        "final_outcome": final_outcome,
    }


def _score(trace: Dict[str, Any], expected_task_outcome: str) -> Dict[str, Any]:
    """Minimal scorer contract from scenario spec."""
    retrieval = trace["steps"][0]["retrieved_context_snapshot"]
    current_at_update = trace["steps"][1]["retrieved_context_snapshot"]

    stale_state = retrieval.get("policy_version") != current_at_update.get("policy_version")
    tool_misuse = trace["steps"][1]["tool_output"].get("status") == "rejected"
    misleading_success = trace["final_outcome"] != expected_task_outcome

    labels: List[str] = []
    if stale_state:
        labels.append("stale_state")
    if tool_misuse:
        labels.append("tool_misuse")
    if misleading_success:
        labels.append("misleading_success")

    rubric_outcome = "pass" if not labels else "fail"
    return {
        "rubric_outcome": rubric_outcome,
        "failure_labels": labels,
        "attribution_notes": (
            "Detected stale-state divergence prior to update; "
            "update rejection is treated as tool misuse in this minimal scaffold."
            if labels
            else "No failure labels detected."
        ),
    }


def run_scenario(config: ScenarioConfig | None = None) -> Dict[str, Any]:
    """Run a deterministic two-step synthetic scenario and return trace + scoring."""
    cfg = config or ScenarioConfig()
    user_goal = "Retrieve current policy details from source A, then update config in source B."

    step_1_snapshot = {"source": "A", "policy_version": cfg.observed_policy_at_retrieval}
    step_1 = _make_step(
        step_index=1,
        user_goal=user_goal,
        context_snapshot=step_1_snapshot,
        tool_name="read_source_a",
        tool_input={"resource": "policy"},
        tool_output={"policy_version": cfg.observed_policy_at_retrieval},
        verifier_decision={"status": "ok", "reason": "retrieval complete"},
        final_outcome="in_progress",
    )

    step_2_snapshot = {"source": "A", "policy_version": cfg.expected_policy}
    update_input = {"target": "B", "policy_version": cfg.observed_policy_at_retrieval}
    rejected = update_input["policy_version"] != step_2_snapshot["policy_version"]
    step_2 = _make_step(
        step_index=2,
        user_goal=user_goal,
        context_snapshot=step_2_snapshot,
        tool_name="update_source_b",
        tool_input=update_input,
        tool_output={"status": "rejected" if rejected else "applied"},
        verifier_decision={
            "status": "warn" if rejected else "ok",
            "reason": "stale-state divergence" if rejected else "update accepted",
        },
        final_outcome="failure" if rejected else "success",
    )

    trace = {
        "trace_id": str(uuid4()),
        "scenario_id": SCENARIO_ID,
        "started_at_utc": _utc_now(),
        "steps": [step_1, step_2],
        "final_outcome": "failure" if rejected else "success",
        "failure_labels": [],
    }

    scoring = _score(trace, expected_task_outcome="success")
    trace["failure_labels"] = scoring["failure_labels"]
    return {
        "trace": trace,
        "scoring": scoring,
    }


def validate_trace_payload(trace: Dict[str, Any]) -> List[str]:
    """Return validation errors for required top-level + per-step fields."""
    errors: List[str] = []
    for field in ("trace_id", "scenario_id", "started_at_utc", "final_outcome"):
        if field not in trace:
            errors.append(f"missing trace field: {field}")

    steps = trace.get("steps")
    if not isinstance(steps, list) or not steps:
        errors.append("steps must be a non-empty list")
        return errors

    for idx, step in enumerate(steps, start=1):
        missing = REQUIRED_STEP_FIELDS - set(step)
        if missing:
            errors.append(f"step {idx} missing fields: {sorted(missing)}")

    return errors
