# TeamStaq local runtime

Use Python 3.10 or newer. From a kit checkout, call
`python -B plugins/software-delivery-kit/runtime/kit.py --help`.
The examples below use `kit.py` as shorthand for that entry point. Run commands
from the approved project directory or pass `--root PROJECT` after the command.

## Owner-ready tasks

[Choose a workflow mode](INSTALL.md#workflow-modes) first. Orchestrator uses a local task reference rather than a board card or milestone. The following example assumes the owner supplies the scope and acceptance criteria. Use a project-relative file path.

```sh
python -B .delivery-kit/runtime/kit.py task add CSV-22 --title "Fix export" --acceptance "Only filtered rows download"
python -B .delivery-kit/runtime/kit.py worker claim dev --task CSV-22 --file export.py --summary "Fix export filter"
```

After the developer has made the change and run the focused checks, stop the worker. Record the actual result and evidence. These commands record work and do not execute a test.

```sh
python -B .delivery-kit/runtime/kit.py worker stop dev --summary "Filter applied before serialization"
python -B .delivery-kit/runtime/kit.py task smoke CSV-22 pass --evidence "Filtered sample exported 2 of 5 rows"
python -B .delivery-kit/runtime/kit.py handoff CSV-22
```

Use `fail` with the observed failure when a check fails. Resolve blockers before proceeding. Orchestrator returns the result to the owner for QA and PRs. For Custom with independent QA enabled, hand off uncovered checks to QA and record the verdict with `kit.py coordination qa CSV-22 pass --evidence "Observed result"` or `fail`. No verdict grants merge authority.

For Custom with Kanban enabled and independent QA disabled, use `kit.py card status CSV-22 review` to record external review. After the owner confirms acceptance, record `kit.py card status CSV-22 done --owner-evidence "Owner confirmation and evidence link"`. This updates the board without creating a managed QA verdict or authorizing release. Holds, failures and dependencies still block closure.

The remaining examples describe Full Studio. Skip procedures outside your active features. Use the managed card flow when Kanban is enabled.

## Set up and try one slice

1. Run `python -B kit.py doctor --root PROJECT` to check the project-local
   state and availability of optional commands.
2. Run `python -B kit.py init --root PROJECT`. First setup creates
   `.delivery-kit/state.json` with an empty board. Use `init --demo` only on
   a fresh disposable project for the CSV exercise. Repeat setup preserves existing state.
3. Run `python -B kit.py packet EXPORT-01 --root PROJECT` to inspect the
   example. Use the [slice template](Templates/Slice.md) to plan an authorized
   change before starting it. See the [delivery guide](02-Delivery.md) for the
   CSV scenario and integrated acceptance workflow.

Commands emit JSON. These examples use the runtime's local card records and assume your shell is in the target project. Follow the selected tracker in project preferences for authoritative card administration. The Coordinator plans the milestone and slice and PM verifies the card relationships. Run status mutations only after the corresponding state or evidence has been observed.

```text
python -B kit.py card add EXPORT-02 --milestone REPORTING --title "Export selected columns" --acceptance "Downloaded CSV contains exactly the selected columns"
python -B kit.py card add EXPORT-02.1 --parent EXPORT-02 --title "Respect the column selection" --acceptance "Export two selected columns and inspect the header"
python -B kit.py start EXPORT-02
python -B kit.py card status EXPORT-02.1 in_progress
python -B kit.py card status EXPORT-02.1 review
python -B kit.py coordination qa EXPORT-02.1 pass --evidence reports/selected-columns
python -B kit.py card status EXPORT-02.1 done
python -B kit.py card status EXPORT-02 review
python -B kit.py handoff EXPORT-02
python -B kit.py card status EXPORT-02 done
```

Use `--blocked-by CARD` once per prerequisite when creating a card. `start`
checks the exact parent ID, child plan and blockers before changing the parent
status. It reports internal dependencies for sequencing and leaves all child
statuses alone. A blocked start returns exit code 2 with the packet and reason.
Verify integrated acceptance before marking the parent done. The example evidence path must refer to an actual recorded verdict. Follow [verification evidence](.agents/skills/verification-evidence/SKILL.md) for verification timing and [specialist delegation](.agents/skills/department-delegation/SKILL.md) for reporting and handoffs.

`handoff CARD` prints the local work packet. `handoff preview CARD` and
`handoff reconcile CARD` plan an evidence-aware handoff for a chosen
destination. See [the reconciliation workflow](INTEGRATIONS.md#handoff-preview-and-reconciliation).
`build-cache plan` and `build-cache verify` fingerprint declared build inputs
and verify artifact receipts. See [the evidence guide](EVIDENCE.md#handoff-evidence-and-build-receipts).

When a [project policy](POLICY.md) requires fresh evidence, supply `--evidence-id ID` at closure. At a configured regression boundary, attach the verified integrated or final record with `--regression-evidence ID`. Reuse one qualifying record for both obligations. A status update alone cannot establish coverage.

## Worker activity

For configured Kanban projects, [check intake](WORKFLOW.md#register-each-assignment) and add `--verified` to card claims only after live verification.

Use `worker claim WORKER --card CARD --file relative/path --resource NAME
--summary "Scope"` before shared local work. Repeat `--file` and `--resource`
to reserve more lanes. Claims intersecting an active path, including nested
directories, or named resource are rejected. `worker update WORKER --summary
"Checkpoint"` records a handoff update. `worker stop WORKER --summary "Result"`
releases claims. `activity` lists recent events and workers. If a worker goes
silent, confirm it stopped before releasing its claim.

All temporary subagents share [one pool](CAPACITY.md) excluding the Coordinator. Claims default to Normal Work (10 workers total). For explicitly requested Swarm (30 total), append `--staffing swarm --swarm-authorized` to each claim throughout the assignment. For example, use the following command for a ready card with an available write scope.

```sh
python -B .delivery-kit/runtime/kit.py worker claim dev --card EXPORT-02.1 --verified --file export.py --summary "Respect the column selection" --staffing swarm --swarm-authorized
```

State writes use an exclusive directory lock and atomic replacement. In case
of a crash that leaves `.delivery-kit/state.lock`, confirm all writers are
stopped before removing that empty lock directory. The runtime creates an
internal `.delivery-kit/.gitignore` to keep new state out of regular Git
staging. Review the Git index separately if state was already tracked.

## Coordination and recovery

The local register joins tracker state, recorded owners and worker claims.
Pass `--milestone M1` when creating a parent with `card add`. Its children
inherit that reference. To group an existing slice, use
`coordination link-milestone SLICE M1` and inspect `coordination register SLICE`
to verify the parent and child relationships. Use the owning tracker for
native relationships and verify its readback separately.

```text
kit.py coordination assign CARD --owner Engineering --next "Confirm worker launch"
kit.py coordination register SLICE --card CARD
kit.py coordination feedback F1 --kind defect --text "Export omits the header" --card CARD --reference screenshot-1
kit.py coordination feedback F1 --correct --kind defect --text "Only empty exports omit the header"
kit.py coordination feedback-show F1
kit.py coordination qa CARD fail --evidence reports/empty-export
kit.py coordination reconcile SLICE --card CARD
```

An assignment records the accountable owner. Use worker claims for exclusive
resources, and `coordination unassign CARD` to release ownership. Feedback IDs
support retries. Identical feedback with a new ID becomes an alias. Corrections
and retractions preserve the card link, references and prior wording. Review
semantically overlapping items against tracker coverage before recording them.
Feedback collection grants no implementation authority.

QA records its observed result and evidence location, then routes failures
directly to the responsible specialist. PM updates the owning tracker and checks readback.
For local cards, `coordination receipt CARD review` verifies the recorded state
and queues a status line. `coordination receipts` returns pending lines and a
`through` cursor. Send only the lines to Coordinator. After delivery, acknowledge
that batch with `coordination receipts --ack CURSOR`. Newer receipts survive
acknowledgment. A crash between delivery and acknowledgment can repeat a batch.

```text
kit.py coordination checkpoint SLICE --scope "Export only" --next "Compare working copy and tracker" --branch feature/export --revision REV --changes "Uncommitted UI" --evidence reports/export --process "Worker build-2" --hold "Owner paused this slice"
kit.py coordination resume SLICE
kit.py coordination release SLICE --approval "Owner's explicit resumption message, reference 42"
```

Each checkpoint captures the scoped register. Record changes, blockers,
processes, evidence and approvals as observed. Resume reports register changes,
outstanding holds and possible tracker discrepancies. Reconcile the recorded
branch, revision, working tree, live workers, processes and external tracker
with their owning sources before taking the next action. Updating a checkpoint
preserves existing holds. Only record a release after the owner explicitly
releases all holds on that slice. Release records the supplied authority and
clears local holds without launching work.

Run `coordination reconcile SLICE` at intake, scope change and closure. Between
those events, supply the affected `--card` IDs. Findings prompt the accountable
role to verify or correct the tracker. The CLI can flag stale ownership, recorded
QA outcomes, missing milestone links, duplicate sibling titles and resolved
dependencies. It cannot establish process liveness, semantic equivalence or
external release status from a local record.

## Operational context

Follow [continuity](CONTINUITY.md) to check current instructions, ownership and holds before dispatch. Use a scoped brief for each specialist.

Use `context sync` for incremental changes and `context sync --verify-all` to recheck all approved content after a restore or suspected timestamp mismatch. Read-only requests never initiate maintenance.

The local SQLite/FTS5 context index augments the workflow by compiling relevant instructions and cited source passages. Markdown supplies the governing rules and skills, while local runtime state supplies current execution records. The [context guide](CONTEXT.md) covers architecture, metadata, precedence and local recovery.

```text
python -B kit.py context get-index-health
python -B kit.py context sync
python -B kit.py context get-context --task "Plan the filtered CSV export" --role coordinator --operation planning --scope EXPORT-01
python -B kit.py context get-rules --role qa --operation "ready for review"
python -B kit.py context get-skill --skill-id verification-evidence
python -B kit.py context search-knowledge --query "filtered export"
python -B kit.py context get-dependencies --id verification-evidence
python -B kit.py context get-changes-since --checkpoint EXPORT-01
python -B kit.py context get-evidence --scope EXPORT-01
python -B kit.py context metrics
```

CLI context requests can refresh stale local sources and write the retrieval cache and opt-in metrics. `get-index-health` reports missing, stale, empty or ready index state; verify a known source passage and its citation during setup and updates. Read the governing Markdown directly when the index is unavailable or incomplete. `get-context` accepts an optional `--budget` (estimated tokens), plus a role, task, optional operation and optional local slice scope. Mandatory applicable instructions take precedence over that budget.

By default the context corpus includes the existing root kernel instructions and installed kit-owned skills. `context sync` retains the approved list. If a source disappears, supply a reviewed replacement list to prune it. Supply the complete additional approved Markdown file list to replace that selection, or use `context sync --defaults-only` to keep just the defaults. For an expressly approved migration from the legacy literal index, `context migrate` selects its Markdown entries and the defaults. Review the selected paths before running either replacement operation. Indexes are derived local state and may be rebuilt from their approved source documents. Preserve the tracker, execution checkpoints and evidence separately.

Optional [semantic ranking](VECTORS.md) adds local ONNX/SQLite-vec retrieval when both synchronization and retrieval specify the approved model directory:

```text
python -B kit.py context sync --model-dir LOCAL_MODEL_DIRECTORY
python -B kit.py context get-context --task "Find the export requirements" --role implementation-worker --model-dir LOCAL_MODEL_DIRECTORY
```

The local compiler reports `ranking` (`hybrid` or `fts5`) and cache use. After `metrics enable`, `context metrics` reports CLI retrieval measurements including estimated tokens and latency. Compare task relevance and mandatory rule coverage alongside efficiency. No provider, subscription or model download is required to use FTS5.

## Read-only stdio MCP

Launch a local MCP client process with `python -B kit.py mcp --root
ABSOLUTE_PROJECT_PATH`. A client launching the bundled command
`python -B runtime/kit.py mcp` can instead set `DELIVERY_KIT_ROOT` to the
absolute path of the explicitly approved, initialized project. Launch one
process for each authorized root. The client should configure the root in
its launch settings. Tool arguments cannot supply or override it.

The server advertises `status`, `packet`, literal local `search`, and the following operational-context tools:

| Tool | Arguments |
| --- | --- |
| `get_context` | `task`, `role`, optional `budget`, `operation`, `scope` |
| `get_rules` | `role`, `operation` |
| `get_skill` | `skill_id` |
| `search_knowledge` | `query`, optional `detail` (full by default, adaptive for literal lookups), optional string `window` (1–8 or previous `next`) for [paged hits and sources](KNOWLEDGE.md) |
| `get_dependencies` | `id` |
| `get_changes_since` | `checkpoint` |
| `get_evidence` | `scope` |
| `get_index_health` | none |

The MCP health tool includes a startup `connectionId`. Follow [live chat verification](INSTALL.md#verify-mcp-in-codex) after setup and upgrades. The CLI health command does not supply this identifier.

Prefer `get_context` for task-specific context. `search` reads an explicitly built [literal knowledge index](KNOWLEDGE.md), and `search_knowledge` queries the approved SQLite context corpus. If the context index is missing or stale, synchronize it using CLI or read the governing source directly. MCP tools never write tracker state, synchronize the index, or update retrieval metrics/cache. Optional vector ranking uses an approved model directory set through the server launch environment as `TEAMSTAQ_MODEL_DIR`; synchronize explicitly via CLI first. Tool calls cannot set paths. Requests and results have size limits. A process without an approved root can advertise its catalog and denies tool calls. The server exits when its input closes.
