---
name: department-delegation
description: Assign scoped software work to functional owners and route evidence-backed events without overlapping ownership.
---

# Direct specialist delegation

Coordinator owns scope, architecture, sequencing, integration and verification. Honor holds, approvals and gates. Workers never delegate.

Run `kit.py intake KIND` before work and scope changes. For delivery with Kanban, add `--card ID --verified`. Attest live scope, links, dependencies and holds first. Resolve blockers. Without runtime check manually. Disabled planning: owner brief. No Kanban: task IDs. No orchestration: execute locally. No PM: report to Coordinator. Report smoke evidence or gaps.

For explicitly owner-authorized untracked maintenance, audits or other non-delivery assignments, run `kit.py intake KIND --ad-hoc`. The Coordinator may handle it directly or delegate independent outputs under the current capacity limits. Skip PM, QA and tracker routing for this assignment only. Perform appropriate scoped checks and report results to the owner. Preserve holds, approval boundaries and delivery gates. Delivery work requires normal delivery intake.

For delivery, use enabled stages and host events. PM never tests.

- Coordinator → PM: every instruction. With Kanban verify IDs and [links](../slice-planning/SKILL.md) before execution.
- Specialist → PM: `<ID> In progress` when work starts. For non-testable completion include evidence.
- Testable completion → independent QA only: [verified smoke](../verification-evidence/SKILL.md), changes and gaps.
- QA → PM: immediate `<ID> In review`, then `<ID> Pass|Fail <evidence link>`. Return defects directly to specialist.
- PM updates cards/release notes. Read back, batch only changed IDs/statuses to Coordinator. Escalate blockers/decisions separately. No routine QA copies.

For one routine delivery output, add `--direct` to normal intake and retain delivery gates. Parallelize independent outputs when useful before shared integration. One writer per resource. Load relevant host skills. Set lowest capable allowed model/effort explicitly. Economy for extraction/admin, standard for routine work, hard for complex reasoning, critical only for high risk. Keep Coordinator model. Host and owner capacity rules are authoritative. TeamStaq fallback defaults are 10 concurrent workers in [Normal Work](../normal-work/SKILL.md) and 30 in explicitly requested [Swarm](../swarm/SKILL.md). Apply actual runtime and stricter project limits. Count all temporary workers, including [optimization](../optimization-coordinator/SKILL.md), excluding the Coordinator. Send ID, owner, outcome, inputs, bounds, checks and handoff then [deltas](../context-efficiency/SKILL.md).

Track owner, status, dependencies, claims and next action. Verify launches, completion and release by event. [Reconcile](../pause-resume/SKILL.md) before reassignment. Preserve holds. No polling or quotas.
