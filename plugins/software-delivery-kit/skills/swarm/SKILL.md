---
name: swarm
description: Coordinate explicitly requested parallel execution for a bounded software assignment with independent workers and shared resources.
---

# Swarm

Follow [context efficiency](../context-efficiency/SKILL.md) for context retrieval and worker reuse.

Delegate only with orchestration enabled. Follow [mode-aware intake](../department-delegation/SKILL.md). Follow the corresponding delivery or ad hoc intake route.

Use Swarm only on explicit request for the current assignment. Keep it active through handoffs and resumes until the assignment ends or the owner changes mode. Start the next assignment in Normal Work. Confirm approved scope, expected outputs, dependencies and resources.

1. Apply the readiness and exclusive ownership procedure in [direct delegation](../department-delegation/SKILL.md). Confirm actual host capacity before launch.
2. Follow the host and project limits in direct delegation. Fill available capacity with ready independent work. Use fewer slots when there is less ready work, lower available capacity, or stricter instructions. Keep dependent work serial and avoid creating work to fill slots. Give each worker a bounded assignment, acceptance checks, reporting expectations, and stopping conditions. Keep allocation and reassignment with the primary Coordinator.
3. Track assignments, interruptions and releases using the [active-work register](../department-delegation/SKILL.md).
4. Integrate outputs in dependency order, release workers and resources at closure, and follow [direct routing](../department-delegation/SKILL.md) and [verification evidence](../verification-evidence/SKILL.md) for handoffs and evidence. If parallel capacity is unavailable, report the limit and use a scoped serial plan.



[Worker capacity and Codex setup](https://github.com/CoreyRo/TeamStaq/blob/main/CAPACITY.md)
