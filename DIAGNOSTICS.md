# Local diagnostics and optional measurement

Run the installed CLI from the project root. These checks require no account or remote connection.

```sh
python -B .delivery-kit/runtime/kit.py doctor
python -B .delivery-kit/runtime/kit.py optimize --budget 1400
```

## Read the doctor report

Check `needsAttention` and follow the actions in `operations.issues`. A successful command means the report ran. It grants no permission to start work, lift holds, accept evidence or release. A missing or unreadable profile produces an incomplete report and skips integration checks. Repair project preferences before relying on the results.

- **Instructions.** Review conflicts with the owner using `instructions audit`. Semantic review counts identify prose requiring judgment.
- **Tracker.** Counts, unresolved dependencies, missing ownership, orphaned worker claims, overlaps and holds describe the local runtime snapshot. Confirm Markdown board contents or authorized Linear state separately. Doctor only checks that a selected local board exists and has content. It never contacts Linear.
- **Knowledge.** Check context index freshness and literal knowledge source drift when enabled. Read governing Markdown directly during degradation. Sync only reviewed sources and verify a known citation afterward.
- **MCP.** With MCP enabled, Python 3.11+ can inspect the project TOML entry and local runtime target. Python 3.10 leaves TOML verification to the owner. A configured entry can still fail to launch. Doctor never executes a configured command. With MCP enabled, `doctor --probe-mcp` optionally checks the current runtime over isolated stdio. Its result is separate from host availability. A null `reachable` means host connectivity is unknown. Follow [live chat verification](INSTALL.md#verify-mcp-in-codex) to check the project and loaded runtime. Use CLI fallback until verified. With MCP disabled, skip that check.

## Review instruction cost

`optimize` estimates the size of root instruction sources at one token per four UTF-8 bytes, rounded up per source. The default budget is 1,400 estimated tokens. The read-only preview identifies costly sources, repeated prose and superseded declarations by file and line. It displays up to 30 findings and 30 automatic candidates. Compare the scope of both declarations before consolidating. Preserve required rules, owner decisions and approval gates.

### Apply or undo a reviewed optimization

With owner authorization, use the preview's `snapshot` in place of `HASH`. Apply removes adjacent identical TeamStaq report language, report format or test command declarations from the same root instruction file. It leaves the managed companion, fenced examples, repeated prose, integration gates and cross-file preferences untouched. Conflicting declarations or stale previews block application. Use `instructions audit` to review ambiguous rules with the owner.

```sh
python -B .delivery-kit/runtime/kit.py optimize --apply --snapshot HASH
python -B .delivery-kit/runtime/kit.py instructions audit
python -B .delivery-kit/runtime/kit.py context sync
```

Before applying any edits, the runtime stores the original instructions and saved settings in the ignored local file `.delivery-kit/optimize-HASH.json`. Keep backups private. Apply reports changed files and the estimated instruction cost after cleanup. Repeating the preview should find no remaining automatic candidates.

If the owner has explicitly authorized automatic cleanup, run `python -B .delivery-kit/runtime/kit.py optimize --auto`. This one-shot command computes a fresh preview and applies the same restricted changes using that snapshot. It stops on conflicts or changed inputs. Save the returned `snapshot` for undo. The command does not enable any recurring work. Audit and refresh context after a change.

To undo, run `python -B .delivery-kit/runtime/kit.py optimize --restore HASH` with the **original** snapshot. Restore refuses to overwrite intervening edits or changed preferences. Review any conflicts manually. Audit and refresh context again after restoration.

## Opt in to project-local counters

```sh
python -B .delivery-kit/runtime/kit.py metrics show
python -B .delivery-kit/runtime/kit.py metrics enable
python -B .delivery-kit/runtime/kit.py metrics add --prompts 4 --corrections 1 --accurate 3 --inaccurate 1
python -B .delivery-kit/runtime/kit.py metrics add --evidence-reused 2 --handoffs 1 --rework 1
python -B .delivery-kit/runtime/kit.py metrics add --input-tokens 750 --output-tokens 240
python -B .delivery-kit/runtime/kit.py metrics disable
python -B .delivery-kit/runtime/kit.py metrics reset
```

Collection defaults off. Run only the commands needed. Each `add` increments totals. Enter only measured counts for the current reporting period. Define the unit of reviewed accuracy and rework before comparing projects. Supply actual token counts only from a trusted usage report. Missing values remain null. Counters cannot infer subscription usage, monetary savings, correctness or time saved.

- `observed` counts CLI context requests, cache hits, kernel receipt reuse and live deltas. MCP reads never increment counters.
- `estimatedTokens` measures serialized full and delivered packets plus mandatory passage text in the full packet. These quantities overlap. Compare packet estimates directly and keep them separate from `reportedModelTokens`.
- `reported` contains manual observations. No prompt text, model output, filenames or evidence bodies are stored in these counters.

Totals stay in ignored `.delivery-kit/metrics.json`. Disable stops collection and preserves totals. Reset clears both aggregate totals and the local SQLite retrieval history exposed by `context metrics`. It keeps the opt-in setting and preserves indexed sources and retrieval cache. To stop future collection and clear prior measurements, disable first and then reset with no other writers active. Check both reports after any interrupted reset. Backups are separate. No counters are uploaded. A locked or damaged aggregate file can leave counts incomplete. Confirm no writer is running before investigating a stale `metrics.lock` directory.
