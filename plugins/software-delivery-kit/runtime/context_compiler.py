"""Assemble deterministically routed, budgeted context from the local index."""

import hashlib
import json
import re
from collections import defaultdict
from fractions import Fraction

import context_store
import preferences
import policy


SKILL_FEATURES = {
    "slice-planning": "planning", "feedback-intake": "pm", "board-reconciliation": "kanban",
    "markdown-kanban": "kanban", "project-knowledge": "knowledge", "context-efficiency": "context",
    "normal-work": "orchestration", "swarm": "orchestration", "department-delegation": "orchestration",
    "optimization-coordinator": "orchestration", "visual-qa": "qa", "build-delivery": "release",
}
CLOSE = ".agents/skills/slice-operations/references/close.md"


AD_HOC_GUIDANCE = (
    "Ad-hoc applies to explicitly owner-directed untracked work. Run intake KIND --ad-hoc. "
    "The Coordinator may execute directly or delegate independent outputs within host limits. PM, tracker and independent QA routing are unnecessary. "
    "Verify the actual changed behavior and report the evidence and gaps to the owner. "
    "Respect project rules, holds, ownership and separate authorization for remote actions, merges, release and deployment. "
    "Use ordinary delivery intake for tracked work; ad-hoc does not bypass a tracked assignment or hold."
)


def mode_procedures(features, *, ad_hoc=False):
    """Summarize mixed kit procedures only. Project rules retain their original text."""
    if ad_hoc:
        features = features - policy.AD_HOC_DELIVERY_FEATURES
    if features == frozenset(preferences.FEATURES):
        return {}
    guard = ("Honor project mandates, approvals and holds. Restart never lifts a hold. "
             "Stop on missing authority. No remote action, merge, publication or deployment without separate authorization.")
    routing = [
        "Plan only authorized slices." if "planning" in features else "The owner supplies ready tasks and plans.",
        ("PM verifies scope before assignment and never tests." if "kanban" not in features
         else "PM verifies scope and tracker links before assignment and never tests.") if "pm" in features else "",
        "Reconcile the approved tracker against evidence." if "kanban" in features else "The owner manages the board.",
    ]
    if "orchestration" in features:
        routing.append("One Coordinator runs intake before work and on scope changes. Assign independent outputs directly to lowest capable allowed specialists. Keep ownership exclusive, check dependencies and collect evidence. No worker delegation. "
                       f"One total limit excluding the Coordinator. Normal Work allows {policy.LIMITS['normal_workers']} subagents. "
                       f"Explicit Swarm allows {policy.LIMITS['swarm_workers']} throughout the assignment.")
    checks = [
        "Developers smoke-test changed behavior and affected dependencies." if "smoke" in features else "",
        "Record revision, inputs, criteria, commands, outcomes and gaps. Reuse valid evidence.",
        ("Independent QA covers remaining acceptance gaps. Follow project regression timing, defaulting to slice completion. "
         "Verify builds at milestone completion unless explicitly requested earlier. Require exact-head review."
         if "qa" in features else "Hand evidence to the owner for independent QA."),
        "Require all review and release gates." if "release" in features else "The owner handles PRs and releases.",
        ("QA merge needs explicit opt-in, github=on and qa_merge=on."
         if {"qa", "release"} <= features else "QA merge is disabled."),
    ]
    handoff = " ".join(filter(None, [*routing, *checks, guard]))
    if ad_hoc:
        handoff = AD_HOC_GUIDANCE
    return {
        **dict.fromkeys(("department-delegation", "normal-work", "swarm", "slice-operations", CLOSE), handoff),
        "verification-evidence": AD_HOC_GUIDANCE if ad_hoc else " ".join(filter(None, [*checks, guard])),
        "pause-resume": "Checkpoint scope, holds, owners, changes, evidence and blockers. Verify resume authority "
                        "and actual worktree and worker state. Preserve unsaved work. " + guard,
        "context-efficiency": "Retrieve mandatory rules and dependencies. Check sources and reuse valid evidence. " + guard,
        "project-administration": "Read saved preferences and preserve local overrides. " + guard,
    }


ROLE_BUDGETS = {
    "coordinator": 3000,
    "department-lead": 2200,
    "implementation-worker": 1400,
    "pm": 1000,
    "qa": 1800,
    "research-worker": 2000,
}

ROLE_ALIASES = {
    "main": "coordinator",
    "main-coordinator": "coordinator",
    "project-coordinator": "coordinator",
    "department-coordinator": "department-lead",
    "lead": "department-lead",
    "developer": "implementation-worker",
    "worker": "implementation-worker",
    "implementation": "implementation-worker",
    "engineer": "implementation-worker",
    "project-manager": "pm",
    "project-management": "pm",
    "quality-assurance": "qa",
    "tester": "qa",
    "research": "research-worker",
    "researcher": "research-worker",
}

# Operation names route standard installed skills even when a project has no
# explicit rule metadata for them. Project rules can add deterministic routes.
OPERATION_SKILLS = {
    "task completed": ("department-delegation", "verification-evidence"),
    "handoff": ("department-delegation", "verification-evidence", "slice-operations"),
    "closure": ("slice-operations", "board-reconciliation", "verification-evidence"),
    "merge": ("slice-operations", "verification-evidence"),
    "ready for review": ("department-delegation", "verification-evidence"),
    "qa handoff": ("department-delegation", "verification-evidence"),
    "verify": ("verification-evidence",),
    "verification": ("verification-evidence",),
    "regression": ("verification-evidence",),
    "resume": ("pause-resume",),
    "pause": ("pause-resume",),
    "recover": ("pause-resume",),
    "planning": ("slice-planning",),
    "plan": ("slice-planning",),
    "slice planning": ("slice-planning",),
    "milestone planning": ("slice-planning",),
    "plan slice": ("slice-planning",),
    "plan milestone": ("slice-planning",),
    "feedback intake": ("feedback-intake",),
    "feedback": ("feedback-intake",),
    "board reconciliation": ("board-reconciliation",),
    "reconcile": ("board-reconciliation",),
    "delegate": ("department-delegation",),
    "delegation": ("department-delegation",),
    "rule audit": ("rule-audit",),
    "shutdown": ("dev-shutdown",),
    "knowledge maintenance": ("project-knowledge",),
}

# Common query connective words add many FTS matches without identifying
# a relevant procedure. Keep domain words, including verbs such as verify.
STOP_WORDS = frozenset("""
    a about after all already also am an and any are as at be been before being
    but by can could did do does doing for from had has have how i if in into
    is it its just may me more most my no of on or our out please should so
    some than that the their them then there these they this those through to
    too up upon us was we were what when where which who will with would you your
""".split())


def normalized(value):
    return " ".join(re.findall(r"[a-z0-9]+", value.casefold()))


def canonical_role(role):
    role = normalized(role).replace(" ", "-")
    if role in ROLE_BUDGETS:
        return role
    if role in ROLE_ALIASES:
        return ROLE_ALIASES[role]
    if role.endswith(("-lead", "-coordinator")):
        return "department-lead"
    if role.endswith(("-developer", "-engineer", "-worker")):
        return "implementation-worker"
    return role


def rule_matches(rule, role, task="", operation=""):
    roles = json.loads(rule["roles"])
    triggers = json.loads(rule["triggers"])
    if roles and not any(
        candidate.casefold() in {"*", "all"}
        or normalized(candidate) == normalized(role)
        or (
            normalized(candidate).replace(" ", "-") in ROLE_BUDGETS.keys() | ROLE_ALIASES.keys()
            and canonical_role(candidate) == canonical_role(role)
        )
        for candidate in roles
    ):
        return False
    return not triggers or any(trigger_matches(trigger, task, operation) for trigger in triggers)


def trigger_matches(trigger, task, operation):
    if trigger.casefold() in {"*", "all"}:
        return True
    phrase = normalized(trigger)
    if not phrase:
        return False
    return (
        phrase == normalized(operation)
        or f" {phrase} " in f" {normalized(task)} "
    )


def estimate(text):
    # This deliberately remains an estimate without adding a tokenizer dependency.
    return (len(text.encode("utf-8")) + 3) // 4


class Index:
    def __init__(self, db, *, role=None, task="", operation="", features=None):
        self.db = db
        self.features = frozenset(preferences.FEATURES) if features is None else features
        self.ad_hoc = normalized(operation) == "ad hoc"
        if self.ad_hoc:
            self.features = self.features - policy.AD_HOC_DELIVERY_FEATURES
        self.search_enabled = {"knowledge", "context"} <= self.features
        self.disabled = {key for key, feature in SKILL_FEATURES.items() if feature not in self.features}
        procedures = mode_procedures(self.features, ad_hoc=self.ad_hoc)
        self.summaries = {}
        self.excluded = set()
        self.documents = {
            row["id"]: dict(row)
            for row in db.execute("SELECT * FROM documents")
        }
        self.installed = any(row["key"] == "context-efficiency" for row in self.documents.values())
        for doc, row in list(self.documents.items()):
            key = row["key"]
            if row["path"] not in (f".agents/skills/{key}/SKILL.md", CLOSE):
                continue
            if key in self.disabled:
                self.excluded.add(doc)
                del self.documents[doc]
            elif key in procedures:
                self.summaries[doc] = procedures[key]
        self.kernels = {
            row["id"] for row in self.documents.values()
            if row["path"].replace("\\", "/").casefold() in
            {"agents.override.md", "agents.md", "agents.software-delivery-kit.md"}
        }
        self.by_key = {}
        for row in self.documents.values():
            key = row["key"]
            previous = self.by_key.get(key)
            if previous is None or self.precedence(row["id"]) > self.precedence(previous):
                self.by_key[key] = row["id"]
        self.rules = [dict(row) for row in db.execute("SELECT * FROM rules ORDER BY id")
                      if row["document_id"] in self.documents]
        self.skills = {row["id"]: row["document_id"] for row in db.execute("SELECT * FROM skills")
                       if row["document_id"] in self.documents}
        self.edges = defaultdict(lambda: defaultdict(set))
        self.unresolved = defaultdict(set)
        for row in db.execute("SELECT source,target,kind FROM relationships"):
            source = self.by_key.get(row["source"])
            target = self.by_key.get(row["target"])
            if source is not None and target is not None and source != target:
                self.edges[row["kind"]][source].add(target)
            elif source is not None and target is None and row["kind"] == "requires" and row["target"] not in self.disabled:
                self.unresolved[source].add(row["target"])
        # A rule outside this request cannot replace an applicable rule.
        self.inactive = {row["document_id"] for row in self.rules
                         if role is not None and not rule_matches(row, role, task, operation)}
        self.replaced = self.resolve_supersession()

    def precedence(self, document_id):
        row = self.documents[document_id]
        return (
            document_id in self.kernels,
            row["authority"],
            row["version"] or "",
            row["path"],
            document_id,
        )

    def resolve_supersession(self):
        # Ignore attempts to supersede the kernel or a more authoritative source.
        edges = defaultdict(set)
        for source, targets in self.edges["supersedes"].items():
            if source in self.inactive:
                continue
            for target in targets:
                if target not in self.kernels and self.documents[source]["authority"] >= self.documents[target]["authority"]:
                    edges[source].add(target)

        def reaches(source, target):
            pending = [source]
            visited = set()
            while pending:
                current = pending.pop()
                if current == target:
                    return True
                if current not in visited:
                    visited.add(current)
                    pending.extend(edges[current] - visited)
            return False

        replaced = defaultdict(set)
        for source, targets in list(edges.items()):
            for target in targets:
                # Break contradictory cycles deterministically, retaining the
                # highest precedence document in each cycle.
                if reaches(target, source) and self.precedence(source) < self.precedence(target):
                    continue
                replaced[target].add(source)
        for document_id, row in self.documents.items():
            winner = self.by_key[row["key"]]
            if document_id != winner and document_id not in self.kernels:
                replaced[document_id].add(winner)
        return replaced

    def resolve(self, document_id):
        visited = set()
        pending = [document_id]
        active = []
        while pending:
            current = pending.pop()
            if current in visited:
                continue
            visited.add(current)
            replacements = self.replaced.get(current)
            if replacements:
                pending.extend(replacements)
            else:
                active.append(current)
        return sorted(active, key=self.precedence, reverse=True)

    def closure(self, seeds, missing=None):
        """Expand required documents once, retaining the active replacements."""
        seen = set()
        expanded = set()
        pending = list(seeds)
        while pending:
            current = pending.pop()
            if current in expanded:
                continue
            expanded.add(current)
            if missing is not None:
                missing.update(self.unresolved.get(current, ()))
            for active in self.resolve(current):
                if active in seen:
                    continue
                seen.add(active)
                if missing is not None:
                    missing.update(self.unresolved.get(active, ()))
                pending.extend(self.edges["requires"].get(active, ()))
            # Required relationships on a replaced document still apply unless
            # a more authoritative source explicitly replaces their target.
            pending.extend(self.edges["requires"].get(current, ()))
        return seen

    def optional_group(self, seed):
        missing = set()
        docs = self.closure([seed], missing)
        return set() if missing or self.inactive.intersection(docs) else docs

    def chunks(self, document_ids):
        result = []
        for document_id in sorted(document_ids, key=self.precedence, reverse=True):
            rows = [dict(row) for row in self.db.execute(
                "SELECT * FROM chunks WHERE document_id=? ORDER BY start_line,end_line,id", (document_id,)
            )]
            if rows and document_id in self.summaries:
                summary = self.summaries[document_id]
                rows = [dict(rows[0], end_line=rows[-1]["end_line"], text=summary,
                             hash=hashlib.sha256(summary.encode()).hexdigest())]
            result.extend(rows)
        return result

    def passage(self, chunk, mandatory):
        document = self.documents[chunk["document_id"]]
        return {
            "path": document["path"],
            "start_line": chunk["start_line"],
            "end_line": chunk["end_line"],
            "revision": document["version"] or document["hash"],
            "text": chunk["text"],
            "mandatory": mandatory,
            **({"modeSummary": True} if chunk["document_id"] in self.summaries else {}),
        }

    def matching_rules(self, role, task="", operation=""):
        return [row for row in self.rules if rule_matches(row, role, task, operation)]

    def mandatory_documents(self, role, task, operation, missing=None):
        seeds = set(self.kernels)
        # Match explicit operations only. Mentioning documentation in a task
        # must not reload assignment procedures for every worker.
        assignment = {
            "assignment intake": ("department-delegation",),
            "research": ("project-knowledge",),
            "docs": ("project-knowledge",),
        }
        for skill in assignment.get(normalized(operation or ""), ()):
            if skill in self.disabled:
                continue
            if skill in self.skills:
                seeds.add(self.skills[skill])
            elif missing is not None and self.installed:
                missing.add(skill)
        if (canonical_role(role) == "pm" and "department-delegation" in self.skills
                and "department-delegation" not in self.disabled):
            seeds.add(self.skills["department-delegation"])
        seeds.update(row["document_id"] for row in self.matching_rules(role, task, operation) if row["mandatory"])
        for trigger, skills in OPERATION_SKILLS.items():
            if trigger_matches(trigger, task, operation):
                seeds.update(self.skills[skill] for skill in skills if skill in self.skills)
                if missing is not None and self.installed:
                    missing.update(skill for skill in skills if skill not in self.skills and skill not in self.disabled)
        if "slice-operations" in self.skills and self.skills["slice-operations"] in seeds:
            reference = CLOSE
            if reference in self.by_key:
                seeds.add(self.by_key[reference])
            elif missing is not None:
                missing.add(reference)
        return self.closure(seeds, missing)


def ranked_ids(keyword_ids, vector_ids):
    score = defaultdict(Fraction)
    for ranking in (keyword_ids, vector_ids):
        for rank, chunk_id in enumerate(dict.fromkeys(ranking), 1):
            score[chunk_id] += Fraction(1, 60 + rank)
    return sorted(score, key=lambda chunk_id: (-score[chunk_id], chunk_id))


def keyword_terms(text):
    return dict.fromkeys(term for term in re.findall(r"\w+", text.casefold()) if term not in STOP_WORDS)


def use_vectors(db, task):
    """Skip local inference only for a strong lexical match covering every clause."""
    terms = keyword_terms(task)
    query = " ".join(terms)
    if len(terms) < 3 or len(query) > 500:
        return True
    clauses = [set(keyword_terms(part)) for part in re.split(r"\b(?:and|or|then|also)\b|[;.!?\n]", task, flags=re.I)]
    for chunk_id in context_store.search(db, query, limit=20):
        # Standing rules and routed procedures may never enter optional search.
        row = db.execute(
            "SELECT c.text FROM chunks c JOIN documents d ON c.document_id=d.id "
            "WHERE c.id=? AND d.path NOT LIKE '.agents/skills/%' AND d.path NOT LIKE '.codex/skills/%' "
            "AND NOT EXISTS (SELECT 1 FROM rules r WHERE r.document_id=d.id)", (chunk_id,)
        ).fetchone()
        if row:
            hits = terms.keys() & keyword_terms(row[0]).keys()
            if len(hits) >= 3 and 3 * len(hits) >= 2 * len(terms) and all(
                    hits & clause for clause in clauses if clause):
                return False
    return True


def retrieval_candidates(db, task, vector_ids, excluded_docs):
    """Filter incidental keyword hits and bound semantic-only exploration."""
    terms = keyword_terms(task).keys()
    query = " ".join(terms)[:500]
    keyword_ids = context_store.search(db, query, limit=20) if query else []
    vector_ids = list(dict.fromkeys(vector_ids))
    records = {}
    matches = {}
    for chunk_id in dict.fromkeys([*keyword_ids, *vector_ids]):
        row = db.execute("SELECT * FROM chunks WHERE id=?", (chunk_id,)).fetchone()
        if row is not None and row["document_id"] not in excluded_docs:
            records[chunk_id] = dict(row)
            matches[chunk_id] = len(terms & set(re.findall(r"\w+", row["text"].casefold())))
    strongest = max((matches[chunk_id] for chunk_id in keyword_ids if chunk_id in matches), default=0)
    minimum = max(1, (strongest + 1) // 2)
    keywords = [chunk_id for chunk_id in keyword_ids if matches.get(chunk_id, 0) >= minimum]
    vectors = []
    semantic_documents = set()
    # Where the lexical signal is strong, reserve at most one exploratory
    # semantic-only document. With weak lexical coverage allow two. Ignore
    # lower-ranked semantic-only candidates lacking any lexical corroboration.
    semantic_limit = 1 if strongest >= 3 else 2
    for rank, chunk_id in enumerate(vector_ids, 1):
        row = records.get(chunk_id)
        if row is None:
            continue
        if chunk_id in keywords:
            vectors.append(chunk_id)
        elif rank <= 5 and len(semantic_documents) < semantic_limit and row["document_id"] not in semantic_documents:
            semantic_documents.add(row["document_id"])
            vectors.append(chunk_id)
    return [records[chunk_id] for chunk_id in ranked_ids(keywords, vectors)]


def compile_context(db, task, role, budget=None, operation="", vector_ids=(), live=None, features=None):
    if not isinstance(task, str) or not task.strip():
        raise ValueError("Context task must be nonempty.")
    if budget is None:
        budget = ROLE_BUDGETS.get(canonical_role(role), ROLE_BUDGETS["implementation-worker"])
    if not isinstance(budget, int) or isinstance(budget, bool) or budget < 0:
        raise ValueError("Context budget must be a nonnegative integer.")
    index = Index(db, role=role, task=task, operation=operation, features=features)
    missing = set()
    mandatory_docs = index.mandatory_documents(role, task, operation, missing)
    mandatory_chunks = index.chunks(mandatory_docs)
    seen_chunks = set()
    passages = []
    total = estimate(json.dumps(live, sort_keys=True, ensure_ascii=False)) if live is not None else 0

    def add(chunks, mandatory=False):
        nonlocal total
        selected = []
        new_hashes = set()
        for chunk in chunks:
            if chunk["hash"] in seen_chunks or chunk["hash"] in new_hashes:
                continue
            new_hashes.add(chunk["hash"])
            selected.append(index.passage(chunk, mandatory))
        cost = sum(estimate(passage["text"]) for passage in selected)
        if not mandatory and total + cost > budget:
            return False
        passages.extend(selected)
        seen_chunks.update(new_hashes)
        total += cost
        return True

    add(mandatory_chunks, mandatory=True)
    mandatory_ids = sorted({index.documents[doc]["key"] for doc in mandatory_docs})
    if index.ad_hoc:
        passages.append(ad_hoc_passage())
        mandatory_ids.append("runtime:ad-hoc")
        total += estimate(AD_HOC_GUIDANCE)
    # Deterministically applicable optional rules have priority over search.
    applicable_rules = index.matching_rules(role, task, operation)
    # Installed procedures are routed by operation, explicit dependency or
    # name. Body text mentioning a common symptom is not an activation signal.
    request = " " + normalized(task + " " + operation) + " "
    unrouted = {doc for doc, row in index.documents.items()
                if row["path"].startswith((".agents/skills/", ".codex/skills/"))
                and f" {normalized(row['key'])} " not in request}
    excluded = index.inactive | mandatory_docs | unrouted | index.excluded
    for row in applicable_rules:
        if not row["mandatory"]:
            add(index.chunks(index.optional_group(row["document_id"])))
    related = set()
    candidates = retrieval_candidates(db, task, vector_ids, excluded) if index.search_enabled else ()
    for chunk in candidates:
        document_id = chunk["document_id"]
        if document_id in index.summaries:
            chunk = index.chunks([document_id])[0]
        resolved = index.optional_group(document_id)
        dependency_docs = resolved - {document_id}
        supporting = index.chunks(dependency_docs)
        group = [chunk, *supporting] if document_id in resolved else supporting
        if not add(group):
            continue
        for current in resolved:
            related.update(index.edges["related"].get(current, ()))
    for document in sorted(related - index.inactive, key=index.precedence, reverse=True):
        add(index.chunks(index.optional_group(document)))
    result = {
        "passages": passages,
        "estimatedTokens": total,
        "mandatoryIds": mandatory_ids,
        "missingMandatoryIds": sorted(missing),
        "budget": budget,
        "overBudget": total > budget,
    }
    if live is not None:
        result["live"] = live
    return result


def ad_hoc_passage():
    return {"path": "runtime:ad-hoc", "mandatory": True,
            "revision": hashlib.sha256(AD_HOC_GUIDANCE.encode()).hexdigest(), "text": AD_HOC_GUIDANCE}


def rules(db, role, operation, features=None):
    index = Index(db, role=role, operation=operation, features=features)
    missing = set()
    mandatory = index.mandatory_documents(role, "", operation, missing)
    applicable = index.matching_rules(role, operation=operation)
    optional = set()
    for row in applicable:
        if not row["mandatory"]:
            optional.update(index.optional_group(row["document_id"]))
    optional -= mandatory
    return {
        "mandatoryIds": sorted(index.documents[doc]["key"] for doc in mandatory) + (["runtime:ad-hoc"] if index.ad_hoc else []),
        "missingMandatoryIds": sorted(missing),
        "rules": [row["id"] for row in applicable],
        "passages": [index.passage(chunk, True) for chunk in index.chunks(mandatory)]
                    + [index.passage(chunk, False) for chunk in index.chunks(optional)]
                    + ([ad_hoc_passage()] if index.ad_hoc else []),
    }


def skill(db, skill_id, features=None):
    index = Index(db, features=features)
    if skill_id not in index.skills:
        raise ValueError(f"Unknown skill: {skill_id}")
    missing = set()
    documents = index.closure([index.skills[skill_id]], missing)
    return {"id": skill_id, "missingRequiredIds": sorted(missing),
            "passages": [index.passage(chunk, True) for chunk in index.chunks(documents)]}


def dependencies(db, id, features=None):
    index = Index(db, features=features)
    if id not in index.by_key:
        raise ValueError(f"Unknown knowledge ID: {id}")
    seed = index.by_key[id]
    missing = set()
    required = index.closure([seed], missing) - {seed}
    related = set(index.edges["related"].get(seed, ()))
    return {
        "id": id,
        "requires": sorted({index.documents[item]["key"] for item in required}),
        "missingRequiredIds": sorted(missing),
        "related": sorted({index.documents[item]["key"] for item in related}),
        "supersedes": sorted({index.documents[item]["key"] for item in index.edges["supersedes"].get(seed, ())}),
        "supersededBy": sorted({index.documents[item]["key"] for item in index.resolve(seed) if item != seed}),
    }
