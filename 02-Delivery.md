# Deliver a vertical slice

This guide describes Full Studio. Apply only [enabled responsibilities](INSTALL.md#workflow-modes). In Orchestrator start with [owner-ready tasks](RUNTIME.md#owner-ready-tasks) and return evidence to the owner. In Custom use the owner’s brief without planning, skip card prerequisites without Kanban and hand off disabled stages without claiming their checks passed.

A slice lets a user achieve an observable outcome through normal inputs. Group work by product outcomes such as reporting or account management. Prioritize the next slice using feedback and actual dependencies. A milestone is an optional outcome marker.

## Plan the requested outcome

Use [slice planning](.agents/skills/slice-planning/SKILL.md) to turn owner intent into a milestone, a vertical slice and its [scenario cards](Templates/Slice.md). For ongoing feedback use [feedback intake](.agents/skills/feedback-intake/SKILL.md). PM checks relationships and real status through [board reconciliation](.agents/skills/board-reconciliation/SKILL.md).

**Worked example** · **EXPORT-01** · Export filtered orders as CSV

| Example card | User scenario | Observable check |
| --- | --- | --- |
| EXPORT-01.1 | From an orders list with two statuses, apply one filter and select Export CSV | The downloaded CSV has the agreed headers and exactly the matching rows |
| EXPORT-01.2 | Export an orders list whose matching order includes a comma and a line break in a text field | Opening the download with a CSV parser preserves the field as a single value |
| EXPORT-01.3 | Apply a filter with zero matches and select Export CSV | The download contains the agreed headers and no data rows |

Each card is scoped through the normal interface. The latter two extend the basic export flow and depend on it. Confirm with the owner whether the first scenario alone is sufficient for an initial release or whether all three belong in the approved slice. Decisions about behavior belong in the brief or parent record.

## Build and check

The Coordinator assigns temporary subagents as needed. PM handles intake and status without testing. The implementer runs focused checks. Independent QA evaluates the evidence and covers remaining acceptance criteria. If an independent check must wait for capacity, keep that gate open.

Use [specialist delegation](.agents/skills/department-delegation/SKILL.md) and the [verification stages](.agents/skills/verification-evidence/SKILL.md). For EXPORT-01.1 the developer checks filtering and reports the evidence to QA. QA exercises the uncovered download path against the same fixture. When the special-character scenario changes, preserve unrelated filtering evidence.

At [closure](.agents/skills/slice-operations/references/close.md) link the [review record](Templates/Pull-Request.md) to [evidence](Templates/Evidence.md) and record a short [retrospective](Templates/Retrospective.md). Keep the next slice paused until authorized.

## Optional optimization

The primary Coordinator uses [optimization-coordinator](.agents/skills/optimization-coordinator/SKILL.md) only when the owner explicitly activates it for a scoped goal. The Coordinator then assigns specialists directly under shared capacity and ownership limits.

Use bounded hill climbing. Set a baseline, metric, minimum improvement, correctness constraints, and time or trial limit. Change one variable at a time and compare under matching conditions. Keep a candidate only if it clears the threshold and preserves every constraint. Revert only the experimental change otherwise. Stop at the goal, a plateau, or the limit, whichever comes first. Report the best verified result and return to dormancy. Existing QA and release rules still apply.
