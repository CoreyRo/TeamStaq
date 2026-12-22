"""Local operational context. Markdown owns policy, state.json owns execution."""
import argparse
import hashlib
import json
import os
import re
import time
from functools import lru_cache
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import context_compiler as compiler
import context_store as store
import context_decisions
import context_delta
import instructions
import policy
import coordination
import preferences
from storage import read_state, state_directory


def string(limit=128):
    return {"type": "string", "minLength": 1, "maxLength": limit}


TOOLS = {
    "get_context": ("Compile applicable rules, dependencies and cited passages for a task.", {
        "task": string(2000), "role": string(), "budget": {"type": "integer", "minimum": 1, "maximum": 64000},
        "operation": string(), "scope": string(), "retained": string(64),
        "recipient": string(), "live_receipt": string(64),
        "delivery": {"type": "string", "enum": ["auto", "full", "compact"], "maxLength": 10},
        "retrieval": {"type": "string", "enum": ["adaptive", "hybrid", "keyword"], "maxLength": 10},
    }),
    "get_rules": ("Resolve required rules for a role and operation.", {"role": string(), "operation": string()}),
    "get_skill": ("Retrieve a specific procedure by ID.", {"skill_id": string()}),
    "search_knowledge": ("Find approved passages. Optional window '2' for narrow facts, '8' for context, "
                         "or next cursor. Resolve hits via sources[hit.source].", {
        "query": string(500), "detail": {"type": "string", "enum": ["adaptive", "full"], "maxLength": 8},
        "window": string(32)}),
    "get_dependencies": ("Resolve explicit dependencies by document ID.", {"id": string()}),
    "get_changes_since": ("Compare a saved slice checkpoint with current local assignments.", {"checkpoint": string()}),
    "get_evidence": ("Read verification references for one local scope.", {"scope": string()}),
    "get_index_health": ("Check local context freshness and schema.", {}),
}
OPTIONAL = {"get_context": {"budget", "operation", "scope", "retained", "recipient", "live_receipt", "delivery", "retrieval"},
            "search_knowledge": {"detail", "window"}}
MANAGED_SKILLS = (
    "department-delegation", "normal-work", "swarm", "markdown-kanban", "optimization-coordinator",
    "project-administration", "project-knowledge", "slice-operations", "teamstaq-update", "verification-evidence",
    "context-efficiency", "slice-planning", "feedback-intake", "board-reconciliation", "pause-resume", "dev-shutdown", "rule-audit",
    "visual-qa", "ui-consistency", "accessibility", "performance-budget", "build-delivery", "installer-verification", "data-migration", "asset-provenance",
)
KERNEL = instructions.FILES


def defaults(root):
    # Discover only kit-owned names from the installed plugin, never arbitrary hidden folders.
    paths = [name for name in KERNEL if (root / name).is_file()]
    directory = state_directory(root) / "plugin" / "skills"
    if directory.is_dir():
        for name in MANAGED_SKILLS:
            path = Path(".agents", "skills", name, "SKILL.md")
            if (root / path).is_file() and (directory / name / "SKILL.md").is_file():
                paths.append(path.as_posix())
    close = ".agents/skills/slice-operations/references/close.md"
    if ".agents/skills/slice-operations/SKILL.md" in paths and (root / close).is_file():
        paths.append(close)
    return paths


def initialize(root):
    with closing(store.connect(root)) as db:
        return refresh(db, root)


def indexed(db):
    return [row[0] for row in db.execute("SELECT path FROM documents ORDER BY path")]


def refresh(db, root, paths=None, model_dir=None, *, verify_all=False):
    previous = indexed(db)
    if paths is None:
        paths = previous
    selected = list(dict.fromkeys([*defaults(root), *paths]))
    if not selected:
        raise ValueError("No approved context sources. Supply reviewed Markdown paths.")
    if any(not (root / path).is_file() for path in paths):
        raise ValueError("Missing reviewed source. Confirm the complete updated allowlist before pruning.")
    result = store.sync(db, root, selected, verify_all=verify_all)
    snapshots = read_state(root).get("coordination", {}).get("checkpoints", {})
    with db:
        db.execute("DELETE FROM checkpoints")
        db.executemany("INSERT INTO checkpoints(id,data) VALUES (?,?)",
                       [(key, json.dumps(val)) for key, val in snapshots.items()])
    if model_dir:
        import context_vectors as vectors
        count = vectors.sync_vectors(db, model_dir)
        result = {"index": result, "embeddingsAdded": count, "model": vectors.model_key(model_dir)}
    return result


def evidence(state, scope):
    if scope in state.get("tasks", {}):
        return {"smoke": state["tasks"][scope].get("smoke")}
    ids = {scope, *(row["id"] for row in state["issues"] if row.get("parentId") == scope)}
    return {"records": [{key: row.get(key) for key in ("id", "card", "kind", "revision", "summary", "criteria")}
                        for row in state["events"] if row.get("type") == "evidence" and row["card"] in ids],
            "qa": {key: val for key, val in state.get("coordination", {}).get("qa", {}).items() if key in ids}}


def live_context(state, scope, *, linear=False):
    checkpoints = state.get("coordination", {}).get("checkpoints", {})
    if not scope:
        return {"heldScopes": [key for key, cp in checkpoints.items() if cp.get("holds")]}
    cards = {c["id"]: c for c in state["issues"]}
    parent = scope
    seen = set()
    while cards.get(parent, {}).get("parentId"):
        if parent in seen:
            raise ValueError("Circular card hierarchy.")
        seen.add(parent)
        parent = cards[parent]["parentId"]
    # A Linear issue need not have a local mirror. Never manufacture a local
    # card or infer permission to dispatch from the absence of a register.
    external_only = linear and scope not in cards and scope not in state.get("tasks", {})
    rows = [] if external_only else coordination.register(state, parent, [scope] if parent != scope else None)
    cp = checkpoints.get(scope, {})
    result = {"scope": scope, "register": rows, "evidence": evidence(state, scope),
              "checkpoint": {k: cp[k] for k in ("holds", "next", "changes", "blocker", "approval") if k in cp}}
    if linear:
        # Checkpoints survive delta delivery. Local rows cannot verify Linear.
        result["checkpoint"]["required"] = "Verify in Linear before dispatch"
        if external_only:
            del result["register"]
            if not any(result["evidence"].values()):
                del result["evidence"]
            held = [key for key, cp in checkpoints.items() if key != scope and cp.get("holds")]
            if held:
                result["heldScopes"] = held
    ancestors = (seen | {parent}) - {scope}
    inherited = {k: checkpoints[k]["holds"] for k in sorted(ancestors) if checkpoints.get(k, {}).get("holds")}
    if inherited:
        result["checkpoint"]["inheritedHolds"] = inherited
    if scope in state.get("tasks", {}):
        task = state["tasks"][scope]
        result["task"] = {k: task[k] for k in ("id", "title", "acceptance")}
    return result


@lru_cache(maxsize=1)
def compiler_identity():
    digest = hashlib.sha256()
    for module in (compiler, store, context_decisions, instructions):
        digest.update(Path(module.__file__).read_bytes())
    return digest.hexdigest()


def validated_context(result):
    if result.get("missingMandatoryIds"):
        raise ValueError("Missing required context: " + ", ".join(result["missingMandatoryIds"]))
    return result


def deliver_context(result, root, role, scope=None, retained=None, features=()):
    """Only omit an acknowledged, identical kernel. Always cache the full packet."""
    kernel = [p for p in result["passages"] if p["path"] in KERNEL and p["mandatory"]]
    if not kernel:
        return result
    identity = [str(root.resolve()), role, scope, kernel, sorted(features)]
    receipt = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    if retained != receipt:
        return dict(result, kernelReceipt=receipt)
    return dict(result, kernelReused=True,
                passages=[p for p in result["passages"] if p not in kernel])


def compact_citations(result):
    """Use a heading once for each column. Leave nonstandard passages intact."""
    sources, rows = [], []
    for passage in result["passages"]:
        if passage.keys() != {"path", "revision", "start_line", "end_line", "mandatory", "text"}:
            rows.append(passage)
            continue
        source = [passage["path"], passage["revision"]]
        if source not in sources:
            sources.append(source)
        rows.append([sources.index(source), passage["start_line"], passage["end_line"],
                     passage["mandatory"], passage["text"]])
    compact = dict(result, sources=sources, passages=rows,
                   columns="source index (path,revision),start_line,end_line,mandatory,text")
    return compact if len(json.dumps(compact)) < len(json.dumps(result)) else result


def _deliver_live(db, result, identity, ack, readonly, session):
    # The read-only MCP transport uses a private, bounded in-memory session.
    # The CLI can reuse its existing local SQLite cache. Never send old values.
    previous = None
    if ack:
        if readonly:
            previous = session.get(ack) if session is not None else None
        else:
            row = db.execute("SELECT value FROM retrieval_cache WHERE key=?", ("live:" + ack,)).fetchone()
            if row:
                try:
                    previous = json.loads(row[0])
                except (ValueError, TypeError):
                    pass
    live = result["live"]
    payload, receipt = context_delta.deliver(live, previous, identity, ack)
    saved = json.dumps(live, separators=(",", ":"))
    if len(saved) <= 262144:
        if readonly and session is not None:
            session[receipt] = live
            while len(session) > 16:
                session.pop(next(iter(session)))
        elif not readonly:
            with db:
                db.execute("INSERT OR REPLACE INTO retrieval_cache(key,value) VALUES (?,?)",
                           ("live:" + receipt, saved))
                db.execute("DELETE FROM retrieval_cache WHERE rowid NOT IN "
                           "(SELECT rowid FROM retrieval_cache ORDER BY rowid DESC LIMIT 64)")
    out = dict(result, liveReceipt=receipt)
    if "base" in payload:
        del out["live"]
        out["liveDelta"] = payload
    return out


def project_rules(result, root, role, operation):
    resolved = instructions.resolve(result, root)
    guidance = policy.guidance(root, role, operation)
    if not guidance:
        return resolved
    passage = {"path": "runtime:project-policy", "mandatory": True,
               "revision": store.fingerprint(guidance), "text": guidance}
    return dict(resolved, passages=[*resolved["passages"], passage],
                mandatoryIds=[*resolved["mandatoryIds"], "runtime:project-policy"])


def compile_task(db, root, args, model_dir, readonly, features, session=None):
    args = dict(args)
    retained = args.pop("retained", None)
    delivery = args.pop("delivery", "auto")
    strategy = args.get("retrieval", "adaptive")
    if delivery not in ("auto", "full", "compact") or strategy not in ("adaptive", "hybrid", "keyword"):
        raise ValueError("Unknown delivery or retrieval setting.")
    scope, role, op = args.get("scope"), args["role"], args.get("operation", "")
    if compiler.normalized(op) == "ad hoc" and scope:
        raise ValueError("Ad-hoc context cannot be combined with a tracked scope.")
    recipient, ack = args.pop("recipient", None), args.pop("live_receipt", None)
    if ack and (not recipient or not scope):
        raise ValueError("Live receipts require a recipient and scope.")
    start = time.perf_counter()
    state = read_state(root)
    refresh = None
    if recipient and state.get("continuity"):
        import continuity
        roster_snapshot = continuity._revision_inputs(root)
        refresh = continuity.delivery(root, state, recipient, features, snapshot=roster_snapshot)
        if refresh:
            retained = ack = None
            delivery = "full"
    settings = preferences.read_preferences(state_directory(root) / "preferences.json")
    linear = bool("kanban" in features and settings and settings["tracker"] == "linear")
    live = live_context(state, scope, linear=linear)
    if strategy == "keyword" or (strategy == "adaptive" and model_dir and not compiler.use_vectors(db, args["task"])):
        model_dir = None
    model = None
    if model_dir:
        import context_vectors as vectors
        model = vectors.model_key(model_dir)
    manifest = [tuple(row) for row in db.execute("SELECT path,hash FROM documents ORDER BY path")]
    implementation = compiler_identity()
    identity = [implementation, args, live, manifest, model, sorted(features)]
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    cached = db.execute("SELECT value FROM retrieval_cache WHERE key=?", (key,)).fetchone()
    if cached:
        try:
            result = json.loads(cached[0])
            if not isinstance(result, dict) or not {"mandatoryIds", "passages", "ranking", "estimatedTokens"} <= result.keys():
                cached = None
        except (ValueError, TypeError):
            cached = None
    if not cached:
        ranked = vectors.search_vectors(db, args["task"], model_dir) if model else []
        result = compiler.compile_context(db, args["task"], args["role"], args.get("budget"),
                                          args.get("operation", ""), vector_ids=ranked, live=live, features=features)
        result["ranking"] = ("hybrid" if ranked else "fts5") if {"knowledge", "context"} <= features else "mandatory"
    validated_context(result)
    result["cacheHit"] = bool(cached)
    # Cache only complete packets. Apply fresh state decisions even on cache hits.
    complete = result
    result = project_rules(result, root, role, op)
    if result is not complete:
        result["estimatedTokens"] -= sum(compiler.estimate(p["text"]) for p in complete["passages"]) - sum(
            compiler.estimate(p["text"]) for p in result["passages"])
        result["overBudget"] = result["estimatedTokens"] > result["budget"]
    if refresh:
        result = dict(result, refreshRequired=True, refresh=refresh)
    if (delivery != "full" and scope and not linear and scope not in state.get("tasks", {})
            and context_decisions.verified_sources(db, root, role, op)):
        result = context_decisions.prepare(result, state, scope, role, op, features)
    metric = {"estimatedTokens": result["estimatedTokens"], "cacheHit": bool(cached),
              "latencyMs": round((time.perf_counter() - start) * 1000, 3),
              "mandatoryCount": len(result["mandatoryIds"]), "ranking": result["ranking"]}
    if not readonly:
        with db:
            if not cached and (not model or result["ranking"] == "hybrid"):
                db.execute("INSERT OR REPLACE INTO retrieval_cache(key,value) VALUES (?,?)", (key, json.dumps(complete)))
                db.execute("DELETE FROM retrieval_cache WHERE rowid NOT IN "
                           "(SELECT rowid FROM retrieval_cache ORDER BY rowid DESC LIMIT 64)")
            import diagnostics
            if diagnostics.enabled(root):
                db.execute("INSERT INTO metrics(data) VALUES (?)", (json.dumps(metric),))
                db.execute("DELETE FROM metrics WHERE rowid NOT IN (SELECT rowid FROM metrics ORDER BY rowid DESC LIMIT 500)")
    out = result
    if delivery != "full" and not result.get("decision", {}).get("blocked"):
        version = [implementation, settings, policy.load(root), [item for item in manifest
                   if item[0] in KERNEL or item[0].startswith((".agents/skills/", ".codex/skills/"))]]
        if recipient and state.get("continuity"):
            version.append(roster_snapshot[0])
        revision = store.fingerprint(json.dumps(version, sort_keys=True))
        binding = [*features, "workflow:" + revision]
        out = deliver_context(result, root, role, scope, retained, [*binding, "worker:" + (recipient or "")])
        if recipient and scope and "register" in live:
            identity = [str(root.resolve()), scope, role, sorted(binding), recipient]
            out = _deliver_live(db, dict(out, workflowRevision=revision), identity, ack, readonly, session)
        if delivery == "compact":
            out = compact_citations(out)
    if not readonly:
        diagnostics.record_context(root, complete, out)
    return out


def verify_mode_sources(db, root, features, *, ad_hoc=False):
    """Never silently suppress owner edits when filtering installed procedures."""
    if ad_hoc:
        features = features - policy.AD_HOC_DELIVERY_FEATURES
    affected = set(compiler.mode_procedures(features, ad_hoc=ad_hoc))
    affected.update(key for key, feature in compiler.SKILL_FEATURES.items() if feature not in features)
    if not affected:
        return
    paths = {f".agents/skills/{key}/SKILL.md" for key in affected} | {compiler.CLOSE}
    for path, digest in db.execute("SELECT path,hash FROM documents"):
        if path not in paths:
            continue
        mirror = store.checked_path(root, Path(".delivery-kit", "plugin", *Path(path).parts[1:]))
        if mirror.is_file():
            installed = store.read_source(mirror)
            if store.fingerprint(installed) == digest:
                continue
            local = store.read_source(store.checked_path(root, path))
            if local.replace("\r\n", "\n") == installed.replace("\r\n", "\n"):
                continue
        raise ValueError(f"Managed procedure differs from its installed mirror or mirror is missing: {path}. "
                         "Read the governing Markdown and reconcile local edits before mode filtering.")


HIT_MARKER = "\x1f"


def _excerpt(marked, passage):
    """Keep a contiguous citation covering all FTS hits and their Markdown blocks."""
    text = passage["text"]
    if len(text) < 300 or any(token in text for token in (HIT_MARKER, "```", "~~~", "\x00")):
        return passage
    lines = text.split("\n")
    hits = [i for i, line in enumerate(marked.split("\n")) if HIT_MARKER in line]
    if not hits or lines[hits[0]].startswith("#") or marked.replace(HIT_MARKER, "") != text:
        return passage
    first, last = hits[0], hits[-1]
    while first and lines[first - 1].strip() and not lines[first].startswith(("- ", "* ")):
        first -= 1
    while last + 1 < len(lines) and lines[last + 1].strip() and not lines[last + 1].startswith(("- ", "* ")):
        last += 1
    body = "\n".join(lines[first:last + 1])
    heading = lines[0] if first and lines[0].startswith("#") else ""
    outside = "\n".join(lines[:first] + lines[last + 1:])
    if (len(outside) < len(heading) + 160 or
            any(line.rstrip().endswith(":") for line in outside.splitlines()) or
            re.search(r"\b(?:except\w*|unless|however|override\w*|never|not|cannot|must|only|instead|"
                      r"warning|caveat|deprecated|supersed\w*|provisional|revisit|requires?|forbidden|"
                      r"disabled|excluded|obsolete|without permission|do not)\b",
                      outside, re.I)):
        return passage
    result = dict(passage, text=body, start_line=passage["start_line"] + first,
                  end_line=passage["start_line"] + last, excerpt=True)
    if heading:
        result["heading"] = heading
    return result


def _page(results, query, detail, window):
    """Page the already filtered ranking, keeping path and revision once per source."""
    if not isinstance(window, str) or not re.fullmatch(r"[1-8](?:\.[1-7]\.[0-9a-f]{20})?", window):
        raise ValueError("Use a window of 1 to 8 or the previous next cursor.")
    size = int(window[0])
    start = 0
    if len(window) > 1 or len(results) > size:
        # Bind continuation to the exact visible results, including mode summaries.
        packed = json.dumps([query, detail, results], sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(packed.encode()).hexdigest()[:20]
        if len(window) > 1:
            start = int(window[2])
            if start >= len(results) or start % size or window != f"{size}.{start}.{digest}":
                raise ValueError("Results changed. Restart the lookup.")
    sources, hits = [], []
    for row in results[start:start + size]:
        hit = row.copy()
        source = {key: hit.pop(key) for key in ("path", "revision")}
        if source not in sources:
            sources.append(source)
        hits.append(dict(source=sources.index(source), **hit))
    page = {"sources": sources, "hits": hits}
    if start + size < len(results):
        page["next"] = f"{size}.{start + size}.{digest}"
    return page


def query(root, name, args, *, readonly=True, model_dir=None, session=None):
    features = preferences.enabled_features(root)
    if args.get("retrieval") == "keyword":
        model_dir = None
    if not {"knowledge", "context"} <= features:
        model_dir = None
        if name == "search_knowledge":
            raise ValueError("Knowledge search requires both knowledge and context features.")
    if name == "get_changes_since":
        return coordination.operate(read_state(root), SimpleNamespace(operation="resume", slice=args["checkpoint"]))
    if name == "get_evidence":
        return evidence(read_state(root), args["scope"])
    if not (state_directory(root) / "context.db").exists() and name == "get_index_health":
        return {"status": "missing", "next": "context sync"}
    with closing(store.connect(root, readonly=readonly)) as db:
        paths = indexed(db)
        changed = sorted(set(store.stale(db, root)) | (set(defaults(root)) - set(paths)))
        if name == "get_index_health":
            return {"status": "stale" if changed else ("ready" if paths else "empty"),
                    "changed": changed, "documents": len(paths),
                    "chunks": db.execute("SELECT count(*) FROM chunks").fetchone()[0]}
        if changed or not paths:
            if readonly:
                raise ValueError("Run context sync or read the governing Markdown directly.")
            refresh(db, root, model_dir=model_dir)
        verify_mode_sources(db, root, features, ad_hoc=compiler.normalized(args.get("operation", "")) == "ad hoc")
        if name in ("get_context", "get_rules") and not any(name in indexed(db) for name in KERNEL):
            raise ValueError("Missing project kernel. Read governing Markdown directly.")
        if name == "get_rules":
            packet = validated_context(compiler.rules(db, args["role"], args["operation"], features))
            return project_rules(packet, root, args["role"], args["operation"])
        if name == "get_skill":
            return compiler.skill(db, args["skill_id"], features)
        if name == "get_dependencies":
            return compiler.dependencies(db, args["id"], features)
        if name == "search_knowledge":
            detail = args.get("detail", "full")
            if detail not in ("adaptive", "full"):
                raise ValueError("Use adaptive or full detail.")
            index = compiler.Index(db, features=features)
            marker = HIT_MARKER if detail == "adaptive" else None
            if marker:
                protected = store.governed_paths(db)
                protected.update(row[0] for row in db.execute(
                    "SELECT path FROM documents WHERE id IN (SELECT document_id FROM decisions)"))
            results = []
            for key, marked in store.ranked_hits(db, args["query"], limit=8, marker=marker):
                chunk = db.execute("SELECT * FROM chunks WHERE id=?", (key,)).fetchone()
                doc = chunk["document_id"]
                if doc not in index.documents:
                    continue
                if doc in index.summaries:
                    chunk = index.chunks([doc])[0]
                passage = index.passage(chunk, False)
                passage.pop("mandatory")
                passage["revision"] = index.documents[doc]["hash"]
                if marked and passage["path"] not in protected and doc not in index.summaries:
                    passage = _excerpt(marked, passage)
                if passage not in results:
                    results.append(passage)
            if "window" in args:
                return _page(results, args["query"], detail, args["window"])
            return results
        return compile_task(db, root, args, model_dir, readonly, features, session)


def run(root, argv):
    parser = argparse.ArgumentParser(prog="kit context")
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("sync", "migrate", "metrics"):
        command = commands.add_parser(action)
        if action == "sync":
            command.add_argument("paths", nargs="*", help="complete additional approved Markdown list")
            command.add_argument("--defaults-only", action="store_true")
            command.add_argument("--verify-all", action="store_true", help="rehash every reviewed source")
        if action != "metrics":
            command.add_argument("--model-dir", type=Path)
    for name, (description, fields) in TOOLS.items():
        command = commands.add_parser(name.replace("_", "-"), help=description)
        for field, spec in fields.items():
            command.add_argument("--" + field.replace("_", "-"), required=field not in OPTIONAL.get(name, ()),
                                 type=int if field == "budget" else str)
        if name == "get_context":
            command.add_argument("--model-dir", type=Path)
    args = vars(parser.parse_args(argv))
    action = args.pop("action")
    model = args.pop("model_dir", None) or os.environ.get("TEAMSTAQ_MODEL_DIR")
    if action == "get-context" and args["budget"] is not None and not 1 <= args["budget"] <= 64000:
        parser.error("Budget must be between 1 and 64000.")
    if action in ("sync", "migrate", "metrics"):
        features = preferences.enabled_features(root)
        if not {"knowledge", "context"} <= features:
            model = None
            if action == "migrate":
                parser.error("Knowledge migration requires both knowledge and context features.")
        with closing(store.connect(root, readonly=action == "metrics")) as db:
            if action == "metrics":
                result = [json.loads(row[0]) for row in db.execute("SELECT data FROM metrics ORDER BY rowid DESC")]
            elif action == "migrate":
                import knowledge
                selected = [p for p in knowledge.read_index(state_directory(root)) if p.lower().endswith(".md")]
                result = refresh(db, root, selected, model)
            else:
                if args["defaults_only"] and args["paths"]:
                    parser.error("Do not combine --defaults-only and paths.")
                result = refresh(db, root, [] if args["defaults_only"] else args["paths"] or None,
                                 model, verify_all=args["verify_all"])
    else:
        result = query(root, action.replace("-", "_"), {k:v for k,v in args.items() if v is not None},
                       readonly=False, model_dir=model)
    print(json.dumps(result, ensure_ascii=True, separators=(",", ":")))
    return 0
