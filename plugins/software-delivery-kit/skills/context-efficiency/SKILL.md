---
name: context-efficiency
description: Retrieve the smallest useful context, minimize repeated worker context and coordinate efficiently while preserving correctness and safety.
---

# Context efficiency

At setup, upgrade or rule changes, run `kit.py instructions audit` and follow [project administration](../project-administration/SKILL.md#project-lifecycle). Preserve overrides and approvals. Resolve conflicts with the owner before affected work. Preferences grant no authority. Refresh only approved sources. Never index or disclose other content without approval.

At intake, handoff, scope change, interruption and resume read governing rules, selected procedures and relevant live state. Expand only for gaps.

- With context enabled request `get_context` first with task, role, explicit operation and relevant slice scope. With MCP off use `python -B .delivery-kit/runtime/kit.py context get-context --role ROLE --operation OPERATION --task "TASK"`. Apply the root kernel and triggered rules. In Custom mode with context disabled, read governing Markdown and enabled live state directly. Check citations against Markdown and state against enabled tracker and checkpoints. Retrieval grants no authority.
- Use a stable, unique recipient per worker chat and pass it on every request (CLI `--recipient`). Pass that recipient's `kernelReceipt` as `retained` (CLI `--retained`) only while it retains full instructions for the same project, role and scope. On `kernelReused` apply retained instructions, new passages and live state. Replace the receipt on a full response. Omit after compaction, restart, missing context or uncertainty. Never transfer receipts.
- Start with token budgets of 3000 Coordinator, 1400 implementation, 1000 PM, 1800 QA and 2000 research. Allow mandatory overflow. Inspect owning sources for gaps or stale retrieval. Reuse verified facts, then known lines, scoped search or enabled [progressive lookup](../project-knowledge/SKILL.md).
- Supply Coordinator planning context and decisions, PM scope, relationships and status evidence, specialists contracts and ownership, QA acceptance, evidence, risks and target. Expand as required.
- Honor blocked decisions. Acknowledge `liveReceipt` only for the same recipient with retained snapshot and verified liveDelta decoder. On uncertainty use `--delivery full` without receipts.
- Reuse suitable workers, send scoped briefs to replacements and send only changed requirements, dependencies, blockers and decisions to returning workers.
- Batch independent reads. Summarize logs by result, relevant error and artifact. Send compact events via [direct routing](../department-delegation/SKILL.md).
- Preserve necessary source inspection, independent review, approval, safety and [verification evidence](../verification-evidence/SKILL.md). Resolve uncertainties before acting. Token savings never justify guessing or skipping a gate.
