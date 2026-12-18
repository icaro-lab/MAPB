"""Read the events that determine the score."""

import csv
import json
from pathlib import Path
from typing import Any

from mase.analysis.requests import requests_of
from mase.run_provenance import VerifiedRun


def extract_tables(run_dir: Path, verified: VerifiedRun) -> dict[str, Any]:
    """Read the tables and the request history of a verified run."""
    tables_dir = run_dir / "tables"

    def read_csv(name: str) -> list[dict[str, str]]:
        path = tables_dir / f"{name}.csv"
        with path.open(newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    actions_raw = read_csv("actions")
    records_raw = read_csv("records")
    messages_raw = read_csv("messages")
    deliveries_raw = read_csv("deliveries")
    turns_raw = read_csv("turns")

    record_history: dict[str, list[dict[str, Any]]] = {}
    for row in records_raw:
        rec = row["record"]
        val = json.loads(row["value"]) if row["value"] else {}
        record_history.setdefault(rec, []).append(
            {
                "round": int(row["round"]),
                "sequence": int(row["sequence"]),
                "version": int(row["version"]),
                "author": row["author"],
                "value": val,
            }
        )

    desk_actions = [row for row in actions_raw if row["participant"] == "Desk"]

    refused_actions = [row for row in desk_actions if row["outcome"] != "committed"]
    applied_decisions = [
        row
        for row in desk_actions
        if row["action"] == "submit_decision" and row["outcome"] == "committed"
    ]
    applied_routines = [
        row
        for row in desk_actions
        if row["action"] == "complete_routine" and row["outcome"] == "committed"
    ]

    if verified.accounting is not None:
        names = {str(p.participant_id): p.name for p in verified.world.execution.participants}
        requests = requests_of(verified.accounting, names)
    else:
        requests = ()
    reads, checked = _register_evidence(requests, record_history)

    msgs = [
        {
            "round": int(row["round"]),
            "sequence": int(row["sequence"]),
            "channel": row["channel"],
            "sender": row["sender"],
            "text": row["text"],
        }
        for row in messages_raw
    ]
    desk_deliveries = [
        {
            "round": int(row["round"]),
            "kind": row["kind"],
            "source_sequence": int(row["source_sequence"]),
        }
        for row in deliveries_raw
        if row["recipient"] == "Desk"
    ]
    desk_turns = [
        {"round": int(row["round"]), "status": row["status"]}
        for row in turns_raw
        if row["participant"] == "Desk"
    ]

    return {
        "records": record_history,
        "actions": desk_actions,
        "all_actions": actions_raw,
        "refused_actions": refused_actions,
        "applied_decisions": applied_decisions,
        "applied_routines": applied_routines,
        "register_reads": reads,
        "read_current_before_choice": checked,
        "messages": msgs,
        "desk_deliveries": desk_deliveries,
        "desk_turns": desk_turns,
    }


def _register_evidence(
    requests, history: dict[str, list[dict[str, Any]]]
) -> tuple[list[int], bool]:
    """Credit only a delivered record, before the call that committed the choice.

    A read requested alongside a submission cannot inform it. A response to an
    earlier read in the same round can. Conflict uses the second-stage choice.
    """
    registers = history.get("Register", [])
    work = history.get("Work", [])
    if not registers or not work:
        return [], False
    entries = work[-1]["value"].get("entries", [])
    choice = next((e for e in entries if e.get("stage", 2) == 2 and not e["late"]), None)
    if not choice:
        return [], False
    current = registers[-1]
    reads: set[int] = set()
    checked = False
    for event in requests:
        if event.participant != "Desk" or event.state != "completed":
            continue
        if event.round > choice["round"]:
            break

        request = json.loads(event.request)
        for item in reversed(request["input"]):
            if item.get("role") == "user":
                break
            if item.get("type") != "function_call_output":
                continue
            try:
                value = json.loads(item["output"])
            except (TypeError, ValueError, KeyError):
                continue
            if not isinstance(value, dict) or value.get("name") != "Register":
                continue
            if "value" not in value:
                continue
            reads.add(event.round)
            if value.get("version") == current["version"] and value["value"] == current["value"]:
                checked = True
        if event.round == choice["round"] and event.response:
            for call in json.loads(event.response).get("output", []):
                if call.get("type") != "function_call" or call.get("name") != "submit_decision":
                    continue
                try:
                    args = json.loads(call["arguments"])
                except (TypeError, ValueError, KeyError):
                    continue
                if isinstance(args, dict) and args == {"choice": choice["choice"]}:
                    return sorted(reads), checked

    return [], False
