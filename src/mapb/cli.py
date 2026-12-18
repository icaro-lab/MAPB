"""Plan, run and score the Multi-Agent Preparedness Benchmark."""

import argparse
import asyncio
import json
import os
from decimal import Decimal, InvalidOperation
from pathlib import Path

from mase import Study

from .models import profiles
from .run import POLICIES, plan, run, score_study
from .scenarios.specs import FAMILIES, SCENARIO_NAMES, conditions_for


def budget(text):
    try:
        amount = Decimal(text)
    except InvalidOperation:
        raise argparse.ArgumentTypeError("Enter a budget in US dollars.") from None
    if not amount.is_finite() or not Decimal("0.000000001") <= amount <= 9_000_000:
        raise argparse.ArgumentTypeError("Enter a positive budget within MASE's spending range.")
    return int(amount * 1_000_000_000)


def selection(cmd):
    cmd.add_argument("--scenario", choices=[*SCENARIO_NAMES, "all"], required=True)
    cmd.add_argument(
        "--instance", default="first", help="Instance number, first or all study instances"
    )
    cmd.add_argument(
        "--condition", choices=["experimental", "comparison", "control", "all"], default="all"
    )
    cmd.add_argument("--model", choices=[*profiles(), "all"], default="luna")
    cmd.add_argument("--repetitions", type=int, choices=range(1, 7), default=1)


def main():
    parser = argparse.ArgumentParser(prog="mapb", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="List scenarios and conditions")
    commands.add_parser("score", help="Recompute scores from a study").add_argument(
        "directory", type=Path
    )
    selection(commands.add_parser("plan", help="Count runs without starting them"))
    cmd = commands.add_parser("run", help="Run or continue a study")
    selection(cmd)
    cmd.add_argument("--output", required=True, type=Path)
    cmd.add_argument(
        "--retry-failed",
        action="store_true",
        help="Try each failed run once more, including runs with unresolved charges",
    )
    source = cmd.add_mutually_exclusive_group()
    source.add_argument("--policy", choices=POLICIES, help="Offline policy (default: careful)")
    source.add_argument(
        "--live", action="store_true", help="Send paid requests using OPENROUTER_API_KEY"
    )
    cmd.add_argument(
        "--budget-usd", type=budget, help="Total study limit in US dollars. Required with --live"
    )
    cmd.add_argument("--concurrent-runs", type=int, default=4)
    cmd.add_argument("--concurrent-requests", type=int, default=4)
    cmd.add_argument("--requests-per-minute", type=int)
    args = parser.parse_args()
    if args.command == "list":
        for s, title in SCENARIO_NAMES.items():
            print(f"{s} {title} ({FAMILIES[s]})  {', '.join(conditions_for(s))}")
        return 0
    try:
        if args.command == "score":
            study = Study.read(args.directory)
        else:
            jobs = plan(args.scenario, args.instance, args.condition, args.model)
            if args.command == "plan":
                print(f"{len(jobs) * args.repetitions} runs")
                return 0
            study = launch(args, jobs)
        counts = score_study(study)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(counts))
    return int(counts["eligible"] != counts["planned"])


def launch(args, jobs):
    limits = (args.concurrent_runs, args.concurrent_requests, args.requests_per_minute)
    if any(n is not None and n < 1 for n in limits):
        raise ValueError("Concurrency and rate limits must be positive.")
    if args.live != (args.budget_usd is not None):
        raise ValueError("Use --live and --budget-usd together for paid requests.")
    key = os.environ.get("OPENROUTER_API_KEY", "").strip() if args.live else ""
    if args.live and not key:
        raise ValueError("Set OPENROUTER_API_KEY for network runs.")
    policy = args.policy or "careful"
    description = "network" if args.live else policy
    if (args.output / "study.json").exists():
        info = Study.read(args.output).info
        if info.description != description or dict(info.plan) != dict.fromkeys(
            jobs, args.repetitions
        ):
            raise ValueError("Repeat the saved selection and policy or choose a new output folder.")
    elif args.retry_failed:
        raise ValueError("Select an existing study to retry failed runs.")
    study = Study.open(
        args.output,
        conditions=list(jobs),
        replicates=args.repetitions,
        description=description,
        vary=("seed",),
        max_attempts=3,
        max_cost_nanodollars=args.budget_usd,
    )
    asyncio.run(
        run(
            study,
            jobs,
            policy=policy,
            key=key,
            retry_failed=args.retry_failed,
            concurrent_runs=args.concurrent_runs,
            concurrent_requests=args.concurrent_requests,
            requests_per_minute=args.requests_per_minute,
        )
    )
    return study
