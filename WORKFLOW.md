# TeamStaq workflow guide

[Back to TeamStaq](README.md)

## Choose how much of the workflow to hand over

**Full Studio** is the default. Give TeamStaq a product goal and it coordinates planning, Kanban, development, QA and release preparation. Choose it when you want one place to see what’s planned, what’s been verified and what still needs your approval.

**Orchestrator** is for teams with their own backlog, QA process and pull requests. Give TeamStaq a ready task, acceptance criteria and any constraints. It coordinates developers, runs focused smoke checks and returns changes, evidence and gaps to you. You skip the extra planning and release handoffs.

**Custom** lets you choose which workflow stages TeamStaq handles. For example, keep planning, Kanban and releases in your existing tools while TeamStaq coordinates development and independent QA.

| Capability | Standard Codex | Full Studio | Orchestrator | Custom |
| --- | :---: | :---: | :---: | :---: |
| Write code, run tests and review changes on request | ✅ | ✅ | ✅ | ✅ |
| Draft a plan or task list on request | ✅ | ✅ | ✅ | ✅ |
| Delegate parallel work on supported hosts | ✅ | ✅ | ✅ | ✅ |
| Manage milestones and break goals into slices | | ✅ | | Optional |
| Track project status, blockers and handoffs | | ✅ | | Optional |
| Maintain a Markdown or Linear Kanban board | | ✅ | | Optional |
| Delegate tasks directly and track ownership | | ✅ | ✅ | Optional |
| Reuse workers and send only changes on follow-up | | ✅ | ✅ | Optional |
| Require developer smoke checks before handoff | | ✅ | ✅ | Optional |
| Route remaining checks to independent QA | | ✅ | | Optional |
| Coordinate regression after slice completion | | ✅ | | Optional |
| Prepare milestone builds, PRs and release notes | | ✅ | | Optional |
| Maintain an indexed project knowledge base | | ✅ | ✅ | Optional |
| Load relevant instructions for each task | | ✅ | ✅ | Optional |

A checkmark means included. A blank means you manage that step yourself. The first three rows describe [Codex capabilities](https://developers.openai.com/codex/cli/features/). The remaining rows describe the ongoing TeamStaq workflow. Standard Codex here assumes no added project workflow. Available tools and permissions still apply.

**Try it in the Coordinator chat**

- **Full Studio** — “Plan the inventory overhaul, create cards and coordinate it through QA and release preparation.”
- **Orchestrator** — “Implement the attached inventory task, run focused checks and send me the diff and evidence. I’ll handle the PR.”
- **Custom** — “Keep my board and release process. Coordinate developers and QA, and use project knowledge and targeted context.”

[Set or change your mode](INSTALL.md#workflow-modes). Workflow mode selects the stages TeamStaq handles. Normal Work and Swarm set the total number of concurrent subagents. Enabling a feature never grants permission to merge, publish or deploy.

## Start with Codex

Open a chat for your intended project in Codex and paste this request. Keep that chat as your **⭐ Coordinator** and send new work requests there so project decisions and delivery evidence stay together.

```text
Act as my ⭐ Coordinator in this chat. Read https://github.com/CoreyRo/TeamStaq/blob/main/INSTALL.md and ask for the workflow mode, any Custom features and six setup choices in one prompt. Then set up this project with my choices, preserve existing files, and verify setup.
```

Codex needs access to the public source and permission to write in the project. The Coordinator asks once before setup about your workflow mode, tracker, GitHub, QA merge consent, dashboard, MCP and graph search. The defaults use project-local Markdown cards in `TEAMSTAQ-CARDS.md` and local MCP, with GitHub and the dashboard off and graph search deferred. The local workflow uses Python 3.10 or newer and needs no GitHub or Linear account. The [installation guide](INSTALL.md) covers direct Python use and manual Markdown setup.

Follow a worked example for [Kanban and QA on a web application](codex-software-development.md) or [coordinating Unity developers on a game](codex-game-development.md).

Ask “May QA merge approved changes after all gates pass?” alongside the other preferences. Default to **No** (`qa_merge=off`). The CLI accepts `--qa-merge on` or `--qa-merge off`. Enabling it requires managed QA and release plus `github=on`.

Use [delivery procedures](02-Delivery.md) for intake, QA, review and handoff. QA merging defaults off. Release requires separate approval.

## Register each assignment

Before substantive execution, including research or documentation, register the request from the project root with `python -B .delivery-kit/runtime/kit.py intake KIND [--card ID --verified]`. Choose `research`, `docs`, `mechanical`, `code`, `design`, `review` or `admin`. This read-only check returns the execution path, skill names and relative model tiers. The Coordinator maps tiers to available models and loads relevant project and host skills. It grants no authority and cannot intercept chat.

For explicitly owner-authorized untracked work, use `intake KIND --ad-hoc` and context operation `ad-hoc`. Handle it directly or delegate independent outputs. Skip PM, QA and tracker routing for that assignment. Verify the work and report to the owner. Preserve holds and authorization boundaries. For one routine delivery output use `--direct` to execute locally with normal gates.

For delivery with Kanban, pass --verified only after checking the approved tracker for the exact ID, scope, links, dependencies and holds. This is an attestation. The runtime cannot query Linear itself. Resolve ready=false (exit 2) before execution. Without Kanban omit both flags.

Check distinct cards separately. For independent outputs on one card use `intake research research docs --card ID --verified`. Give each output one writer and integrate once. Use economy for mechanical extraction, standard for routine analysis and writing. Reserve `--complexity hard` for difficult reasoning and `--complexity critical` for high risk. Recheck changed parts only. Follow the owner’s model rules and choose the lowest capable host model. A changed scope requires a new intake. One primary Coordinator owns the request; delegate only independent work, and verify enabled board state before using it.

The intake command is part of the documented operating flow; if the installed runtime does not recognize it, stop and update TeamStaq through the [supported upgrade path](INSTALL.md#update-teamstaq) before relying on it.

## Local context and recovery

**Bringing an existing project?** TeamStaq keeps your instructions and checks for conflicting settings. [Review the rules and recovery commands](INSTALL.md#existing-project-instructions) before handing off work.

Returning workers can reuse verified instructions and receive only changed board rows. Full Studio can shorten selected handoffs when the managed rules match and the card passes preflight. [Delivery options and recovery](CONTEXT.md#delivery-options) explain when full instructions return.

TeamStaq keeps mandatory rules in AGENTS.md, loads procedures from skills when needed and keeps changing project state in local records. The [context compiler](CONTEXT.md) combines the kernel, triggered rules, ranked passages and scoped live work. Markdown stays authoritative. SQLite FTS5 handles ordinary retrieval without a server, model download or cloud account.

For Orchestrator, see the [owner-ready task walkthrough](RUNTIME.md#owner-ready-tasks). For Full Studio, try this request from your project root.

```sh
python -B .delivery-kit/runtime/kit.py context get-context --role qa --operation ready_for_review --task "Check the filtered CSV download"
```

Use the [runtime guide](RUNTIME.md) for feedback, active assignments, checkpoints, recovery and the read-only MCP interface. The [optional CPU vector path](VECTORS.md) and [GraphRAG](04-GraphRAG-and-MCP.md) are separate choices. Keep exact-revision review, verified evidence, owner approval and release authority distinct.

In Full Studio, try it with one already requested change. Fill in the [slice template](Templates/Slice.md), run the scenario, and record the result in the [evidence template](Templates/Evidence.md). Use [Markdown Kanban](.agents/skills/markdown-kanban/SKILL.md) to manage the local board. Adopt a dedicated board or automate checks when recurring upkeep justifies it.

- [Install the kit](INSTALL.md) with Codex or Python and verify the local setup.
- [Set up your project](01-Setup.md) and record its starting point.
- [Follow the delivery workflow](02-Delivery.md) with the complete CSV example.
- [Use the runtime](RUNTIME.md) for local cards, worker activity, and project status.
- [Explore automation recipes](03-Automation.md) and their manual equivalents.

## Frequently asked questions

### Can I use TeamStaq with my existing Kanban board?

Yes. Full Studio supports project-local Markdown cards or an approved Linear project. If your team already manages its own backlog elsewhere, choose Orchestrator and supply a ready task. You keep the board and PR workflow.

### Can I coordinate multiple Codex agents without giving them merge access?

Yes. The primary Coordinator [assigns work directly to temporary subagents](CONTINUITY.md) for independent work as needed. Keep QA independent and QA merging off. Parallel work depends on your host’s capacity. [Normal Work and Swarm](CAPACITY.md) set concurrency limits independently of workflow mode.

### How does TeamStaq remember project decisions between Codex sessions?

TeamStaq saves project records and checkpoints locally. The [context compiler](CONTEXT.md) looks up relevant instructions, dependencies and evidence for the current role. A new session can resume from those records. Explicit holds stay in force.

### Do I need an MCP server or a vector database?

No. You can use the local Python CLI and SQLite text search with MCP off. [Vector search](VECTORS.md) and [Microsoft GraphRAG](04-GraphRAG-and-MCP.md) are optional.

### Does TeamStaq reduce Codex token usage?

It can reduce repeated context when a project spans many sessions. Coordination also uses tokens. Compare the [measured retrieval example](BENCHMARKS.md#measured-context-retrieval) with the [assumptions behind the project estimates](BENCHMARKS.md#project-cost-assumptions) before budgeting.

## Update TeamStaq

In your **⭐ Coordinator** chat, say **“Update TeamStaq.”** The Coordinator should fetch the official repository and plugin updates even when the installed version appears current, preserve local edits, and verify the refreshed setup. See [the update procedure](INSTALL.md#update-teamstaq).

If the project does not yet have the `teamstaq-update` skill, bootstrap it in the Coordinator chat with this request:

```text
Fetch and read https://github.com/CoreyRo/TeamStaq/blob/main/.agents/skills/teamstaq-update/SKILL.md, then follow it to update TeamStaq in this project. Preserve local edits and verify the result.
```

All temporary subagents count toward one limit. The Coordinator is excluded. Use the shared limits in the capacity guide. Host capacity and project rules can reduce these limits. If the limit is unset, Codex chooses its own default. [Worker capacity](CAPACITY.md) · [Codex configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference)

For upgrades, run `context sync` from the [installed entry point](CONTEXT.md#first-request) to refresh derived state. Preserve project-specific overrides, preferences and approved source lists.

## Try one slice

Open the CSV example packet, then use the [slice template](Templates/Slice.md) to plan an actual change you already requested. Describe what someone does through the normal interface, what they should observe, and where you will record the evidence.

## Copyable templates

- [Project instructions](Templates/AGENTS.md) and [product brief](Templates/Product-Brief.md)
- [Slice and board cards](Templates/Slice.md)
- [Test and delivery evidence](Templates/Evidence.md)
- [Pull request](Templates/Pull-Request.md) and [retrospective](Templates/Retrospective.md)

## Optional optimization

The primary Coordinator uses the optimization skill only when the project owner explicitly activates it. The Coordinator can then delegate independent tasks for a [bounded hill climb](02-Delivery.md#optional-optimization) against a measurable goal.

## Operating skills

Open a skill directly as Markdown or select it in Codex from the project where it is available. See the official [Codex skills guide](https://developers.openai.com/codex/skills/) for discovery and invocation.

| Skill | Use it for |
| --- | --- |
| [project-administration](.agents/skills/project-administration/SKILL.md) | Record scope, authority, and status |
| [optimization-coordinator](.agents/skills/optimization-coordinator/SKILL.md) | Coordinate an explicitly requested optimization effort |
| [normal-work](.agents/skills/normal-work/SKILL.md) | Organize routine delivery |
| [swarm](.agents/skills/swarm/SKILL.md) | Coordinate explicitly authorized parallel work |
| [specialist delegation](.agents/skills/department-delegation/SKILL.md) | Assign work, ownership, and handoffs |
| [slice-operations](.agents/skills/slice-operations/SKILL.md) | Plan and deliver an end-to-end user outcome |
| [project-knowledge](.agents/skills/project-knowledge/SKILL.md) | Find and verify relevant project knowledge |
| [verification-evidence](.agents/skills/verification-evidence/SKILL.md) | Connect acceptance to reproducible checks |
| [markdown-kanban](.agents/skills/markdown-kanban/SKILL.md) | Manage local delivery cards |
| `teamstaq-update` (see the [update procedure](INSTALL.md#update-teamstaq)) | Fetch and safely apply official TeamStaq updates |
| [context-efficiency](.agents/skills/context-efficiency/SKILL.md) | Retrieve the smallest useful context, minimize repeated worker context and coordinate efficiently while preserving correctness and safety. |
| [slice-planning](.agents/skills/slice-planning/SKILL.md) | Plan coherent milestones, vertical software slices, acceptance criteria, dependencies and sequenced implementation cards. |
| [feedback-intake](.agents/skills/feedback-intake/SKILL.md) | Capture ongoing owner feedback, references, corrections and retractions without confusing collection with authorization to implement. |
| [board-reconciliation](.agents/skills/board-reconciliation/SKILL.md) | Reconcile scoped tracker cards with actual ownership, dependencies, implementation, verification and release state. |
| [pause-resume](.agents/skills/pause-resume/SKILL.md) | Preserve compact durable checkpoints and safely reconcile interrupted or paused authorized delivery before resuming. |
| [dev-shutdown](.agents/skills/dev-shutdown/SKILL.md) | Safely shut down project development servers, build jobs, test runners, workers, applications, containers, VMs and services when authorized; preserve work and verify results. |
| [rule-audit](.agents/skills/rule-audit/SKILL.md) | Audit changes to a standing rule across canonical procedures and generated projects. |

### Optional project capabilities

Load only the skills relevant to an approved assignment. Adapt checks to the project's devices, standards and release constraints. Engine-specific development, lighting, animation and music remain separate.

| Skill | Use it for |
| --- | --- |
| [visual-qa](.agents/skills/visual-qa/SKILL.md) | Compare a rendered surface against an approved visual reference. |
| [ui-consistency](.agents/skills/ui-consistency/SKILL.md) | Design or check interface components against a project design system. |
| [accessibility](.agents/skills/accessibility/SKILL.md) | Evaluate accessibility of a changed user journey against its agreed standard. |
| [performance-budget](.agents/skills/performance-budget/SKILL.md) | Measure a change against an approved performance budget. |
| [build-delivery](.agents/skills/build-delivery/SKILL.md) | Prepare a milestone artifact and controlled handoff. |
| [installer-verification](.agents/skills/installer-verification/SKILL.md) | Check install, upgrade, repair and uninstall behavior in isolation. |
| [data-migration](.agents/skills/data-migration/SKILL.md) | Verify persistence and schema migration without risking user data. |
| [asset-provenance](.agents/skills/asset-provenance/SKILL.md) | Establish usage rights and traceability for assets in a deliverable. |
