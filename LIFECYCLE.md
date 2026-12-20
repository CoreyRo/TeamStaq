# Adopt, update and recover a TeamStaq project

Start in the intended project. **Install TeamStaq** discovers what already exists. **Update TeamStaq** compares managed files with a trusted baseline. **Optimize my project** reviews instruction overhead. None of these requests starts development or grants a release permission.

## Before changing a project

1. Confirm the checkout, owner, active Coordinator, work in progress, holds and tool permissions. Use the [installation guide](INSTALL.md) for the grouped setup choices. Never replace an existing primary Coordinator just because another chat initiated setup.
2. Preview with `python -B install.py TARGET --setup --dry-run` from a reviewed checkout. Include `--no-mcp` if disabled. Resolve file conflicts before proceeding. Keep user changes outside managed files when practical. If a customized installation has no trusted baseline, use the [manual comparison procedure](.agents/skills/teamstaq-update/SKILL.md).
3. Inspect `python -B plugins/software-delivery-kit/runtime/kit.py --root TARGET adopt` for local discovery. The scan checks names in bounded project locations, including common monorepo layouts. It records categories, not source contents or credentials. Hidden configuration markers are presence checks. A truncated scan, missing registry or unknown service means the inventory may be incomplete.
4. Review the [preservation plan](POLICY.md) with the owner for ambiguous restrictions. Existing knowledge, evidence, custom skills and unrelated MCP servers belong to the project. Preserve them even if their administrative workflow is superseded. Never execute discovered project scripts to inspect the project.
5. Apply approved setup without the dry-run flag. Full setup starts empty. Only a fresh disposable example should use `--demo`. Existing status, holds and assignments remain in place.

## After setup or an upgrade

Use the installed CLI from the target project. For example, `python -B .delivery-kit/runtime/kit.py doctor`.

| Check | Action |
| --- | --- |
| Adoption | Review `adopt` and use `adopt --apply` to refresh the private profile after structural changes. No automatic chat or database imports. |
| Instructions | Follow [instruction reconciliation](RECONCILIATION.md). Use `instructions audit`, `instructions explain` and `instructions verify`. Preserve unclassified prose and ask about incompatible owner rules. |
| Team | Follow [continuity](CONTINUITY.md). The primary Coordinator assigns specialists as needed and checks scope and current instructions before reusing a worker. Leave all holds intact. |
| Tracker | Verify existing card and milestone links in the approved tracker. Keep externally managed tasks with the owner when Kanban is disabled. |
| Knowledge | Follow [knowledge adoption](KNOWLEDGE.md). Preview [compatible sources](MIGRATION.md) and approve the exact import. Run `context sync` for changes or `context sync --verify-all` for an integrity audit. Check original source, decision status, search results and citation paths. Do not assume old embeddings or graph relationships are compatible. |
| Health | Review `doctor`, `optimize` and `context get-index-health`. After an approved refresh, verify a known query and a negative example. [Diagnostics](DIAGNOSTICS.md) explains optional local counters. |
| MCP | With MCP enabled, `doctor --probe-mcp` starts the current TeamStaq runtime in isolated stdio mode and checks its handshake and tool names. It never runs arbitrary commands from configuration. Complete [live chat verification](INSTALL.md#verify-mcp-in-codex) separately. |

If previous worker activity is unclear, preserve the assignment and resolve ownership before allowing another writer into that scope.

## Multiple machines

Keep shared requirements, approved source material and domain decisions in version control only when intended. To propose portable defaults, run `adopt --share`. Add `--apply` to create a new `.teamstaq/project.json` with enabled feature names and reviewed policy constraints. Existing files are never overwritten. Review the file before committing it. On another machine `adopt` shows those suggestions without enabling integrations, claiming threads or authorizing merges.

Initialize each worktree separately. Never copy `.delivery-kit/`, host identifiers, absolute executable paths, credentials, database files or backups into a shared profile. Local state includes worktree identity. A mismatched profile requires separate setup and review.

## Recovery

For installations with an ownership manifest, run the command first without `--apply`. Check paths and preserve intervening changes before repeating the same command with `--apply`.

| Command | Scope |
| --- | --- |
| `repair` | Recreate missing managed files from the local record. |
| `rollback` | Recover an interrupted transaction or restore the previous managed installation, one revision deep. |
| `uninstall` | Restore pre-install files or remove newly owned files. Keep project state and user data. |

If the installed runtime itself is missing, run the matching trusted checkout's `python -B plugins/software-delivery-kit/runtime/kit.py --root TARGET repair`. Review legacy files without a manifest manually. Never infer ownership from the name alone. The private `.delivery-kit/lifecycle/` records can include original configuration. Protect them like the source configuration and never commit them.

Recovery covers managed files. Keep independent backups for tracker history, user-edited instructions, project databases and knowledge exports. Retained state, caches, preferences, profiles and snapshots may remain after uninstall. For explicit instruction changes use [instruction snapshots](INSTALL.md#existing-project-instructions). Recheck readiness after recovery before resuming authorized work.
