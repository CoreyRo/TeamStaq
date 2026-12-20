# OpenAI Codex workflow for software development with Kanban and QA

[TeamStaq](README.md) runs planning, implementation, independent QA and release preparation from one ⭐ Coordinator chat. This Full Studio example follows a bug from the backlog to a release decision.

**The bug** — A support agent filters orders to “Paid” and exports a CSV. The file includes unpaid orders. The fix needs to cover both the visible table and the server that generates the file.

## Start with a request the team can verify

After [setting up Full Studio](INSTALL.md#workflow-modes), paste this into the Coordinator chat in the affected project.

```text
Fix the orders CSV export so it respects the status filter across all pages.
Check our backlog first and reuse existing cards. Use a test account and synthetic orders.
Keep the current column order and access controls. No changes to the reporting UI.
Show me the plan, blockers and acceptance criteria before editing code.
```

## Turn one bug into a Kanban workflow

Use the [Markdown board](.agents/skills/markdown-kanban/SKILL.md) or an approved Linear project. The IDs below are examples. Keep existing tracker IDs when the work is already recorded.

| Card | Owner | Acceptance evidence |
| --- | --- | --- |
| CSV-41 · Filtered export | Coordinator | The export contains every matching order and no other rows. |
| CSV-41.1 · Send the active filter | Client developer | The export request includes the selected status, even on page two. |
| CSV-41.2 · Apply the filter | API developer | The query respects both the status and the account boundary. |
| CSV-41.3 · Check the downloaded file | QA | The exported IDs match the expected IDs across pages. |

The Coordinator assigns temporary subagents directly as each stage needs them. All stages share [one limit](CAPACITY.md) of 10 concurrent subagents in Normal Work or 30 in explicitly requested Swarm, excluding the Coordinator.

Agree on the request format first. The client and API developers can then work in parallel if they own separate files. If both need the same schema file, assign one writer.

## Check the result before closing the cards

Create a fixture with two paid orders on different pages, one unpaid order and one paid order belonging to a different account. For this example, only IDs 101 and 105 should appear.

| Order ID | Account | Status | Expected in export |
| --- | --- | --- | --- |
| 101 | A | Paid | Yes |
| 102 | A | Unpaid | No |
| 105 | A | Paid | Yes |
| 106 | B | Paid | No |

The expected result is a test specification. Record the actual download separately. If a developer has already verified the query, QA can concentrate on the browser download and any unverified account boundaries. Reuse evidence only while the relevant code, configuration and test inputs match.

## Resume after an interruption

From the installed project root, inspect the saved workflow and local context index.

```sh
python -B .delivery-kit/runtime/preferences.py --root . --show
python -B .delivery-kit/runtime/kit.py context get-index-health
```

Then ask the Coordinator to read the active tracker and checkpoint, summarize open gaps and wait for any outstanding approval. A healthy index tells you that local context is available. It says nothing about whether the export passed.

## Prepare the release

After the slice is complete, check uncovered regression risks. Verify the build at the milestone. A draft release note might read “CSV downloads now respect the active order status across all pages.” Keep the PR, review decision and release approval linked to the tested revision.

[Use the evidence template](Templates/Evidence.md) · [Read the delivery guide](02-Delivery.md) · [Compare TeamStaq modes](README.md#choose-how-much-of-the-workflow-to-hand-over)
