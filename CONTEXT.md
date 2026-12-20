# Local project context

The compiler answers a specific question for a specific role. Markdown owns instructions and decisions. The tracker owns card status. Local execution records live in `.delivery-kit/state.json`. SQLite is a derived index. A model, network connection, watcher and running database service are unnecessary for the default path.

## First request

From an initialized project with Python 3.10+ and SQLite FTS5, run these commands. In a kit checkout substitute `plugins/software-delivery-kit/runtime/kit.py` for the installed entry point and pass the approved project with `--root`.

```sh
python -B .delivery-kit/runtime/kit.py context get-index-health
python -B .delivery-kit/runtime/kit.py context get-context --role qa --operation ready_for_review --task "Check the filtered CSV download" --budget 1800
```

On a full setup, initialization indexes the root instructions, any managed companion, known installed skills and the closure reference. After upgrading, run `context sync` first. Expect `ready` and passages from direct delegation and verification evidence in the QA example. Follow a returned path and line range to confirm the source. If local state includes an actual slice, add `--scope EXPORT-01` using its parent ID. Omit scope for projects without that card. The runtime's sample cards never establish authorization.

## What gets loaded

With Linear enabled, pass the issue ID as `scope` even without a local card. Verify the issue and its dependencies in the approved Linear project before dispatch. Context retrieval makes no tracker calls. Only local registers receive board delta receipts.

| Layer | How it enters a task |
| --- | --- |
| Permanent rules | Load project and host instructions directly. Both root instruction files survive any retrieval budget. Local overrides and higher-priority instructions remain binding. |
| Conditional rules | Supply the operation explicitly. Matching roles and triggers, built-in routes and transitive requirements load before ranked results. Missing safeguards block affected work. |
| Knowledge and procedures | FTS5 ranks passages. Optional local vectors add a second ranking. Reciprocal rank fusion combines the lists. Explicit dependencies, authority, supersession and duplicate removal constrain the selection. |
| Live context | Read active owners, resource claims, evidence references, holds and next actions from current local state. Reconcile any external tracker changes through PM. |

The first two layers implement standing rules. Procedures live in skills. Mutable context belongs in project records. Keep changing assignments out of standing instructions.

Default estimated budgets are 3000 for Coordinator, 1400 for implementation, 1000 for PM, 1800 for QA and 2000 for research. Increase the budget for a specific missing dependency. Mandatory material and live state can exceed it. `estimatedTokens` is an approximation of passage and live content, excluding host instructions and protocol overhead.

## Approve sources and declare relationships

A sync with paths replaces the additional allowlist. Include every reviewed source to retain. A sync without paths rechecks the previous selection. Use `--defaults-only` to remove additional sources. If a file disappears, confirm the revised list before pruning it. Keep credentials and private or generated material outside the corpus. Check source authority and permissions before indexing. Never interpret a retrieved example as a grant.

For example, save this project rule in `docs/export-review.md` and review the file before adding it.

```markdown
---
id: export-review
type: rule
roles: [qa]
triggers: [ready_for_review]
mandatory: true
requires: [verification-evidence]
authority: 80
version: 1
---
Compare the exported row IDs with the filtered fixture. Include an empty result.
```

```sh
python -B .delivery-kit/runtime/kit.py context sync docs/export-review.md
python -B .delivery-kit/runtime/kit.py context get-rules --role qa --operation ready_for_review
python -B .delivery-kit/runtime/kit.py context get-dependencies --id export-review
```

Use flat YAML fields, scalar values and simple lists. Avoid nested objects and executable tags. Use unique IDs. The default ID is the relative path for documents and the skill name for installed skills. `type: decision` records a decision. `supersedes` names replaced IDs and `related` names supporting material. Explicit requirements use `requires`. Higher authority takes precedence in replacement decisions. Neither similarity nor document metadata can displace the root kernel. Use a new revision label on edits or omit version to use a content hash.

The operation routes include `planning`, `feedback_intake`, `delegate`, `task_completed`, `ready_for_review`, `regression`, `board_reconciliation`, `resume`, `shutdown`, `rule_audit`, `knowledge_maintenance` and `merge`. A requested shutdown still needs authority and ownership checks. A retrieved merge procedure is never merge permission.

## Refresh, recovery and privacy

- The index lives at `.delivery-kit/context.db`. Synchronization reuses matching documents, chunk identities and content-addressed embeddings. Changed sources invalidate cached selections. New root instructions and installed skills enter on refresh. No background service runs.
- Use `context migrate` only after reviewing the existing literal index. It imports its Markdown selection plus the defaults. It leaves the original literal index, GraphRAG corpus and project records intact. Use explicit paths to combine selections.
- Read-only [MCP tools](RUNTIME.md#read-only-stdio-mcp) never refresh stale data. If checks fail, read the owning Markdown and inspect `context get-index-health`. Review removed sources, missing dependencies and schema compatibility. Use the CLI to sync. Check a known answer, its citation and an excluded example before trusting results.
- To recover a corrupt or incompatible database, stop only owned index clients, preserve the approved source list and back up the database and any SQLite sidecars together. Move that set aside in a private location and sync the reviewed list into a fresh index. Preserve `state.json`, preferences, board, reports and original Markdown. Verify checkpoint holds using `coordination resume SLICE`. Rebuilding never authorizes work.
- Keep the local database private. It includes source passages, cached task context and a checkpoint snapshot refreshed on sync. The CLI reads current checkpoints from the separate state file. Consult [knowledge maintenance](KNOWLEDGE.md) for literal, MCP and optional GraphRAG diagnostics. Use [local vectors](VECTORS.md) only after measuring a benefit.

## Measure before changing defaults

Run `python -B scripts/benchmark_context.py` from the kit checkout. Add `--model-dir PATH` for an approved local model. The same four synthetic tasks cover feedback, QA, interruption and paraphrase. Failure to retain every required rule or returning stale material fails the benchmark. Inspect recall and unexpected documents too. The fixture measures retrieval, not task quality or billing.

After opting in with `metrics enable`, use `context metrics` to inspect up to 500 local CLI compile samples. Compare identical tasks, budgets, corpus revisions and model settings. Separate cold and warm results and count cache hits over total requests. Compare completed-task quality and cost only with approved acceptance results and actual usage records. Never infer billed savings from a character estimate.

## Measurements from the workflow upgrade

The four-task fixture on Windows used the same Markdown and expected answers for every route. The separate tokenizer measurement counted each task’s returned passage text joined by newlines using `o200k_base`. It excludes metadata, live state, host prompts and generated responses.

| Route | Tokenized passages | Estimated passage tokens | Repeated text (estimate) | Unexpected documents |
| --- | ---: | ---: | ---: | ---: |
| Routed text baseline | 551 | 600 | 60.50% | 5 |
| SQLite FTS5 | 277 | 403 | 47.39% | 3 |
| FTS5 and local BGE | 404 | 600 | 64.67% | 8 |

All three returned 100% of required rules and relevant documents on this fixture with no stale passages. The keyword filter was tuned using this fixture. Validate on independent project queries before generalizing. Adding semantic ranking increased token use and latency here, so the default remains FTS5. The optional test used BGE-small-en-v1.5 revision `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`. A separate installed-project run indexed 50 embeddings and reused every embedding on repeat. Actual task accuracy, total session usage and billed cost were unavailable.

## Reusing project rules

After a full `get_context` response, the same worker can supply `kernelReceipt` as `retained` (CLI `--retained`) while the exact project instructions remain visible. Never transfer receipts between chats. Omit after compaction, restart or uncertainty. A match returns `kernelReused` and omits only the unchanged mandatory root and companion passages. Keep applying them. Project, role, scope or rule changes restore full delivery. Live holds, task procedures and dependencies still arrive. Budgets and metrics describe the full compiled context. The receipt cannot prove a chat retained its text.

### Current instruction delivery

Run `python -B scripts/benchmark_login.py` with `tiktoken` and the `o200k_base` vocabulary. Across six stages, fresh workers received 7,161 passage tokens. Returning workers received 5,571. With three verified stage decisions they received 3,832, a 46.5% reduction from fresh workers. The script also reports 9,467 tokens for carrying prior procedures forward manually. That column models a specific handoff habit. It does not represent an average chat user.

For [retrieval results](BENCHMARKS.md#measured-context-retrieval), add `--tokens` to the context benchmark. The two fixtures measure different work and their savings overlap.

## Historical login workflow trials

The [six-stage fixture](scripts/benchmark_login.py) held the roles, tasks and required documents fixed. We stopped at the first 40% reduction in passage tokens within a four-trial budget.

| Change | Passage tokens | Compact JSON tokens | Manual carry-forward estimate |
| --- | ---: | ---: | ---: |
| Starting point | 11,672 | 17,293 | 13,496 |
| Route procedures by intent and check dependencies | 10,030 | 15,031 | 13,496 |
| Shorten five shared procedures | 6,637 | 10,537 | 8,573 |

Counts use `o200k_base`. Compact JSON counts each complete compiler result serialized with Python `json.dumps(result, separators=(',', ':'))` including metadata. Historical rows are recorded snapshots. The initial passage total matched across two runs. Results depend on the task mix and instruction versions.

For procedures under `.agents/skills`, supply the operation, declare dependencies with `requires` or explicitly name the skill. Use `get_skill` for direct lookup. A general keyword search can miss an unnamed procedure. Check role and trigger applicability before treating one rule as superseding another. Optional passages with missing dependencies are omitted.

Keep the routing and wording changes independently reversible. If a required passage disappears, restore the affected procedure and regenerate the plugin copies. For missing routes, compare against the prior compiler with the same fixture. The login test checks passage contents and selected obligations. It cannot establish that an agent will follow every rule.

## Delivery options

Default delivery checks current scoped state on each request. Supported Full Studio handoffs can substitute a short decision for verified stock procedures. Edited sources or missing prerequisites keep the longer guidance. Treat a blocked decision as a stop. No decision grants approval, changes a card or replaces review.

Use `--delivery full` to recover original passages and live state. Use `--delivery compact` for clients that decode the returned citation columns and source table. Retrieval options are described in [local vectors](VECTORS.md).

For a scoped request, set `--recipient` to a stable worker identifier. Keep the complete live snapshot and its liveReceipt together. Only clients that can reconstruct snapshots should pass `--live-receipt` (MCP live_receipt) next time. If live is present replace the snapshot. For liveDelta call `context_delta.restore(previous, liveDelta, identity, previousReceipt, liveReceipt)` with identity equal to [resolved project path, scope, role, sorted list of enabled features plus the string "workflow:" followed by workflowRevision, recipient]. Save only after verification. A missing base, changed chat, failed reconstruction or lost context requires a full request without receipts. The checkpoint is current on every delta. MCP snapshots last only for the server session.
