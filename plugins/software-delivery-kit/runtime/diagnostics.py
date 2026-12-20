"""Read-only operational checks and optional, local aggregate counters."""
import argparse
import json
import re
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from itertools import combinations

import context
import context_store
import instructions
import knowledge
import preferences
import storage
from context_compiler import estimate
from workflow import STATUSES, _overlaps

ERRORS = (ValueError, OSError, KeyError, TypeError, AttributeError, sqlite3.Error, RecursionError)


def _tracker(root, settings, features):
    state = storage.read_state(root)
    records = state.get("coordination", {})
    cards = state["issues"] if "kanban" in features else []
    tracker = settings["tracker"] if "kanban" in features else "disabled"
    result = dict(source=tracker, initialized=storage.initialized(root),
                  counts=dict(Counter(card["status"] for card in cards)),
                  holds=[key for key, cp in records.get("checkpoints", {}).items() if cp.get("holds")])
    if tracker == "markdown":
        result["boardPresent"] = bool(instructions.read(root / "TEAMSTAQ-CARDS.md"))
    elif tracker == "linear":
        result["remote"] = "unverified"
    active = [w for w in state["workers"] if w["status"] == "active"]
    owners = records.get("assignments", {})
    ids = {c["id"] for c in cards}
    scopes = ids | set(state.get("tasks", {}))
    if len(ids) != len(cards) or set(result["counts"]) - set(STATUSES):
        raise ValueError("Invalid tracker")
    result["activeWorkers"] = len(active)
    result["unowned"] = [c["id"] for c in cards if c["status"] == "in_progress"
                         and not owners.get(c["id"], {}).get("owner")
                         and not any(w["card"] == c["id"] for w in active)]
    result["brokenLinks"] = [c["id"] for c in cards if
                             (c.get("parentId") and c["parentId"] not in ids)
                             or set(c.get("blockedBy", [])) - ids]
    done = {c["id"] for c in cards if c["status"] == "done"}
    result["orphanClaims"] = [w["id"] for w in active if w["card"] not in scopes - done]
    result["overlaps"] = [[a["id"], b["id"]] for a, b in combinations(active, 2)
                          if a["id"] == b["id"] or set(a["resources"]) & set(b["resources"])
                          or any(_overlaps(x, y) for x in a["files"] for y in b["files"])]
    return result


def _mcp(root, settings):
    if settings["mcp"] != "on":
        return dict(configuration="disabled", reachable=None)
    status = "missing"
    path = root / ".codex"
    if preferences.checked_path(path, directory=True, optional=True):
        raw = instructions.read(path / "config.toml")
        if raw and sys.version_info < (3, 11):
            status = "unverified"
        elif raw:
            import tomllib
            server = tomllib.loads(raw).get("mcp_servers", {}).get("teamstaq")
            if server is not None:
                runtime = root / ".delivery-kit/runtime/kit.py"
                args = server.get("args", [])
                status = "configured" if (
                    server.get("enabled", True) is True and server.get("command")
                    and args[-4:] == [str(runtime), "--root", str(root), "mcp"]
                    and runtime.is_file()) else "check-launch"
    return dict(configuration=status, reachable=None,
                next="Check get_index_health in the actual Coordinator chat and compare connectionId with "
                     "doctor --chat-id. If tools stay missing or stale after reconnect, fully quit and "
                     "restart Codex, reopen the same chat and retry. CLI alone cannot verify chat access.")


def health(root):
    problems = []
    result = {"issues": problems}

    def check(name, probe, action):
        try:
            result[name] = probe()
        except ERRORS:
            result[name] = {"status": "unreadable"}
            problems.append(action)
        return result[name]

    def profile():
        settings = preferences.read_preferences(storage.state_directory(root) / "preferences.json")
        if not settings:
            return {"status": "missing"}
        return dict(settings, status="saved")

    settings = check("preferences", profile, "Repair project preferences before using integrations.")
    if settings["status"] == "missing":
        problems.append("Complete project preferences before using integrations.")

    def audit():
        sources = instructions.snapshot(root)
        plan = instructions.analyze(sources, settings)
        return dict(sources=len(sources), review=len(plan["review"]), omitted=len(plan["omitted"]),
                    semanticReview=len(plan["semanticReview"]))

    plan = check("instructions", audit, "Read and repair governing instructions.")
    if not plan.get("sources", 1) or plan.get("review"):
        problems.append("Run instructions audit and resolve missing or conflicting rules with the owner.")
    if settings["status"] != "saved":
        result["status"] = "incomplete"
        return result
    features = preferences.selected_features(settings)
    tracker = check("tracker", lambda: _tracker(root, settings, features), "Inspect local state and restore valid records.")
    if tracker.get("initialized") is False:
        problems.append("Initialize project state before using the runtime.")
    if tracker.get("boardPresent") is False:
        problems.append("Restore the selected Markdown board.")
    if any(tracker.get(k) for k in ("brokenLinks", "orphanClaims", "overlaps", "unowned")):
        problems.append("Reconcile card relationships and active ownership before dispatch.")
    if tracker.get("holds"):
        problems.append("Honor recorded holds until explicit authorization to resume.")
    server = check("mcp", lambda: _mcp(root, settings), "Review local MCP configuration.")
    if server.get("configuration") in ("missing", "check-launch", "unverified"):
        problems.append("Check the project MCP launch configuration and use CLI fallback.")
    if "context" in features:
        index = check("context", lambda: context.query(root, "get_index_health", {}, readonly=True),
                      "Read governing Markdown directly and repair the local context index.")
        if index["status"] in ("missing", "empty", "stale"):
            problems.append("Read source Markdown directly until context sync and citation verification.")
    if "knowledge" in features:
        literal = check("knowledge", lambda: knowledge.index_status(root), "Review the local knowledge index.")
        if literal.get("stale"):
            problems.append("Refresh approved stale knowledge sources or read them directly.")
    result["status"] = "degraded" if problems else "ready"
    return result


def _automatic(sources, audit):
    # Restrict changes to adjacent, identical standalone declarations. Never
    # infer that two prose directives or examples have the same meaning.
    lines = {name: text.splitlines() for name, text in sources.items()}
    safe = []
    for row in audit["migration"]:
        name, n = row["path"], row["line"]
        if (n > 1 and lines[name][n - 2] == lines[name][n - 1]
                and instructions.PREFERENCE.fullmatch(lines[name][n - 1])):
            safe.append(dict(path=name, line=n))
    return safe


def _publish(root, current, target):
    if instructions.snapshot(root) != current:
        raise ValueError("Instructions changed. Preview optimization again.")
    changed = []
    try:
        for name, text in target.items():
            if text != current[name]:
                instructions.replace_source(root / name, current[name], text)
                changed.append(name)
        if instructions.snapshot(root) != target:
            raise ValueError("Instructions changed during optimization.")
    except (OSError, ValueError):
        for name in reversed(changed):
            instructions.replace_source(root / name, target[name], current[name])
        raise
    return changed


def optimize(root, budget, *, apply=False, snapshot=None, restore=None):
    directory = storage.state_directory(root)
    sources = instructions.snapshot(root)
    settings = preferences.read_preferences(directory / "preferences.json")
    if restore is not None:
        if not re.fullmatch("[0-9a-f]{64}", restore):
            raise ValueError("Invalid optimization snapshot.")
        raw = instructions.read(directory / ("optimize-" + restore + ".json"), 20 * 1024**2)
        saved = json.loads(raw or "{}")
        if (not isinstance(saved, dict) or instructions.fingerprint(saved) != restore
                or saved.get("settings") != settings or not isinstance(saved.get("sources"), dict)
                or saved["sources"].keys() != sources.keys()
                or not all(isinstance(v, str) and len(v.encode()) <= 1024**2 for v in saved["sources"].values())):
            raise ValueError("Missing or invalid optimization backup, or changed project settings.")
        old = saved["sources"]
        expected = instructions.migrate(old, _automatic(old, instructions.analyze(old, settings)))
        if sources != expected:
            raise ValueError("Instructions changed since optimization. Preserve local edits.")
        return dict(restored=_publish(root, sources, old), snapshot=restore, next="context sync")
    audit = instructions.analyze(sources, settings)
    backup = dict(sources=sources, settings=settings)
    token = instructions.fingerprint(backup)
    safe = _automatic(sources, audit) if not audit["review"] else []
    findings = []
    costs = {name: estimate(content) for name, content in sources.items()}
    total = sum(costs.values())
    if total > budget:
        findings.append(dict(path=max(costs, key=costs.get),
                             action="Move optional examples to linked references. Preserve mandatory rules and gates."))
    if not sources:
        findings.append(dict(action="Locate the governing project instructions before optimizing."))
    for row in audit["duplicates"] + audit["omitted"]:
        original = row.get("original") or row["winner"]
        findings.append(dict(path=row["path"], line=row["line"], classification=row["classification"],
                             original=dict(path=original["path"], line=original["line"]),
                             action="Compare scope and precedence before consolidating repeated guidance."))
    report = dict(estimatedInstructionTokens=total, sources=costs, budget=budget,
                  findings=findings[:30], findingsCount=len(findings), applied=False,
                  snapshot=token, automatic=safe[:30], automaticCount=len(safe),
                  conflicts=len(audit["review"]))
    if not apply:
        return report
    if snapshot != token:
        raise ValueError("Preview optimization and supply its current --snapshot.")
    if audit["review"]:
        raise ValueError("Resolve instruction conflicts before optimization.")
    if not safe:
        return report
    target = instructions.migrate(sources, safe)
    storage.prepare_state_directory(root)
    path = directory / ("optimize-" + token + ".json")
    if instructions.read(path, 20 * 1024**2) is None:
        preferences.write_atomic(path, json.dumps(backup, ensure_ascii=False))
    if json.loads(instructions.read(path, 20 * 1024**2)) != backup:
        raise ValueError("Optimization backup mismatch.")
    if preferences.read_preferences(directory / "preferences.json") != settings:
        raise ValueError("Project preferences changed. Preview optimization again.")
    changed = _publish(root, sources, target)
    report.update(applied=True, changed=changed, next="context sync",
                  estimatedAfterTokens=sum(estimate(text) for text in target.values()))
    return report


MANUAL = ("prompts", "corrections", "evidence-reused", "accurate", "inaccurate",
          "input-tokens", "output-tokens", "rework", "handoffs")
AUTO = ("requests", "cache-hits", "kernel-reuses", "live-deltas")
ESTIMATES = ("full-packet", "delivered-packet", "instructions")


def _read(path):
    if not preferences.checked_path(path, optional=True):
        return {"enabled": False, "counts": {}}
    if path.stat().st_size > 4096:
        raise ValueError("Oversized metrics")
    data = json.loads(path.read_bytes())
    if (not isinstance(data, dict) or set(data) != {"enabled", "counts"}
            or type(data["enabled"]) is not bool or not isinstance(data["counts"], dict)
            or set(data["counts"]) - set(MANUAL + AUTO + ESTIMATES)
            or any(type(v) is not int or not 0 <= v <= 2**63 - 1 for v in data["counts"].values())):
        raise ValueError("Invalid local metrics")
    return data


def _metrics(root, action, increments=None):
    path = storage.state_directory(root) / "metrics.json"
    data = _read(path)
    if action == "show" or (action == "record" and not data["enabled"]):
        return data
    if action == "add" and not data["enabled"]:
        raise ValueError("Enable local metrics before adding observations.")
    storage.prepare_state_directory(root)
    lock = path.with_suffix(".lock")
    lock.mkdir()
    try:
        data = _read(path)
        if action in ("enable", "disable"):
            data["enabled"] = action == "enable"
        elif action == "reset":
            if preferences.checked_path(path.parent / "context.db", optional=True):
                # Refuse old schemas without performing an unrelated migration.
                with closing(context_store.connect(root, readonly=True)) as db:
                    db.execute("SELECT data FROM metrics LIMIT 0")
                with closing(context_store.connect(root)) as db, db:
                    db.execute("PRAGMA secure_delete=ON")
                    db.execute("DELETE FROM metrics")
            data["counts"] = {}
        elif not data["enabled"]:
            if action == "record":
                return data
            raise ValueError("Metrics disabled")
        else:
            for key, amount in increments.items():
                value = data["counts"].get(key, 0) + amount
                if amount < 0 or value >= 2**63:
                    raise ValueError("Supply bounded nonnegative counts.")
                data["counts"][key] = value
        preferences.write_atomic(path, json.dumps(data), replace=path.exists())
        return data
    finally:
        lock.rmdir()


def enabled(root):
    try:
        return _metrics(root, "show")["enabled"]
    except ERRORS:
        return False


def record_context(root, full, delivered):
    """Best effort only. A locked or damaged counter must never prevent retrieval."""
    try:
        if not _metrics(root, "show")["enabled"]:
            return
        def cost(packet):
            return estimate(json.dumps(packet, ensure_ascii=False, separators=(",", ":")))
        _metrics(root, "record", {
            "requests": 1, "cache-hits": int(bool(delivered.get("cacheHit"))),
            "kernel-reuses": int(bool(delivered.get("kernelReused"))),
            "live-deltas": int("liveDelta" in delivered),
            "full-packet": cost(full), "delivered-packet": cost(delivered),
            "instructions": sum(estimate(p["text"]) for p in full["passages"] if p["mandatory"]),
        })
    except ERRORS:
        print("TeamStaq: local metrics unavailable. Check metrics show and writer locks.", file=sys.stderr)


def run(root, argv):
    parser = argparse.ArgumentParser(prog="kit.py")
    commands = parser.add_subparsers(dest="command", required=True)
    optimization = commands.add_parser("optimize")
    optimization.add_argument("--budget", type=int, default=1400)
    optimization.add_argument("--snapshot")
    actions = optimization.add_mutually_exclusive_group()
    actions.add_argument("--apply", action="store_true")
    actions.add_argument("--auto", action="store_true", help="Plan and apply safe duplicate cleanup once")
    actions.add_argument("--restore")
    metrics = commands.add_parser("metrics").add_subparsers(dest="action")
    for action in ("show", "enable", "disable", "reset"):
        metrics.add_parser(action)
    add = metrics.add_parser("add")
    for key in MANUAL:
        add.add_argument("--" + key, dest=key, type=int)
    args = parser.parse_args(argv)
    if args.command == "optimize":
        if args.budget <= 0:
            raise ValueError("Supply a positive estimated token budget.")
        if args.snapshot is not None and not args.apply:
            parser.error("--snapshot requires --apply")
        token = optimize(root, args.budget)["snapshot"] if args.auto else args.snapshot
        report = optimize(root, args.budget, apply=args.apply or args.auto, snapshot=token, restore=args.restore)
    else:
        increments = {k: v for k, v in vars(args).items() if k in MANUAL and v is not None}
        if args.action == "add" and not increments:
            raise ValueError("Supply observations to add.")
        data = _metrics(root, args.action or "show", increments)
        counts = data["counts"]
        report = dict(enabled=data["enabled"], observed={k: counts.get(k, 0) for k in AUTO},
                      estimatedTokens={k: counts.get(k, 0) for k in ESTIMATES},
                      reported={k: counts.get(k) for k in MANUAL if not k.endswith("-tokens")},
                      reportedModelTokens={k: counts.get(k) for k in MANUAL if k.endswith("-tokens")})
    print(json.dumps(report, indent=2))
    return 0
