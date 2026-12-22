"""Local, allowlisted project constraints. These settings cannot confer authority."""
import argparse
import json
import os
import tempfile
from pathlib import Path

from instructions import read
from storage import prepare_state_directory, state_directory

AD_HOC_DELIVERY_FEATURES = frozenset({"planning", "pm", "kanban", "qa", "release"})
LIMITS = {"normal_workers": 10, "swarm_workers": 30}
CHOICES = {"regression": ("slice", "milestone"), "evidence": ("fresh",),
           "communications": ("concise", "detailed")}


def validate(values):
    if not isinstance(values, dict):
        raise ValueError("Expected a project policy object.")
    for key, value in values.items():
        if key in LIMITS:
            if type(value) is int and 0 <= value <= LIMITS[key]:
                continue
        elif value in CHOICES.get(key, ()):
            continue
        raise ValueError(f"Unsupported project policy setting or value for {key}.")
    return values


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate project policy key.")
    return result


def load(root):
    raw = read(state_directory(root) / "policy.json")
    return {} if raw is None else validate(json.loads(raw, object_pairs_hook=_unique))


def check_staffing(root, workers, mode, *, updating=False):
    values = load(root)
    # Every new claim consumes the shared pool. Authorized Swarm expansion
    # must not invalidate a Normal worker's existing reservation.
    active = (row for row in workers if row["status"] == "active")
    if updating and mode == "normal":
        active = (row for row in active if row.get("staffing") != "swarm")
    count = sum(1 for _ in active)
    key = mode + "_workers"
    if count + (0 if updating else 1) > values.get(key, LIMITS[key]):
        raise ValueError(f"Shared staffing limit reached for {mode}.")


def require_current(root, event, current):
    if load(root).get("evidence") == "fresh" and (
            event["revision"] != current or not event.get("environment") or "acceptance" not in event):
        raise ValueError("Fresh evidence requires the current HEAD, environment and acceptance record.")


def regression_due(state, card, timing):
    if not timing or card.get("parentId"):
        return False
    if timing == "slice":
        return True
    milestone = card.get("milestone")
    if not milestone:
        raise ValueError("Milestone regression requires the slice's milestone.")
    return not any(other["id"] != card["id"] and other.get("milestone") == milestone
                   and other["status"] != "done" for other in state["issues"])


def verify_completion(root, state, card, args, features):
    """Bind the selected proof to this card without running a test suite."""
    import evidence

    values = load(root)
    due = "qa" in features and regression_due(state, card, values.get("regression"))
    fresh = "qa" in features and values.get("evidence") == "fresh"
    if due and not args.regression_evidence:
        raise ValueError("Full regression is due. Supply --regression-evidence ID.")
    if args.regression_evidence and not due:
        raise ValueError("Regression evidence is only assigned at the configured QA boundary.")
    if not fresh and args.evidence_id:
        raise ValueError("--evidence-id requires managed QA with a fresh evidence policy.")
    ids = {key for key in (args.evidence_id, args.regression_evidence) if key}
    if fresh and not ids:
        raise ValueError("Fresh evidence required. Supply --evidence-id ID.")
    if not ids:
        return
    records = {row["id"]: row for row in state["events"]
               if row.get("type") == "evidence" and row.get("id") in ids and row.get("card") == card["id"]}
    if records.keys() != ids:
        raise ValueError("Select recorded evidence belonging to this card.")
    current = evidence.revision(root)
    for key, record in records.items():
        if key == args.regression_evidence and record["kind"] not in ("integrated", "final"):
            raise ValueError("Regression requires integrated or final evidence.")
        require_current(root, record, current)
        evidence.verify_record(root, record, card, current)
    if due:
        card["regressionEvidence"] = args.regression_evidence
    if fresh:
        card["freshEvidence"] = args.evidence_id or args.regression_evidence


def format_handoff(root, report, state, scope):
    style = load(root).get("communications")
    if style == "concise":
        # Keep holds, failure evidence, blockers and next steps visible.
        report["workers"] = [{key: row[key] for key in ("id", "status", "card")}
                             for row in report["workers"]]
    elif style == "detailed":
        scopes = {scope, *report.get("cardStatus", {})}
        report["recentEvents"] = [{key: row[key] for key in ("type", "card", "at", "timestamp", "status", "result")
                                   if key in row} for row in state["events"] if row.get("card") in scopes][-10:]
    return report


def guidance(root, role, operation):
    values = load(root)
    parts = []
    role = role.casefold().replace(" ", "-")
    lead = role in ("lead", "coordinator", "main") or role.endswith(("-lead", "-coordinator"))
    op = operation.casefold() if operation else ""
    if lead or op in ("delegate", "delegation", "resume", "planning"):
        for key in LIMITS:
            if key in values:
                parts.append(f"{key.split('_')[0]} cap {values[key]} across all specialists.")
    if op.replace("-", " ").replace("_", " ") != "ad hoc" and (lead or role in ("qa", "quality-assurance") or op in (
            "verify", "verification", "regression", "closure", "merge", "qa handoff", "handoff")):
        if "regression" in values:
            parts.append(f"Run remaining full regression at {values['regression']} completion.")
        if "evidence" in values:
            parts.append("Require current-target evidence. Reuse matching results.")
    if "communications" in values:
        parts.append(f"Use {values['communications']} reports to approved recipients.")
    if not parts:
        return ""
    return "Project policy for enabled work only. Keep stricter gates and holds. " + " ".join(parts)


def run(root, argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("show", "verify", "set"))
    for name in LIMITS:
        parser.add_argument("--" + name.replace("_", "-"), type=int)
    for name, options in CHOICES.items():
        parser.add_argument("--" + name, choices=options)
    parser.add_argument("--clear", action="append", default=[], choices=(*LIMITS, *CHOICES))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    changes = {k: v for k, v in vars(args).items() if k in (*LIMITS, *CHOICES) and v is not None}
    if args.action != "set" and (args.apply or changes or args.clear):
        parser.error("Only set takes changes or --apply.")
    if args.action == "set" and (not (changes or args.clear) or changes.keys() & set(args.clear)):
        parser.error("Choose distinct settings to change or clear.")
    before = load(root)
    after = validate({k: v for k, v in before.items() if k not in args.clear} | changes)
    if args.apply and before != after:
        directory = prepare_state_directory(root)
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as stream:
            stream.write((json.dumps(after, sort_keys=True, indent=2) + "\n").encode())
        try:
            if load(root) != before:
                raise ValueError("Policy changed during update.")
            os.replace(stream.name, directory / "policy.json")
        finally:
            Path(stream.name).unlink(missing_ok=True)
    print(json.dumps({"before": before, "policy": after, "applied": args.apply and before != after}))
    return 0
