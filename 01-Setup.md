# Set up your project with TeamStaq

## Choose the workflow

Ask for [workflow mode and integrations](INSTALL.md#workflow-modes) together. Default to Full Studio. In Orchestrator, accept owner-ready tasks and return developer evidence directly. Leave planning, board, QA, PRs and release with the owner. In Custom, apply only the selected responsibilities. Preserve all project gates. Skip the sections below for disabled stages.

## Start with the project owner

Record the goal and boundaries in the [product brief](Templates/Product-Brief.md). Ask the owner to identify who can authorize scope, change the work tracker, review and merge changes, and publish a release. Record which sources are authoritative for each decision. One person can fill multiple roles.

Keep one ⭐ Coordinator chat. PM and QA are workflow responsibilities. With orchestration enabled, the Coordinator assigns temporary subagents directly as needed. They all share [one pool](CAPACITY.md) of up to 10 concurrent subagents in Normal Work or 30 in explicitly requested Swarm, excluding the Coordinator. Keep independent QA and required independent review separate from implementation.

| Role | Responsibility |
| --- | --- |
| Owner | Defines the outcome and authorizes scope and release decisions |
| Coordinator | Plans milestones and vertical slices, resolves dependencies and assigns authorized work directly to specialists |
| PM | Searches existing coverage, administers the tracker, verifies parent and milestone relationships, and reports verified status |
| Card owner | Implements and verifies the assigned scenario within its write scope |
| Independent QA | Accepts completed testable cards, checks uncovered acceptance, records verdicts, and routes defects |
| Reviewer | Reviews evidence and changes under the project's review rules |
| Acceptance owner | Exercises the integrated user workflow and records the result |

Required for this workflow are written scope, observable acceptance, accountable ownership, a coherent milestone and slice, focused card checks, and integrated acceptance before marking delivery complete. A dedicated tracker, dashboard, parallel workers, and automation are optional. A Markdown list can serve as the tracker. Track only work the project owner explicitly requests. Record unsolicited discoveries in the current handoff as observations pending an owner decision. Follow [slice planning](.agents/skills/slice-planning/SKILL.md) and [specialist delegation](.agents/skills/department-delegation/SKILL.md).

## Establish the baseline

When explicitly authorized to start development on a new project, create the smallest runnable project using its stack's documented setup. Record its entry point and an initial check with an observable result. For an existing project, read its instructions first. Locate its source, tests, build procedure, and current delivery process. Record the current revision or snapshot, pre-existing changes, and known check failures. Preserve existing work and update the template to fit the repository.

Have the technical owner run the project's documented focused baseline procedures where available. Record regression and build commands for slice and milestone completion respectively. PM never tests. Record commands and outcomes in [test and delivery evidence](Templates/Evidence.md). Mark missing procedures and skipped checks explicitly. Reuse the same commands when validating your first change.

## Choose a local setup

Use the [one-paste Codex setup or the Python installer](INSTALL.md) to add project-local instructions and skills and initialize the runtime. Setup preserves existing work and starts without example tasks. Use `--setup --demo` only in a fresh demonstration project. Follow [project administration](.agents/skills/project-administration/SKILL.md#project-lifecycle) to review discovery and reconcile existing instructions and [active assignments](CONTINUITY.md). Authorize project indexing separately. The [context subsystem](CONTEXT.md) uses SQLite and FTS5, with optional local semantic ranking. GraphRAG remains an optional integration. Keep `.delivery-kit/` local and ignored by Git. Never commit its local state. To maintain the workflow by hand, adapt [the project instructions template](Templates/AGENTS.md) and copy only the templates your team wants to maintain.

Suggested layout for a new project. Adapt the documentation directory and retain existing source and test locations.

```text
project/
  AGENTS.md
  docs/
    Product-Brief.md
    delivery/
      Slice.md
      Evidence.md
      Pull-Request.md
      Retrospective.md
```

Fill in these placeholders with verified project commands. Text in angle brackets is a placeholder, not a command to run.

```text
<install command>
<local launch command>
<focused check command>
<full regression command after slice completion>
<build command at milestone completion or explicit earlier request>
```

Begin with [one requested vertical slice](02-Delivery.md).
