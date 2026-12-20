"""Scoped Full Studio guidance. These local checks never authorize a transition."""

from graphlib import CycleError, TopologicalSorter

import context_compiler as compiler
import context_store as store
import coordination
import preferences
import workflow

# Reviewed LF and CRLF source bytes, followed by the normalized body and citation.
# Changes to the source or its chunking need a fresh review of the corresponding brief.
PINS = {
    "department-delegation": (
        "d9b182fc17ae0e01b17003a37e8a97a0169eaa5d5881110f25ca5385b5b39c7d",
        "0f2ff9327ccc8a8f033f45ec4608bfd6360cf115cdc37b3be71e6eb5013773a0",
        "77043fbda7c8e3dae3d95a32959a91db88362031c4723dd00824a1c0d133c91a", 6, 22),
    "verification-evidence": (
        "14b680c14c56ab33d659aa2c8a90608ec79e7346d841d452b626870b7d8151d0",
        "26cae06719a459f882ab73c817901bc245ccfefc6c0ae440ff42aa50672aa273",
        "578370b356663d5df63d74e8c54300804d1548c0c0ee02543cfc015302e287b5", 6, 18),
    "board-reconciliation": (
        "0d88226a13b675d8eebf1e667417dfef779fb947f6c01050e7127b831c333444",
        "0b32eacb6cd8ea3aca8f0038ee7d924cd96558921501cdec95c7b37cfc5300fd",
        "494cd7050bb07991c04688a93c8a2d27362bb3d474c86dea26c5d098f458205a", 6, 20),
    "slice-operations": (
        "eea2f1675a5901f45b72dc502b5f083d1f185a2f4be270ae30a5985addfea75b",
        "82cf2750f65c38bc80deb7e9a98f3dd8752da9db83f08f93bd5c84effad986e2",
        "3196c59556ed7b5bad62ffcb1850d5e003d0080b53fd92d58edb44613acda5cf", 6, 14),
}
ROUTES = {
    ("implementation-worker", "task completed"): ("department-delegation", "verification-evidence"),
    ("qa", "ready for review"): ("department-delegation", "verification-evidence"),
    ("coordinator", "closure"): ("slice-operations", "board-reconciliation", "verification-evidence"),
}
BRIEFS = {
    "task completed": (
        "Send PM ID and In progress on receipt. Smoke changed behavior and dependencies. Fix and recheck "
        "affected paths until pass or blocked. Send testable completion only to QA with passing smoke evidence, "
        "changed paths and gaps. Send non-testable completion with evidence to PM."),
    "ready for review": (
        "Send PM ID and In review immediately. Verify passing smoke, changed paths and gaps. Exercise only "
        "uncovered user paths and failures. Never repeat valid smoke. Send PM ID, Pass/Fail and approved "
        "evidence link for cards and release notes. Return defects to the assigned specialist. "
        "No routine Coordinator copies. Preserve scoped QA signoff."),
    "closure": (
        "Reconcile the authorized parent and entire approved board through PM against register, implementation, "
        "QA and release records. Check parent and milestone links both ways, feedback, dependencies, ownership, "
        "duplicates and abandoned claims. Preserve edits, acceptance, references and history. Remove only proven "
        "obsolete blockers. Verify current values before authorized edits and read back changes. PM batches only "
        "changed IDs and verified statuses. Require integrated acceptance and QA signoff. Review locally if GitHub "
        "off. Follow the full closure reference. Stop on gaps, changed head, missing authority or unmet gates."),
}
COMMON = (
    " Honor scope, holds, preferences and exclusive claims. Workers never delegate. PM never tests. "
    "Blockers need owner, next action and exit criteria. Before inputs change, one owner records criterion IDs, "
    "expected/actual, failures, skips, gaps, revision, source hashes (include generated/untracked), fixtures, "
    "locks, resolved dependencies, settings, tools, platform, hardware, command, report and artifact. "
    "Approved links only. No secrets. Label UI previews. Separate observations, tests and approvals. "
    "Reuse valid evidence across revisions. Verify legacy criteria against originals. Recheck only missing, "
    "conflicting or invalid coverage and affected dependents after impact analysis. Renew target gates. "
    "QA loops full regression only at project gate (default slice completion) until pass or blocked. "
    "Build at milestones or explicit request. Match artifact, inputs, tools and config. Honor clean-build gates. "
    "Builds prove no tests. Require closure rules before handoff, review or merge. Independent exact-head review, "
    "live checks, opt-in merge, separate release and deployment authority. No approval implied."
)


def route(role, operation):
    # Suffix-based compiler defaults are useful for budgets, insufficient for a substitution.
    if not role or not operation:
        return None
    key = compiler.normalized(role).replace(" ", "-")
    return ROUTES.get((compiler.ROLE_ALIASES.get(key, key), compiler.normalized(operation)))


def skill_path(key):
    return f".agents/skills/{key}/SKILL.md"


def verified_sources(db, root, role, operation):
    """Check actual installed bytes too. A document may declare an arbitrary version."""
    keys = route(role, operation)
    if not keys:
        return False
    for key in keys:
        path = skill_path(key)
        row = db.execute("SELECT hash,version FROM documents WHERE path=?", (path,)).fetchone()
        if not row or row[0] not in PINS[key][:2] or row[1] != row[0]:
            return False
        try:
            source = store.checked_path(root, path)
            text = store.read_source(source)
            # read_source accepts UTF-8 BOMs. Only the pinned unprefixed bytes qualify.
            if source.stat().st_size != len(text.encode()) or store.fingerprint(text) != row[0]:
                return False
        except (ValueError, OSError):
            return False
    return True


def reviewed_passages(passages, keys):
    selected = []
    for key in keys:
        matches = [p for p in passages if p["path"] == skill_path(key)]
        if len(matches) != 1:
            return []
        item = matches[0]
        lf, crlf, body, first, last = PINS[key]
        if (item.get("mandatory") is not True or item.get("modeSummary")
                or item.get("revision") not in (lf, crlf) or store.fingerprint(item["text"]) != body
                or (item.get("start_line"), item.get("end_line")) != (first, last)):
            return []
        selected.append(item)
    return selected


def dependency_problems(issues, rows):
    """Check the reachable prerequisite graph, including already closed cards."""
    graph = TopologicalSorter()
    remaining = list(rows)
    seen = set()
    problems = []
    while remaining:
        row = remaining.pop()
        key = row["id"]
        if key in seen:
            continue
        seen.add(key)
        dependencies = row.get("blockedBy", [])
        graph.add(key, *dependencies)
        for dependency in dependencies:
            required = issues.get(dependency)
            if not required or required.get("status") != "done":
                problems.append(f"{key}: unresolved dependency {dependency}.")
            elif dependency not in seen:
                remaining.append(required)
    try:
        graph.prepare()
    except CycleError:
        problems.append("Circular dependency in scoped prerequisites.")
    return problems


def preflight(state, scope, stage):
    issues = {row["id"]: row for row in state["issues"]}
    if len({key.casefold() for key in issues}) != len(state["issues"]):
        return ["Ambiguous card IDs."]
    card = workflow.get_card(state, scope)
    workflow.require_released(state, scope)
    closing = stage == "closure"
    if card.get("parentId") and closing:
        return ["Closure requires a parent slice."]
    rows = [card]
    if card.get("parentId"):
        ancestor = card
        while ancestor.get("parentId"):
            ancestor = workflow.get_card(state, ancestor["parentId"])
            rows.append(ancestor)
        targets = [card]
    else:
        children = workflow.packet(state, scope)["cards"]
        rows.extend(children)
        targets = children or [card]
    problems = dependency_problems(issues, rows)
    records = state.get("coordination", {})
    if closing:
        if len(rows) == 1 or card["status"] not in ("review", "done"):
            problems.append("Closure requires a reviewed parent with child cards.")
        register = coordination.register(state, scope)
        for finding in coordination.findings(state, scope, register):
            problems.extend(f"{finding['card']}: {reason}" for reason in finding["findings"])
    else:
        expected = "in_progress" if stage == "task completed" else "review"
        if not any(row["status"] == expected for row in targets):
            problems.append(f"{scope}: expected a card in {expected}.")
    active = {w["card"] for w in state["workers"] if w["status"] == "active"}
    for row in rows:
        key = row["id"]
        checkpoint = records.get("checkpoints", {}).get(key, {})
        if checkpoint.get("holds") or checkpoint.get("blocker"):
            problems.append(f"{key}: checkpoint hold or blocker.")
        if not row.get("milestone", "").strip() or row["milestone"] != card.get("milestone"):
            problems.append(f"{key}: missing or inconsistent milestone.")
        if row["status"] not in workflow.STATUSES or row["status"] == "blocked":
            problems.append(f"{key}: blocked or unknown status.")
        qa = records.get("qa", {}).get(key)
        if qa and qa.get("result") == "fail":
            problems.append(f"{key}: failed QA.")
        if closing:
            if key in active:
                problems.append(f"{key}: active worker.")
            if key != scope and row["status"] != "done":
                problems.append(f"{key}: unfinished child.")
            if (key != scope or qa is not None) and (
                    not qa or qa.get("result") != "pass" or qa.get("superseded")
                    or not isinstance(qa.get("evidence"), str) or not qa["evidence"].strip()):
                problems.append(f"{key}: missing current QA evidence.")
    return problems


def prepare(result, state, scope, role, operation, features):
    """Derive an advisory brief from a freshly verified, complete compiler packet."""
    if not scope or not role or not operation or set(features) != set(preferences.FEATURES):
        return result
    keys = route(role, operation)
    if not keys or scope in state.get("tasks", {}):
        return result
    selected = reviewed_passages(result["passages"], keys)
    if not selected:
        return result
    stage = compiler.normalized(operation)
    reasons = []
    if result.get("missingMandatoryIds"):
        reasons.append("Missing mandatory context.")
    if stage == "closure" and not any(
            p["path"] == compiler.CLOSE and p.get("mandatory") and p["text"].strip()
            and not p.get("modeSummary") for p in result["passages"]):
        reasons.append("Missing mandatory closure reference.")
    try:
        reasons.extend(preflight(state, scope, stage))
    except ValueError as exc:
        reasons.append(str(exc))
    except (KeyError, TypeError, AttributeError):
        reasons.append("Incomplete local coordination records.")
    decision = {"stage": stage, "scope": scope, "blocked": bool(reasons), "reasons": reasons}
    if reasons:
        return dict(result, decision=decision)
    brief = BRIEFS[stage] + COMMON
    kept = [p for p in result["passages"] if p not in selected]
    kept.append({"text": brief, "mandatory": True, "path": "runtime:stage-decision",
                 "revision": store.fingerprint(brief), "derivedFrom": [
                     {k: p[k] for k in ("path", "start_line", "end_line", "revision")} for p in selected]})
    total = sum(compiler.estimate(p["text"]) for p in kept)
    return dict(result, passages=kept, decision=decision, estimatedTokens=total, overBudget=total > result["budget"])
