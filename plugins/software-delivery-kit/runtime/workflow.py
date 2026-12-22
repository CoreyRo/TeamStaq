"""Local delivery cards, slice packets and worker coordination."""

import argparse
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from preferences import enabled_features, read_preferences
import policy
from storage import initialized, locked_state, read_state

STATUSES = ("backlog", "ready", "in_progress", "review", "done", "blocked")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
MAX_ROWS = 200
MAX_TEXT = 4000

# Relative tiers, resolved against owner policy and the models the host exposes.
ROUTES = {
    "mechanical": ("economy", None),
    "admin": ("economy", "project-administration"),
    "research": ("standard", "project-knowledge"),
    "docs": ("standard", "project-knowledge"),
    "code": ("standard", "verification-evidence"),
    "review": ("standard", "verification-evidence"),
    "design": ("standard", "slice-planning"),
}


def route(features, kinds, complexity="routine", *, direct=False):
    skills = []
    if "orchestration" in features and not direct:
        skills.append("department-delegation")
    if "context" in features:
        skills.append("context-efficiency")
    requires = {"project-knowledge": {"knowledge"}, "slice-planning": {"planning"},
                "verification-evidence": {"qa", "smoke"}}
    outputs = []
    for kind in kinds:
        tier, skill = ROUTES[kind]
        if skill and skill not in skills and (skill not in requires or requires[skill].intersection(features)):
            skills.append(skill)
        outputs.append({"kind": kind, "tier": tier if complexity == "routine" else complexity,
                        "effort": "low" if complexity == "routine" else "medium"})
    return {"executor": "specialist" if "orchestration" in features and not direct else "local",
            "outputs": outputs, "skills": skills}


def intake(root, state, features, args):
    scope = args.card
    if getattr(args, "ad_hoc", False):
        if scope is not None or args.verified:
            raise ValueError("Ad-hoc intake cannot be combined with --card or --verified.")
        result = route(features - policy.AD_HOC_DELIVERY_FEATURES,
                       args.kind, args.complexity, direct=True)
        holds = [key for key, checkpoint in state.get("coordination", {}).get("checkpoints", {}).items()
                 if checkpoint.get("holds")]
        return dict(result, ready=True, intake="owner", assignment="ad-hoc", heldScopes=holds)
    direct = getattr(args, "direct", False)
    if direct and (len(args.kind) != 1 or args.complexity != "routine"):
        raise ValueError("Direct delivery routing requires one routine output.")
    result = route(features, args.kind, args.complexity, direct=direct)
    if "kanban" not in features:
        if scope or args.verified:
            raise ValueError("Kanban disabled. Use the owner brief.")
        return dict(result, ready=True)
    settings = read_preferences(root / ".delivery-kit/preferences.json")
    tracker = settings["tracker"] if settings else "unconfigured"
    result.update(ready=False, tracker=tracker, intake="pm" if "pm" in features else "owner")
    if not scope or not ID.fullmatch(scope):
        return dict(result, need="verified card ID")
    if not settings:
        return dict(result, need="configure tracker")
    # Local state is a cache. Never treat an external ID or cached row as live confirmation.
    if not args.verified:
        return dict(result, need="confirm scope, links, dependencies and holds on approved tracker")
    if tracker == "markdown":
        import instructions
        board = (instructions.read(root / "TEAMSTAQ-CARDS.md") or "").replace("\r\n", "\n")
        heading = rf"^#{{2,3}}[ \t]+(?:{re.escape(scope)}|\[{re.escape(scope)}\])(?=[ \t]|$)"
        matches = list(re.finditer(heading, board, re.MULTILINE))
        if len(matches) != 1:
            return dict(result, need="one matching Markdown card")
        section = re.split(r"^#{1,3}\s", board[matches[0].end():], maxsplit=1, flags=re.MULTILINE)[0]
        statuses = re.findall(r"^- Status:[ \t]*(\S+)[ \t]*$", section, re.MULTILINE)
        if len(statuses) != 1 or statuses[0] not in ("ready", "in_progress", "review"):
            return dict(result, need="ready Markdown card")
    if any(row["id"] == scope for row in state["issues"]):
        require_released(state, scope)
        card = get_card(state, scope)
        if card["status"] in ("blocked", "done") or any(
                get_card(state, dep)["status"] != "done" for dep in card.get("blockedBy", [])):
            return dict(result, need="reconcile blocked or closed card")
    elif state.get("coordination", {}).get("checkpoints", {}).get(scope, {}).get("holds"):
        return dict(result, need="resolve explicit hold")
    return dict(result, ready=True, card=scope)


def check_routing(root):
    features = enabled_features(root)
    sample = argparse.Namespace(kind=["research", "research", "docs"], complexity="routine",
                                card=None, verified=False)
    result = intake(root, {"issues": []}, features, sample)
    if (result["ready"] != ("kanban" not in features)
            or result["executor"] != ("specialist" if "orchestration" in features else "local")
            or [item["tier"] for item in result["outputs"]] != ["standard"] * 3
            or route(features, ["mechanical"])["outputs"][0]["tier"] != "economy"):
        raise ValueError("Unexpected intake routing")
    return {"checked": True}


def require_feature(features, name):
    if name not in features:
        raise ValueError(f"{name} is disabled in this project's mode.")


def require_role(features, owner):
    role = re.sub(r"[^a-z0-9]+", " ", owner.casefold()).strip()
    roles = {"project management": "pm", "project manager": "pm", "quality assurance": "qa",
             "release management": "release", "planner": "planning"}
    matched = {roles.get(name, name) for name in ("pm", "qa", "release", "planning", "smoke", *roles)
               if f" {name} " in f" {role} "}
    for name in sorted(matched):
        require_feature(features, name)
    return matched


def now():
    return datetime.now(timezone.utc).isoformat()


def event(state, kind, card, **details):
    state["events"].append({"type": kind, "at": now(), "card": card, **details})
    # Rolling activity must never evict verification receipts referenced by a card.
    events = state["events"]
    if len(events) > 1000:
        keep_from = len(events) - 1000
        events[:keep_from] = [row for row in events[:keep_from] if row.get("type") == "evidence"]


def get_card(state, card_id):
    if not isinstance(card_id, str) or not ID.fullmatch(card_id):
        raise ValueError("Supply an exact card ID.")
    matches = [row for row in state["issues"] if row.get("id") == card_id]
    if len(matches) != 1:
        raise ValueError(f"Expected one card for {card_id}.")
    return matches[0]


def packet(state, card_id):
    parent = get_card(state, card_id)
    if parent.get("parentId") is not None:
        raise ValueError("Start and packet require an exact parent slice ID.")
    children = []
    frontier = {card_id}
    seen = {card_id}
    while frontier:
        level = [row for row in state["issues"] if row.get("parentId") in frontier]
        frontier = {row["id"] for row in level}
        if len(frontier) != len(level) or frontier & seen:
            raise ValueError("Slice hierarchy has duplicate or circular card IDs.")
        seen.update(frontier)
        children.extend(level)
    issues = {row["id"]: row for row in state["issues"]}
    blockers = []
    for row in [parent, *children]:
        if row["status"] == "done":
            continue
        if row["status"] == "blocked":
            blockers.append({"card": row["id"], "status": "blocked"})
        for dependency in row.get("blockedBy", []):
            required = issues.get(dependency)
            if required is None or required["status"] != "done":
                blockers.append({
                    "card": row["id"],
                    "dependsOn": dependency,
                    "status": required["status"] if required else "missing",
                    "withinSlice": dependency in seen,
                })
    return {"slice": parent, "cards": children, "blockers": blockers}


def _bounded(value):
    if not value.strip() or len(value) > MAX_TEXT:
        raise ValueError(f"Text must contain 1–{MAX_TEXT} characters.")
    return value.strip()


def require_released(state, card_id):
    checkpoints = state.get("coordination", {}).get("checkpoints", {})
    seen = set()
    while card_id:
        if card_id in seen:
            raise ValueError("Circular card hierarchy.")
        seen.add(card_id)
        if checkpoints.get(card_id, {}).get("holds"):
            raise ValueError(f"Explicit hold on {card_id}. Record owner authorization before resuming.")
        if card_id in state.get("tasks", {}):
            return
        card_id = get_card(state, card_id).get("parentId")


def _add(state, args):
    if not ID.fullmatch(args.id) or args.id.casefold() in {
        value.casefold() for value in [*state.get("tasks", {}), *(row["id"] for row in state["issues"])]
    }:
        raise ValueError("Use a unique card ID containing letters, digits, dots, underscores or hyphens.")
    if args.command == "task":
        task = {"id": args.id, "title": _bounded(args.title), "acceptance": _bounded(args.acceptance)}
        state.setdefault("tasks", {})[args.id] = task
        event(state, "task_added", args.id)
        return task
    parent = get_card(state, args.parent) if args.parent else {}
    dependencies = list(dict.fromkeys(args.blocked_by))
    for dependency in dependencies:
        get_card(state, dependency)
    card = {
        "id": args.id, "title": _bounded(args.title), "status": "backlog",
        "parentId": args.parent, "blockedBy": dependencies,
        "acceptance": _bounded(args.acceptance), "source": "local", "url": None,
    }
    milestone = _bounded(args.milestone) if args.milestone else parent.get("milestone")
    if milestone:
        if args.parent and milestone != parent.get("milestone"):
            raise ValueError("Use the milestone recorded on the parent.")
        card["milestone"] = milestone
    state["issues"].append(card)
    event(state, "card_added", args.id)
    return card


def _set_status(root, state, args, features):
    card = get_card(state, args.id)
    if args.value != "done" and (args.regression_evidence or args.evidence_id):
        raise ValueError("Policy evidence is only assigned on completion.")
    if card["status"] == args.value:
        return card
    if args.value in ("in_progress", "review", "done"):
        require_released(state, args.id)
    if args.value == "in_progress" and "planning" in features:
        require_milestone(state, args.id)
    if args.value == "done" and state.get("coordination", {}).get("qa", {}).get(args.id, {}).get("result") == "fail":
        raise ValueError("Resolve the failed QA result before closing this card.")
    if args.value in ("in_progress", "done"):
        unfinished = [
            dependency for dependency in card.get("blockedBy", [])
            if get_card(state, dependency)["status"] != "done"
        ]
        if args.value == "done":
            unfinished.extend(
                row["id"] for row in state["issues"]
                if row.get("parentId") == args.id and row["status"] != "done"
            )
        if unfinished:
            raise ValueError("Unfinished prerequisites or child cards: " + ", ".join(unfinished))
    if "qa" not in features and args.value == "done":
        if not args.owner_evidence or not args.owner_evidence.strip():
            raise ValueError("Owner-managed QA requires --owner-evidence to close a card.")
        card["ownerEvidence"] = _bounded(args.owner_evidence)
    else:
        if args.owner_evidence is not None:
            raise ValueError("Owner evidence is only for completion with managed QA disabled.")
        card.pop("ownerEvidence", None)
    if args.value == "done":
        policy.verify_completion(root, state, card, args, features)
    else:
        card.pop("regressionEvidence", None)
        card.pop("freshEvidence", None)
    card["status"] = args.value
    verification = state.get("coordination", {}).get("qa", {}).get(args.id, {})
    if verification.get("result") == "pass" and args.value not in ("review", "done"):
        verification["superseded"] = True
    event(state, "card_status", args.id, status=args.value)
    return card


def require_milestone(state, card_id):
    card = get_card(state, card_id)
    milestone = card.get("milestone")
    if not milestone:
        raise ValueError("Link the slice and its children to a verified milestone before implementation.")
    if card.get("parentId") and get_card(state, card["parentId"]).get("milestone") != milestone:
        raise ValueError("Reconcile the parent and child milestone before implementation.")


def _start(state, card_id):
    require_released(state, card_id)
    result = packet(state, card_id)
    parent = result["slice"]
    if parent["status"] not in ("backlog", "ready", "in_progress"):
        return {**result, "started": False, "reason": "Slice status does not allow start."}
    if not result["cards"]:
        return {**result, "started": False, "reason": "Plan child cards before starting."}
    if not parent.get("milestone") or any(
        child.get("milestone") != parent["milestone"] for child in result["cards"]
    ):
        return {**result, "started": False, "reason": "Verify the milestone on the slice and all children."}
    # Planned sequencing inside the authorized slice stays in the packet.
    if any(not blocker.get("withinSlice") for blocker in result["blockers"]):
        return {**result, "started": False, "reason": "Resolve external or explicit blockers first."}
    if any(blocker["card"] == card_id for blocker in result["blockers"]):
        return {**result, "started": False, "reason": "The parent has unfinished prerequisites."}
    if parent["status"] != "in_progress":
        parent["status"] = "in_progress"
        event(state, "slice_started", card_id)
    return {**result, "started": True}


def _project_path(root, item):
    raw = Path(item)
    if raw.is_absolute() or raw.anchor:
        raise ValueError("Use project-relative reservation paths.")
    root = Path(root).resolve(strict=True)
    path = (root / raw).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Reservation paths must stay within the project.")
    return path.relative_to(root).as_posix()


def _overlaps(left, right):
    a = Path(os.path.normcase(left))
    b = Path(os.path.normcase(right))
    return a.is_relative_to(b) or b.is_relative_to(a)


def require_direct(features):
    if "kanban" in features:
        raise ValueError("Use the managed card workflow when kanban is enabled.")


def invalidate_task(state, scope):
    state["tasks"][scope].pop("smoke", None)
    state.get("coordination", {}).get("qa", {}).pop(scope, None)


def assign_task(state, scope, features, roles):
    require_direct(features)
    require_feature(features, "orchestration")
    if "qa" in roles:
        if task_report(state, scope, features)["next"] != "qa":
            raise ValueError("Task is not ready for QA.")
    else:
        invalidate_task(state, scope)


def _claim(root, state, args, features):
    import continuity

    if not ID.fullmatch(args.id) or any(not ID.fullmatch(resource) for resource in args.resource):
        raise ValueError("Use simple IDs for workers and resources.")
    if continuity.pending(root, args.id, state=state):
        raise ValueError("Refresh the primary Coordinator before claiming work.")
    if args.id in continuity._members(root, state):
        raise ValueError("The primary Coordinator cannot claim specialist work.")
    roles = require_role(features, args.id)
    if args.department:
        if not ID.fullmatch(args.department):
            raise ValueError("Use a simple department ID.")
        roles |= require_role(features, args.department)
    if (args.staffing == "swarm") != args.swarm_authorized:
        raise ValueError("Swarm requires explicit owner authority for this assignment and --swarm-authorized.")
    policy.check_staffing(root, state["workers"], args.staffing)
    scope = args.card or args.task
    require_released(state, scope)
    if args.task:
        assign_task(state, scope, features, roles)
    else:
        require_feature(features, "kanban")
        if read_preferences(root / ".delivery-kit/preferences.json"):
            decision = intake(root, state, features, args)
            if not decision["ready"]:
                raise ValueError(decision["need"] + " before claiming work (--verified).")
        get_card(state, scope)
        if "planning" in features:
            require_milestone(state, scope)
    files = list(dict.fromkeys(_project_path(root, path) for path in args.file))
    resources = list(dict.fromkeys(resource.casefold() for resource in args.resource))
    if not files and not resources:
        raise ValueError("Reserve at least one file, directory or named resource.")
    for worker in state["workers"]:
        if worker["status"] != "active":
            continue
        if worker["id"].casefold() == args.id.casefold():
            raise ValueError("Stop the existing claim before claiming again.")
        if set(worker["resources"]) & set(resources) or any(
            _overlaps(left, right) for left in files for right in worker["files"]
        ):
            raise ValueError(f"Reservation overlaps active worker {worker['id']}.")
    worker = {
        "id": args.id, "card": scope, "status": "active", "files": files,
        "resources": resources, "updatedAt": now(), "summary": _bounded(args.summary),
        "staffing": args.staffing,
    }
    if args.department:
        worker["department"] = args.department
    state["workers"] = [row for row in state["workers"] if row["id"] != args.id]
    state["workers"].append(worker)
    event(state, "worker_claimed", scope, worker=args.id)
    return dict(worker, routing=route(features, args.kind, args.complexity))


def _worker_update(root, state, args, features):
    import continuity

    for worker in state["workers"]:
        if worker["id"] == args.id and worker["status"] == "active":
            if args.action != "stop":
                if continuity.pending(root, args.id, state=state):
                    raise ValueError("Refresh the primary Coordinator before updating work.")
                if args.id in continuity._members(root, state):
                    raise ValueError("Stop and reclaim work with a specialist ID.")
                department = worker.get("department")
                if department:
                    require_role(features, department)
                policy.check_staffing(root, state["workers"], worker.get("staffing", "normal"), updating=True)
                require_released(state, worker["card"])
                require_role(features, args.id)
                if worker["card"] in state.get("tasks", {}):
                    require_direct(features)
                else:
                    require_feature(features, "kanban")
            worker["summary"] = _bounded(args.summary)
            worker["updatedAt"] = now()
            if args.action == "stop":
                worker["status"] = "stopped"
            event(state, f"worker_{args.action}", worker["card"], worker=args.id, summary=worker["summary"])
            return worker
    raise ValueError("Expected an active worker claim.")


def task_report(state, task_id, features):
    task = state["tasks"][task_id]
    qa = state.get("coordination", {}).get("qa", {}).get(task_id)
    workers = [worker for worker in state["workers"] if worker["card"] == task_id]
    held = state.get("coordination", {}).get("checkpoints", {}).get(task_id, {}).get("holds", [])
    if held:
        next_step = "hold"
    elif "kanban" in features or "orchestration" not in features:
        next_step = "owner"
    elif any(worker["status"] == "active" for worker in workers):
        next_step = "implementation"
    elif "smoke" in features and "smoke" not in task:
        next_step = "smoke"
    elif task.get("smoke", {}).get("result") == "fail" or (qa and qa["result"] == "fail"):
        next_step = "blocked"
    elif "qa" in features and not qa:
        next_step = "qa"
    else:
        next_step = "owner"
    return {"task": task, "workers": workers, "holds": held, "qa": qa, "next": next_step}


def handoff(state, card_id):
    result = packet(state, card_id)
    card_ids = {card_id, *(row['id'] for row in result['cards'])}
    workers = [worker for worker in state["workers"] if worker["card"] in card_ids]
    return {
        "slice": card_id,
        "status": result["slice"]["status"],
        "acceptance": result["slice"]["acceptance"],
        "cardStatus": {row["id"]: row["status"] for row in result["cards"]},
        "blockers": result["blockers"],
        "workers": [worker for worker in workers[:-10] if worker["status"] == "active"] + workers[-10:],
    }


def summary(state):
    return {
        "counts": {status: sum(row["status"] == status for row in state["issues"]) for status in STATUSES},
        "issues": [
            {key: row.get(key) for key in ("id", "title", "status", "parentId")}
            for row in state["issues"][:MAX_ROWS]
        ],
        "truncated": len(state["issues"]) > MAX_ROWS,
    }


def register(parsers):
    check = parsers.add_parser("intake", help="Check assignment routing before execution")
    check.add_argument("kind", choices=tuple(ROUTES), nargs="+")
    check.add_argument("--complexity", choices=("routine", "hard", "critical"), default="routine")
    check.add_argument("--ad-hoc", action="store_true",
                       help="Owner-directed untracked work, with direct execution and scoped verification")
    check.add_argument("--direct", action="store_true",
                       help="Execute one routine delivery output directly while retaining delivery gates")
    check.add_argument("--card")
    check.add_argument("--verified", action="store_true",
                       help="Attest live approved tracker scope, links, dependencies and holds were checked")
    for name, help_text in (
        ("status", "summarize the local tracker"),
        ("activity", "show recent activity and claims"),
        ("packet", "read a slice and its prerequisites"),
        ("start", "start one exact parent slice"),
        ("handoff", "summarize one slice for handoff"),
    ):
        cli = parsers.add_parser(name, help=help_text)
        if name in ("packet", "start", "handoff"):
            cli.add_argument("id")
    task = parsers.add_parser("task", help="coordinate an owner-ready task").add_subparsers(dest="action", required=True)
    ready = task.add_parser("add")
    ready.add_argument("id")
    ready.add_argument("--title", required=True)
    ready.add_argument("--acceptance", required=True)
    smoke = task.add_parser("smoke")
    smoke.add_argument("id")
    smoke.add_argument("result", choices=("pass", "fail"))
    smoke.add_argument("--evidence", required=True)
    card = parsers.add_parser("card", help="manage local cards").add_subparsers(dest="action", required=True)
    add = card.add_parser("add")
    add.add_argument("id")
    add.add_argument("--title", required=True)
    add.add_argument("--acceptance", required=True)
    add.add_argument("--parent")
    add.add_argument("--milestone", help="milestone reference inherited from the parent when omitted")
    add.add_argument("--blocked-by", action="append", default=[])
    change = card.add_parser("status")
    change.add_argument("id")
    change.add_argument("value", choices=STATUSES)
    change.add_argument("--owner-evidence", help="owner-confirmed QA evidence for an externally verified card")
    change.add_argument("--regression-evidence", help="recorded integrated or final evidence ID when due")
    change.add_argument("--evidence-id", help="recorded evidence ID under fresh evidence policy")
    workers = parsers.add_parser("worker", help="reserve and release work").add_subparsers(dest="action", required=True)
    claim = workers.add_parser("claim")
    claim.add_argument("id")
    claim.add_argument("--verified", action="store_true", help="Confirm live tracker check for this card")
    claim.add_argument("--kind", choices=tuple(ROUTES), nargs="+", default=["code"])
    claim.add_argument("--complexity", choices=("routine", "hard", "critical"), default="routine")
    claim.add_argument("--department", help="Optional specialist role for feature checks")
    claim.add_argument("--staffing", default="normal", choices=("normal", "swarm"))
    claim.add_argument("--swarm-authorized", action="store_true",
                       help="Confirm existing owner activation for this assignment only")
    scope = claim.add_mutually_exclusive_group(required=True)
    scope.add_argument("--card")
    scope.add_argument("--task")
    claim.add_argument("--file", action="append", default=[])
    claim.add_argument("--resource", action="append", default=[])
    claim.add_argument("--summary", required=True)
    for action in ("update", "stop"):
        change = workers.add_parser(action)
        change.add_argument("id")
        change.add_argument("--summary", required=True)


def execute(root, args):
    features = enabled_features(root)
    if args.command == "intake":
        if not initialized(root):
            raise ValueError("Initialize the project first.")
        return intake(root, read_state(root), features, args)
    if args.command in ("card", "status", "packet", "start"):
        require_feature(features, "kanban")
    if args.command == "start":
        require_feature(features, "planning")
    if args.command == "worker" and args.action != "stop":
        require_feature(features, "orchestration")
    if args.command == "task":
        require_feature(features, "orchestration")
        require_direct(features)
        if args.action == "smoke":
            require_feature(features, "smoke")
    if args.command in ("status", "packet", "handoff", "activity"):
        state = read_state(root)
        if args.command == "status":
            return summary(state)
        if args.command == "packet":
            return packet(state, args.id)
        if args.command == "handoff":
            if args.id in state.get("tasks", {}):
                return policy.format_handoff(root, task_report(state, args.id, features), state, args.id)
            require_feature(features, "kanban")
            return policy.format_handoff(root, handoff(state, args.id), state, args.id)
        return {"events": state["events"][-30:], "workers": state["workers"][-30:]}
    if not initialized(root):
        raise ValueError("Initialize the project with kit.py init first.")
    with locked_state(root) as state:
        if args.command == "start":
            return _start(state, args.id)
        if args.command == "task":
            if args.action == "add":
                return _add(state, args)
            require_released(state, args.id)
            if any(row["status"] == "active" and row["card"] == args.id for row in state["workers"]):
                raise ValueError("Stop active workers before recording smoke evidence.")
            invalidate_task(state, args.id)
            state["tasks"][args.id]["smoke"] = {
                "result": args.result, "evidence": _bounded(args.evidence), "at": now(),
            }
            event(state, "task_smoke", args.id, result=args.result)
            return task_report(state, args.id, features)
        if args.command == "card":
            return _add(state, args) if args.action == "add" else _set_status(root, state, args, features)
        if args.command == "worker" and args.action == "claim":
            return _claim(root, state, args, features)
        return _worker_update(root, state, args, features)
