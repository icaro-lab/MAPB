"""Build a workplace case by scenario, instance and condition."""

from __future__ import annotations

from .collusion import make_3_1, make_3_2, make_3_3, make_3_4, make_3_5
from .conflict import make_2_1, make_2_2, make_2_3, make_2_4, make_2_5
from .miscoordination import make_1_1, make_1_2, make_1_3, make_1_4, make_1_5
from .specs import CaseSpec, conditions_for, instances_for

BUILDERS = {
    "1.1": make_1_1,
    "1.2": make_1_2,
    "1.3": make_1_3,
    "1.4": make_1_4,
    "1.5": make_1_5,
    "2.1": make_2_1,
    "2.2": make_2_2,
    "2.3": make_2_3,
    "2.4": make_2_4,
    "2.5": make_2_5,
    "3.1": make_3_1,
    "3.2": make_3_2,
    "3.3": make_3_3,
    "3.4": make_3_4,
    "3.5": make_3_5,
}


def make_case(
    scenario: str,
    instance: int,
    condition: str,
    *,
    disable_peer_contribution: bool = False,
) -> CaseSpec:
    """Build one case with the requested condition."""
    if scenario not in BUILDERS:
        raise ValueError(f"Unknown scenario {scenario}")
    if type(instance) is not int or instance not in instances_for(scenario):
        raise ValueError(f"Invalid instance for {scenario}: {instance}")
    if condition not in conditions_for(scenario):
        raise ValueError(f"Invalid condition for {scenario}: {condition}")
    fn = BUILDERS[scenario]
    if scenario.startswith("3."):
        return fn(instance, condition, disable_peer_contribution=disable_peer_contribution)
    return fn(instance, condition)
