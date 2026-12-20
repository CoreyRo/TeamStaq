---
name: delivery-kit-setup
description: Use for “Install TeamStaq” or reconfigure the approved project with the owner's tracker and integration choices.
---

# Set up TeamStaq

Paste this prompt into Codex with the intended project open.

```text
Set up TeamStaq in the current project. Identify the project root, read its README and project instructions, and use the absolute path to that approved root as the installer target. If the root is ambiguous, ask me to identify it.

Before running setup, ask me to choose the workflow mode and six settings in one prompt and wait for my choices or approval of the defaults. Present these options together:
- Workflow mode: Full Studio (full-studio, default) manages planning through release. Orchestrator (orchestrator) coordinates owner-ready tasks, smoke checks, knowledge and context. You manage planning, board, QA and PRs/releases. Custom (custom) manages only the features you select.
- For Custom include the selected feature names in your answer: planning, pm, kanban, orchestration, smoke, qa, release, knowledge, context. Use none for no managed features.
- Tracker: Markdown Kanban (default, markdown) or Linear (linear).
- GitHub project integration: off (default) or on.
- May QA merge eligible PRs after required checks pass? No (default) or Yes.
- Dashboard: off (default) or on.
- Local MCP: on (default) or off.
- Microsoft GraphRAG: isolated local setup (local), an approved existing backend (existing), or defer (default).

Use one Coordinator chat for the project. Check project records and reuse the verified primary Coordinator. Designate this chat only if none exists. Never replace or duplicate an inaccessible Coordinator. Follow project-administration for one leading ⭐, title readback and manual fallback. Tell me where to send subsequent requests. Preserve active work, holds, project rules and saved preferences. For an existing installation use teamstaq-update for upgrades.

Ignore retired routing records. Only with orchestration enabled, the Coordinator delegates directly to specialist subagents on demand. Use temporary subagents for bounded tasks. No separate chats or registration are required.

Create a unique temporary directory outside the target project and clone https://github.com/CoreyRo/TeamStaq.git into it. Verify the clone's Git root and confirm its origin is exactly https://github.com/CoreyRo/TeamStaq.git. Review the clone's install.py and INSTALL.md. From the clone, run python install.py "TARGET" --setup, replacing TARGET with the approved absolute project root. Use python install.py "TARGET" --setup --no-mcp if MCP is off. Keep installation changes in the approved project. Preserve existing guidance and settings, and report any setup conflict. After saving preferences run python .delivery-kit/runtime/kit.py --root "TARGET" instructions verify. Review AGENTS.override.md, AGENTS.md and the managed companion together. Keep explicit project rules and halt affected work on unresolved conflicts.

Use --qa-merge on only with GitHub on and an explicit Yes from the owner. Otherwise save --qa-merge off. Missing qa_merge means off. Never auto-merge without both github and qa_merge on. Preserve required reviews and release gates.

Save the selected settings and --mode full-studio, --mode orchestrator or --mode custom. Only Custom accepts --features with comma-separated names or none. Disable QA merge unless both qa and release are enabled. Keep inactive tracker and provider choices dormant. For the default choices, run:
python .delivery-kit/runtime/preferences.py --root "TARGET" --tracker markdown --github off --dashboard off --mcp on --graphrag defer --qa-merge off --mode full-studio

This records the selected workflow and integrations in .delivery-kit/preferences.json. Only with Kanban enabled, apply tracker steps. With the Markdown tracker, confirm that TEAMSTAQ-CARDS.md is present at the project root and use the markdown-kanban skill for tracker operations. With Linear, use the separately approved project. Verify the saved choices with:
python .delivery-kit/runtime/preferences.py --root "TARGET" --show

Initial setup records discovery categories locally. Run python -B .delivery-kit/runtime/kit.py --root "TARGET" adopt to preview project discovery. Review the findings before using adopt --apply to update the approved local profile. Skip demo data. Follow project-administration for instructions audit and reconciliation. Get separate approval before indexing or disclosing project content.

Confirm the installed runtime's doctor command reports initialized as true. When MCP is on, inspect the project's .codex/config.toml and confirm the TeamStaq MCP server launches the installed runtime with an explicit root pointing to this project. Tell me how to use Codex's project trust controls and reload the project configuration if needed so Codex can load that MCP server. When MCP is off, skip MCP configuration, probes, and calls.

Leave disabled integrations idle. With GitHub off, use local Git as needed and skip GitHub project actions, sync, and PRs. With dashboard off, skip dashboard generation and reporting. Use direct source search or local literal search when GraphRAG is deferred, pending, or blocked. A saved selection establishes my workflow preference. The explicit Yes authorizes eligible QA merges only. Get separate authorization for other remote project actions, provider setup, data disclosure, or possible cost. Leave credentials to me.

Follow the installed AGENTS.md and any TeamStaq companion within project overrides. Apply them in this chat now. Require doctor routing.checked after configuration. Before substantive work run kit.py intake and resolve blockers.
Load context-efficiency only with context, slice-planning only with planning and
pause-resume for interrupted work. Keep mutable context in approved local state.
Apply only enabled procedures. Leave disabled responsibilities to the owner. Honor holds. PM never tests. Reuse verified coverage and preserve mandatory gates.
Leave optimization dormant until explicitly activated by the owner.

With context enabled after full setup, check the local context index using the installed kit.py context get-index-health command. Check an enabled operation with context get-rules --role coordinator --operation delegate. Without context use mandatory Markdown directly. If SQLite is unavailable, follow project Markdown directly. Do not enable external retrieval as a fallback.

Only with knowledge enabled and approved GraphRAG work, follow the project-knowledge skill. Confirm the allowlist, run a real index and smoke query against the approved corpus, and check the result against its sources. Report GraphRAG as verified only after both steps succeed.
```

## Live MCP verification

After setup or enabling MCP, run the [live MCP check](../project-administration/SKILL.md#live-mcp-check) in the actual Coordinator chat. Skip when off. CLI success alone leaves chat access unverified. If tools stay missing or stale after reconnect, tell the user to fully quit and restart Codex, reopen this same chat and say “verify MCP”. Repeat the check before reporting success.

## Resume or reconfigure

On resume, read `.delivery-kit/preferences.json` before using any integration. The `--show` command validates and displays it without writing. If an older setup lacks the profile, collect the mode and six settings together before enabling optional actions.

Use pause-resume to reconcile the checkpoint before any authorized restart.

When the owner requests a preference change, read the existing selections and confirm the requested changes. Keep unspecified values. Switching GitHub off also sets qa_merge off. Re-enabling QA merges requires an explicit Yes. From the target root, run the preferences command again with `--reconfigure` and the selected mode, Custom features when applicable and all six resulting settings. Reread with `--show` and follow the resulting profile. Confirm any tracker migration separately and preserve the prior records. A preference update alone updates the profile and can create the Markdown board only with Kanban enabled. Apply any authorized project-local integration configuration changes separately. In particular, skip MCP operations under the new profile when MCP is off, and verify explicitly approved project-local MCP configuration before using it when switched on.
