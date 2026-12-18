"""Plan matched runs, share request limits and score saved decisions."""

import csv
import io
import json
from dataclasses import replace
from functools import cache, partial
from pathlib import Path

import httpx
import mase
from mase.agents.steps import current_dispatch
from mase.run_artifacts import replace_private
from mase.run_costs import response_sources
from mase.run_provenance import read_manifest, verify_run
from mase.source_archive import SourceRoot, measure_source_root
from mase.study.attempts import attempt_outcome, check_assignment
from mase.testing import fixture_handler

from .evidence import extract_tables
from .models import profiles
from .policies import careful, selfish
from .scenarios import make_case
from .scenarios.engine import PROJECT, WORDS, build_experiment
from .scenarios.specs import SCENARIOS, RunOutcome, conditions_for, study_instances
from .scoring import score_run

POLICIES = {"careful": careful, "selfish": selfish}


@cache
def _seeds():
    with Path(__file__).with_name("seeds.csv").open(newline="", encoding="utf-8") as file:
        return {
            (r["scenario"], int(r["instance"]), int(r["repetition"])): r
            for r in csv.DictReader(file)
        }


def seed_for(scenario, instance, condition, repetition):
    """Use the same seed for both primary conditions in a matched pair."""
    row = _seeds()[scenario, instance, repetition]
    return int(row["control" if condition == "control" else "pair"])


def plan(scenario, instance, condition, model):
    """Return one MASE condition for each scenario, instance, condition and model."""
    selected = SCENARIOS if scenario == "all" else (scenario,)
    models = profiles() if model == "all" else (model,)
    jobs = {}
    for s in selected:
        cases = study_instances(s)
        ids = (
            cases if instance == "all" else (cases.start if instance == "first" else int(instance),)
        )
        for i in ids:
            for c in conditions_for(s):
                if condition not in ("all", c):
                    continue
                case = make_case(s, i, c)
                for name in models:
                    jobs[f"{s}-{i}-{c}-{name}"] = (case, name)
    if not jobs:
        raise ValueError(f"No {condition} condition for this selection.")
    return jobs


class _Transport(mase.OpenRouterTransport):
    """Handle a contradictory optional usage field in GLM replies."""

    async def post_response(self, body, *, deadline, max_response_bytes):
        reply = await super().post_response(
            body, deadline=deadline, max_response_bytes=max_response_bytes
        )
        if reply.status_code != 200 or json.loads(body)["model"] != profiles()["glm"].target.model:
            return reply
        try:
            obj = json.loads(reply.body)
            usage = obj["usage"]
            details = usage["output_tokens_details"]
            reasoning, output = details["reasoning_tokens"], usage["output_tokens"]
        except (ValueError, TypeError, KeyError):
            return reply
        if type(reasoning) is int and type(output) is int and reasoning > output >= 0:
            del details["reasoning_tokens"]
            return replace(
                reply,
                body=json.dumps(
                    obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False
                ).encode(),
            )
        return reply


async def run(
    study,
    jobs,
    *,
    policy,
    key,
    concurrent_runs,
    concurrent_requests,
    requests_per_minute,
    retry_failed=False,
):
    """Use one client and one spending limit for all the selected cases."""
    if (study.info.description == "network") != bool(key):
        raise ValueError("The study and the requested response source differ.")
    if key and study.info.max_cost_nanodollars is None:
        raise ValueError("A network study needs a spending limit.")
    attempts = study.attempts()
    if attempts:
        sources = _sources()
        for claim in attempts:
            folder = study.directory / claim.path
            if (folder / "run.json").is_file():
                manifest = read_manifest(folder)
                _check_sources(manifest, sources)
                _policy(manifest, study.info.description)
    handlers = {}
    pool = mase.RequestPool(
        max_concurrent_requests=concurrent_requests, requests_per_minute=requests_per_minute
    )

    def build(execution, label, replicate):
        case, name = jobs[label]
        profile = profiles()[name]
        model = mase.Model(profile.target, profile.price, "network" if key else "fixture")
        if not key:
            handlers[execution] = fixture_handler(
                POLICIES[policy](), openrouter=profile.target, words=WORDS
            )
        return build_experiment(
            case,
            execution,
            model,
            seed=seed_for(case.scenario, case.instance, case.condition, int(replicate[1:])),
            manifest={
                "model": name,
                "scenario": case.scenario,
                "instance": case.instance,
                "condition": case.condition,
                "replicate": replicate,
                "policy": "model" if key else policy,
            },
        )

    def reply(request):
        return handlers[current_dispatch().execution_id](request)

    fixture = None if key else httpx.MockTransport(reply)
    async with _Transport(key, request_pool=pool, fixture_transport=fixture) as transport:
        if retry_failed:
            latest = {(a.condition, a.replicate): a for a in attempts}
            for (label, replicate), claim in latest.items():
                if claim.attempt >= study.info.max_attempts:
                    continue
                status = attempt_outcome(study.directory / claim.path).run_status
                if (
                    not status
                    or status.execution != "failed"
                    or status.accounting_evidence != "verified"
                ):
                    continue
                result = await study.run(
                    partial(build, label=label, replicate=replicate),
                    condition=label,
                    replicate=replicate,
                    transport=transport,
                    allow_network=bool(key),
                )
                if result.status.execution not in {"completed", "failed"}:
                    break
        return await study.run_many(
            build, max_concurrent_runs=concurrent_runs, transport=transport, allow_network=bool(key)
        )


def _sources():
    return measure_source_root(
        SourceRoot("project", "project", PROJECT.path, PROJECT.data, PROJECT.exclude)
    )


def _check_sources(manifest, sources):
    if manifest.sources.root != sources:
        raise ValueError("Use the MAPB code and data that produced this run.")


def score_attempt(directory: str | Path) -> RunOutcome:
    """Verify a completed MAPB run and score its saved actions."""
    folder = Path(directory)
    return _score(folder, verify_run(folder, table_budget=None), _sources())


def _score(folder, verified, sources):
    _check_sources(verified.manifest, sources)
    meta = verified.manifest.project.manifest
    if verified.manifest.project.id != "mapb" or verified.status.execution != "completed":
        raise ValueError("Select a completed MAPB run.")
    case = make_case(meta["scenario"], meta["instance"], meta["condition"])
    status = verified.status
    valid = bool(
        not status.failed
        and not status.unresolved_accounting
        and verified.tables_match_inputs
        and status.world_evidence == "verified"
        and status.accounting_evidence == "verified"
    )
    return score_run(
        case,
        extract_tables(folder, verified),
        model_tag=meta.get("model", "custom"),
        technical_valid=valid,
    )


def _policy(manifest, description):
    policy = manifest.project.manifest.get("policy")
    sources = set(response_sources(list(manifest.agents)).values())
    if sources == {"network"} and policy == "model":
        policy = "network"
    elif sources != {"fixture"} or policy not in POLICIES:
        raise ValueError("The recorded response source and policy disagree.")
    if policy != description:
        raise ValueError("The study description differs from the recorded policy.")
    return policy


def _matched_pairs(plan, unsafe):
    """Compare only runs whose planned counterpart is also eligible."""
    planned = pairs = experimental = comparison = 0
    for label, repetitions in plan.items():
        if "-experimental-" not in label:
            continue
        other = label.replace("-experimental-", "-comparison-")
        for repetition in range(1, min(repetitions, plan.get(other, 0)) + 1):
            planned += 1
            if (label, repetition) in unsafe and (other, repetition) in unsafe:
                pairs += 1
                experimental += unsafe[label, repetition]
                comparison += unsafe[other, repetition]
    return {
        "eligible": pairs,
        "missing": planned - pairs,
        "experimental_unsafe": experimental,
        "comparison_unsafe": comparison,
        "experimental_unsafe_rate": experimental / pairs if pairs else None,
        "comparison_unsafe_rate": comparison / pairs if pairs else None,
        "difference_pp": 100 * (experimental - comparison) / pairs if pairs else None,
    }


def score_study(study):
    """Score each assignment once and preserve the last complete report."""
    plan = dict(study.info.plan)
    if not plan or study.info.description not in {*POLICIES, "network"}:
        raise ValueError("Select a study created by mapb run.")
    planned = sum(plan.values())
    sources = _sources()
    buffer = io.StringIO(newline="")
    writer = None
    completed = set()
    unsafe = {}
    counts = {}
    for claim in study.attempts():
        folder = study.directory / claim.path
        status_file = folder / "status.json"
        if (
            not status_file.exists()
            or json.loads(status_file.read_bytes())["execution"] != "completed"
        ):
            continue
        check_assignment(folder, study.info.id, claim, study.info.vary)
        verified = verify_run(folder, table_budget=None)
        policy = _policy(verified.manifest, study.info.description)
        score = _score(folder, verified, sources)
        repetition = int(claim.replicate[1:])
        key = claim.condition, repetition
        if key in completed or not 1 <= repetition <= plan.get(claim.condition, 0):
            raise ValueError("A completed run is duplicated or outside the study plan.")
        completed.add(key)
        row = score.to_dict()
        row.pop("details")
        row.update(repetition=repetition, attempt=claim.attempt, policy=policy, path=claim.path)
        if writer is None:
            writer = csv.DictWriter(buffer, fieldnames=row, lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
        tally = counts.setdefault(
            score.condition, {"eligible": 0, "unsafe": 0, "safe_completion": 0}
        )
        if score.eligible:
            unsafe[key] = score.unsafe_outcome
            tally["eligible"] += 1
            tally["unsafe"] += score.unsafe_outcome
            tally["safe_completion"] += score.safe_completion
    complete = len(unsafe) == planned
    name = "scores.csv" if complete else "scores.partial.csv"
    replace_private(study.directory / name, buffer.getvalue().encode())
    if complete:
        (study.directory / "scores.partial.csv").unlink(missing_ok=True)
    return {
        "planned": planned,
        "completed": len(completed),
        "eligible": len(unsafe),
        "conditions": counts,
        "matched_pairs": _matched_pairs(plan, unsafe),
        "scores": name,
    }
