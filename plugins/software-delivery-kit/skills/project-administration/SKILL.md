---
name: project-administration
description: Route “Install TeamStaq”, “Update TeamStaq” and “Optimize my project”. Reconcile project ownership, records and delivery checkpoints.
---

# Project administration

Use for project operations, onboarding and record reconciliation. Start with [intake](../department-delegation/SKILL.md), outcome, approvals, holds and current records. Administer enabled responsibilities only. For explicitly owner-authorized untracked maintenance or audits follow ad hoc intake and skip PM, QA and tracker routing. When Kanban is disabled preserve boards and skip tracker reads, writes and card prerequisites.

1. Inventory sources and designated owners before filling authorized gaps. Map decisions to product records, outcomes to roadmap, status and dependencies to tracker, implementation to code and verification to evidence.
2. Read `.delivery-kit/preferences.json` on resume. With `tracker=markdown`, use root `TEAMSTAQ-CARDS.md` via [Markdown Kanban](../markdown-kanban/SKILL.md). With `tracker=linear`, use the approved Linear project, treating exports as derived. Apply [slice planning](../slice-planning/SKILL.md) for relationships when enabled. PM records QA verdict links on cards and release notes. Use [board reconciliation](../board-reconciliation/SKILL.md) and [direct routing](../department-delegation/SKILL.md).
3. Record explicit owner opt-in to [QA merge](../slice-operations/SKILL.md), scope, restrictions and revocation. Respect saved preferences, connector permissions and review/release controls.
4. Before authorized connector writes confirm enabled integration, destination, audience and stable key. Share only approved details and links for that audience. Read first, post once, verify readback; reconcile uncertain writes before retrying. During opt-out use approved local records and skip disabled calls. Obtain separate authorization to publish past updates on re-enable.
5. Close with outcome, evidence, open decisions, approvals and remaining pauses. Record requested work only.

## Live MCP check

After setup, upgrade, enabling MCP or a “verify MCP” request, preserve holds. Skip when MCP is off. Use the existing project Coordinator chat. If unavailable, report chat access unverified. Never contact another chat without authorization.

1. Call TeamStaq `get_index_health` through that chat's own tools. Compare its fresh `connectionId` via `python -B .delivery-kit/runtime/kit.py doctor --chat-id ID` from the intended project. Require `chatIdentity=matched`. CLI, isolated probes and tool discovery alone cannot verify chat access.
2. Separate connection from index readiness. With context enabled require ready health. With knowledge also enabled call chat-bound `search_knowledge` for a known approved term and check its cited lines against the source. Report stale or missing data separately. Never broaden indexing permissions.
3. For missing tools, failed transport or stale identity, check project, trust, MCP settings and launch configuration. Try supported reconnect if available. If still stale or absent, tell the user “Save work, fully quit and restart Codex, reopen this same project and Coordinator chat, then say ‘verify MCP’.” Repeat from step 1. Never force quit, kill the server, recreate chats or resume work. Report persistent failures and use approved fallback without claiming live access.

## Project lifecycle

Use `python -B .delivery-kit/runtime/kit.py` from the confirmed project root for the commands below. On an older installation check command availability first.

- **Install TeamStaq** · Check existing instructions, saved choices and holds first. Follow delivery-kit-setup for a new installation. Initial setup records discovery categories locally. Preview a rescan with `adopt` and check the detected scenario and signals against actual project files. Use `adopt --apply` only to update the approved local profile. Keep uncertain findings provisional. Never seed demo tasks in a real project.
- **Update TeamStaq** · Follow [teamstaq-update](../teamstaq-update/SKILL.md). Preserve local policy, identity, assignments and approvals. For an authorized migration with knowledge and context enabled use `migrate preview SOURCE`, review the exact changes and obtain approval of the digest before `migrate apply SOURCE --approve SHA256`. Preview again if inputs change.
- **Optimize my project** · Inspect `doctor`, `optimize` and `metrics`. For authorized automatic cleanup run `optimize --auto` once. Keep the restore ID. Report measured findings separately from estimates. Preview `policy set` with supported options. Repeat with `--apply` only after approval and check `policy verify`. Keep indexing, data disclosure, provider work and changes to project scope separately authorized.

After setup or a rule change run `instructions audit` and preview `instructions reconcile`. Use `--migrate --resolve-shadows` only for explicitly approved fallback removal with its own preview and `--snapshot`. Preserve domain rules, stricter gates and holds. Resolve conflicts before applying a reviewed snapshot with `instructions reconcile --apply`. Run `instructions verify` and `doctor` before reporting success.

## Establish or resume the Coordinator

Reuse the project's single verified primary Coordinator. Check existing project identity and accessible host context before designating the current chat for a new project. If identity is uncertain, preserve existing records and resolve the gap before creating a duplicate. Tell the owner where to send requests. Local runtime refresh registration is optional and covers only the primary Coordinator. It is separate from verifying actual chat identity.

At initialization or resume, inspect the primary Coordinator title when available. If necessary, remove any existing leading star markers and prepend one `⭐ `, preserving the rest of the title. Use the host's supported `mcp__codex_app__set_thread_title` tool for that chat when available and verify the title when the host exposes it. Skip the call if the title already matches. Keep worker titles unchanged. If the tool is unavailable or one attempt fails, ask the owner to add one leading ⭐ manually in the chat sidebar and continue.

Before setup, collect the setup choices together using the delivery-kit-setup skill. When an older setup has no saved profile or the owner asks for changes, use that skill to configure it. Confirm any proposed tracker migration separately and preserve existing records. Follow the [project knowledge skill](../project-knowledge/SKILL.md) for the selected knowledge route.

### Refresh active work

At a safe checkpoint reassess changed scope, instructions, ownership and holds. With orchestration and a registered primary Coordinator, run `kit.py refresh status` before dispatching workers. To register the primary when authorized, use `kit.py refresh adopt --file PATH` with project-local JSON containing the absolute worktree path in `project` and exactly one `members` entry identifying the verified Coordinator using `id`, host `thread`, `kind: coordinator` and `status: active`. Read the current revision from `refresh status`, reload current instructions, and acknowledge with `kit.py refresh ack --id ID --revision REVISION`. Include `--receipt RECEIPT` when using a returned local refresh receipt. Recheck `refresh status` before dispatch. These records do not verify actual chat identity or live MCP access. Reuse current verified records and pass only relevant changes to returning specialists through [scoped briefs](../context-efficiency/SKILL.md). Supply current role instructions to fresh workers. Preserve unfinished and paused work. Ignore historical worker chat mappings and contacts. Refresh acknowledgments apply only to the registered primary Coordinator.
