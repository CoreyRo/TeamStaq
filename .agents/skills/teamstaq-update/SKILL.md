---
name: teamstaq-update
description: Use when the project owner says “Update TeamStaq” or asks to refresh an existing TeamStaq checkout, project setup, or Codex plugin from the official upstream.
---

# Update TeamStaq

Verify the existing Coordinator through [project administration](../project-administration/SKILL.md) before any chat action. Confirm the project root and read its instructions. Identify which surfaces exist and which the request covers. Read and preserve `.delivery-kit/preferences.json` and, only for enabled Markdown Kanban, `TEAMSTAQ-CARDS.md` where present. An update request covers retrieval of official TeamStaq source for verification. With `github=off`, skip GitHub project actions and PRs. Skip dashboard and GraphRAG operations during the update. With `mcp=off`, skip MCP configuration and probes.

- **Source checkout:** A Git clone of `https://github.com/CoreyRo/TeamStaq.git`.
- **Project installation:** Project-local skills, guidance, templates and, for a full setup, runtime and plugin files under `.delivery-kit/`. Older setups may omit this skill or use a subset of files.
- **Codex marketplace plugin:** A plugin installed through the user's Codex profile. A project-local marketplace entry pointing into `.delivery-kit/plugin` is part of the project installation.

Preserve project state, tracker data, evidence, indexes, credentials, and existing configuration. Keep project updates local. Changing a profile plugin requires explicit authorization for that surface. Indexing or transmitting project data requires separate approval.

## Fetch and verify the latest source

Use the official URL for a fresh check each time, even when the plugin version and current revision match. Use empty, disposable locations outside the target project for the source preview, candidate install, and rollback copies.

```sh
git ls-remote --symref https://github.com/CoreyRo/TeamStaq.git HEAD
git clone https://github.com/CoreyRo/TeamStaq.git "NEW_SOURCE"
git -C "NEW_SOURCE" remote get-url origin
git -C "NEW_SOURCE" rev-parse HEAD
```

Record the default branch and full commit from the remote response. Verify the clone's origin and HEAD against them. If they differ because the branch moved, repeat the verification. If upstream access fails, report that the latest revision is unverified and pause application. Review the installer, source changes, and plugin manifest at the verified commit before running any fetched code.

For an existing official source checkout that the user wants updated, verify its origin, confirm it is on the verified default branch, and check `git status --short --branch`. Only fast-forward a clean checkout after confirming its HEAD is an ancestor of the verified commit, using `git merge-base --is-ancestor` and `git merge --ff-only` against that verified commit after fetching it. Leave a dirty, detached, or diverged checkout in place and use the temporary clone for the project update.

## Preview and apply the project update

For an existing full project setup with a trusted baseline checkout of the installed revision, use the updater from the verified new source when present. Review its help and confirm it supports preview and apply. Use separate, non-nested directories for the target and both checkouts. Run from the root of the verified new checkout.

```sh
python -B scripts/update.py "TARGET" --baseline "OLD_SOURCE"
python -B scripts/update.py "TARGET" --baseline "OLD_SOURCE" --apply
```

Inspect the preview and address conflicts before applying. Keep a rollback copy and verify the result below. Use the manual workflow for tailored installations, an unknown baseline, or a verified checkout without the updater.

For a manual full project update, inspect a dry-run against the intended target. Use the verified checkout's installer to stage the candidate into an empty directory you created. For a skills-only project, omit `--setup` and narrow the comparison to the files the project adopted.

```sh
python -B "NEW_SOURCE/install.py" "TARGET" --setup --dry-run
python -B "NEW_SOURCE/install.py" "CANDIDATE" --setup
```

With `mcp=off`, include `--no-mcp` in both full-setup commands. The installer stops at differing files or incompatible config. Its real setup initializes state and writes configuration, so run the real setup only in the disposable candidate. Use the staged payload and installer file mapping to build the comparison. Exclude candidate state and generated configuration, including `.codex/config.toml` and `.agents/plugins/marketplace.json`, which contain target-specific paths. Leave them out of the update.

- Identify the previous installed revision from trusted installation records or known file hashes. Compare the current files to the old payload and the new candidate. An exact match to the old payload identifies a replaceable file. Review modified files as three-way diffs and preserve local guidance such as `AGENTS.md`.
- For a legacy install or unknown prior revision, review the exact diff and ownership of each affected file with the project owner before replacing it. The absent update skill may be added from the verified candidate when it belongs to this installation. Keep unknown files and deliberate omissions. For any unresolved file, leave it in place and report its path.
- Record the paths to create, replace, merge, or skip. Stop for links, Windows reparse points, concurrent edits, or conflicts. Back up the approved files and record which paths were absent. Recheck the compared bytes before changing each file, then apply only the reviewed changes. For runtime updates, confirm the set remains compatible and that no active consumer is using it during replacement.

## Refresh an authorized marketplace plugin

Run `codex plugin marketplace list` and `codex plugin list --marketplace teamstaq-marketplace` to identify the configured entry and installation. Use the actual verified marketplace name if it differs. Confirm it resolves to the official Git source. If this Codex exposes the command and the user authorized the profile change, refresh the named marketplace only.

```sh
codex plugin marketplace upgrade teamstaq-marketplace
```

This command refreshes a marketplace snapshot. Inspect the installed plugin separately and compare its loaded files or reported revision to the verified source. A matching version or successful marketplace refresh alone cannot establish the installed revision. If CLI support or installed-cache refresh is missing, use an explicit update action for that plugin in the Codex UI if available and authorized. Otherwise report the remaining marketplace work and offer the project-local installation path. Preserve the installed plugin and unrelated marketplace entries.

## Verify and roll back

Follow [project lifecycle](../project-administration/SKILL.md#project-lifecycle) for discovery, approved migrations, instruction reconciliation and scoped instruction updates. Verify local policy, domain rules, assignments and holds survived. Report unresolved conflicts and defer paused work.

For upgraded full setups preserve local preferences, checkpoints and the tracker. Only with context enabled and approved indexing, run `python -B .delivery-kit/runtime/kit.py context sync` from the target with the approved sources, then check `context get-index-health` and a known task. Do not auto-migrate other indexes. For full setups require doctor routing.checked, reload managed instructions including companions in this chat and apply intake before new work. Preserve holds. Compare the resulting health to the existing installation. In the trusted project session, check that the updated `teamstaq-update` skill and the project's existing TeamStaq skills are discoverable, and confirm the expected copies load. With `mcp=on`, use `codex mcp list` as a configuration check, then verify the configured local TeamStaq server with a client handshake and `tools/list`. When MCP is on and an approved local literal index already exists, use a read-only query against that index for a known result. When MCP is on, report absent or unreachable MCP separately from skill discovery.

```sh
python -B "TARGET/.delivery-kit/runtime/kit.py" doctor --root "TARGET"
```

For a runtime-managed change preview `kit.py rollback` and check the affected paths before an authorized `rollback --apply`. Confirm the recovery record covers this change. For manual updates use the matching file backups.

If project verification fails, restore backed-up files only if their current bytes still match what the update wrote. Remove only files created by this update that still match their staged bytes. Recheck health and leave concurrent changes for the owner to review. For a marketplace rollback, use a supported version-selection or restore action if the client offers one and the owner authorizes it. Otherwise report that the prior installed revision cannot be restored through the available interface.

Report the official branch and commit, each surface changed or skipped, local edits preserved, verification results, and any outstanding conflicts or rollback actions.
