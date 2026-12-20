---
name: department-delegation
description: Assign scoped software work to functional owners and route evidence-backed events without overlapping ownership.
---

# Direct specialist delegation

Coordinator owns scope, architecture, sequencing, integration and verification. Honor holds, approvals and gates. Workers never delegate.

Run `kit.py intake KIND [--card ID --verified]` before work and scope changes. Attest live scope, links, dependencies and holds first. Resolve blockers. Without runtime check manually. Disabled planning: owner brief. No Kanban: task IDs. No orchestration: execute locally. No PM: report to Coordinator. Report smoke evidence or gaps.

Use enabled stages and host events. PM never tests.

- Coordinator → PM: every instruction. With Kanban verify IDs and [links](../slice-planning/SKILL.md) before execution.
- Specialist → PM: `<ID> In progress` when work starts. For non-testable completion include evidence.
- Testable completion → independent QA only: [verified smoke](../verification-evidence/SKILL.md), changes and gaps.
- QA → PM: immediate `<ID> In review`, then `<ID> Pass|Fail <evidence link>`. Return defects directly to specialist.
- PM updates cards/release notes. Read back, batch only changed IDs/statuses to Coordinator. Escalate blockers/decisions separately. No routine QA copies.

Parallelize independent outputs before shared integration. One writer per resource. Load relevant host skills. Set lowest capable allowed model/effort explicitly. Economy for extraction/admin, standard for routine work, hard for complex reasoning, critical only for high risk. Keep Coordinator model. Exclude it from [Normal Work](../normal-work/SKILL.md) 10 or explicit [Swarm](../swarm/SKILL.md) 30 throughout. Include [optimization](../optimization-coordinator/SKILL.md). Honor lower limits. Send ID, owner, outcome, inputs, bounds, checks and handoff then [deltas](../context-efficiency/SKILL.md).

Track owner, status, dependencies, claims and next action. Verify launches, completion and release by event. [Reconcile](../pause-resume/SKILL.md) before reassignment. Preserve holds. No polling or quotas.
