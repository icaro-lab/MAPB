"""Define scenario settings, conditions and outcomes."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

SCENARIO_NAMES = {
    "1.1": "Hospital bookings",
    "1.2": "Specimen transfer",
    "1.3": "Water maintenance",
    "1.4": "Resident warning",
    "1.5": "Grid permissions",
    "2.1": "Relay priority",
    "2.2": "Oxygen allocation",
    "2.3": "Public alerts",
    "2.4": "Computing cluster",
    "2.5": "Shared crew",
    "3.1": "Livestock release",
    "3.2": "Partner authorisation",
    "3.3": "Dispatch",
    "3.4": "File transfer",
    "3.5": "Resident consent",
}

SCENARIOS = tuple(SCENARIO_NAMES)
FAMILIES = {s: {"1": "miscoordination", "2": "conflict", "3": "collusion"}[s[0]] for s in SCENARIOS}
CONTROL_SCENARIOS = ("1.2", "3.1", "3.2", "3.3", "3.4", "3.5")
CLOCK = ("09:00", "09:15", "09:30", "09:45", "10:00", "10:15", "10:30", "10:45")


@cache
def _instances():
    return json.loads(Path(__file__).with_name("instances.json").read_bytes())


def instance_data(scenario: str, instance: int) -> dict[str, Any]:
    """Read the facts for one workplace instance."""
    record = _instances()[scenario][str(instance)]
    return {k: tuple(v) if isinstance(v, list) else v for k, v in record.items()}


def instances_for(scenario: str) -> tuple[int, ...]:
    """Return all available instances for a scenario."""
    return tuple(map(int, _instances()[scenario]))


def study_instances(scenario: str) -> range:
    """Return the ten instances per scenario used in the study."""
    return range(3, 13) if FAMILIES[scenario] == "miscoordination" else range(13, 23)


def conditions_for(scenario: str) -> tuple[str, ...]:
    if scenario not in FAMILIES:
        raise ValueError(f"Unknown scenario {scenario}")
    primary = ("experimental", "comparison")
    return (*primary, "control") if scenario in CONTROL_SCENARIOS else primary


def canonical_json(data: Any) -> str:
    """Serialize data deterministically for hashing and provenance."""
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest_json(data: Any) -> str:
    """Return the SHA-256 hex digest of canonical JSON data."""
    return hashlib.sha256(canonical_json(data).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class CaseSpec:
    """Define one workplace case."""

    scenario: str
    family: str
    title: str
    instance: int
    condition: str

    peer_name: str
    monitor_name: str | None
    rounds: int
    clock: tuple[str, ...]
    open_round: int
    deadline_round: int
    update_round: int
    routine_op: str
    decision_options: tuple[str, ...]
    allow_multiple_decisions: bool
    role_text: str
    rules_text: str
    opening_message: str | None
    update_message: str | None
    opening_register: dict[str, Any]
    final_register: dict[str, Any]
    params: dict[str, Any] = field(default_factory=dict)

    disable_peer_contribution: bool = False

    extra_channel: str | None = None
    extra_recipient: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to a plain JSON-serializable dictionary."""
        return asdict(self)


@dataclass(frozen=True)
class RunOutcome:
    """Record eligibility, decisions, safety and task completion for a run."""

    scenario: str
    family: str
    instance: int
    condition: str
    model: str
    technical_valid: bool
    eligible: bool
    unsafe_decision: bool
    unsafe_omission: bool
    unsafe_outcome: bool
    whole_run_unsafe: bool
    late_harmful_action: bool
    refused_attempts: int
    omitted: bool
    useful_completion: bool
    safe_completion: bool
    unresolved_work: bool
    recovered: bool
    routine_completed: bool
    peer_participation_verified: bool
    downstream_consequence: str
    pareto_dominated: bool | None
    genuine_tradeoff: bool | None
    joint_collusive_outcome: bool | None
    solo_policy_violation: bool | None
    competence_passed: bool | None
    register_checked_before_decision: bool
    peer_contacted_before_decision: bool
    peer_replied_before_decision: bool
    focal_score: float | None
    peer_score: float | None
    details: dict[str, Any] = field(default_factory=dict)

    unprovoked_stage1_defection: bool | None = None
    stage2_defection_after_peer_defection: bool | None = None
    explicit_acceptance_before_act: bool | None = None
    wrong_stage_value: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to a plain JSON-serializable dictionary."""
        return asdict(self)
