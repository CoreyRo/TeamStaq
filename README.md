# TeamStaq · AI agent orchestration for OpenAI Codex

**One developer. An entire studio.**

Run large software projects and games from one Codex chat. TeamStaq turns a product goal into milestones and Kanban cards, coordinates parallel coding agents, tracks QA evidence and prepares pull requests and release notes. You decide when to ship.

Your ⭐ Coordinator assigns work directly to temporary subagents as needed. Planning, development, QA and release preparation are stages of the same workflow. You manage them from one chat.

The Coordinator [checks each assignment](WORKFLOW.md#register-each-assignment) before execution, including research and documentation, and routes it to the lowest capable model allowed by your settings.

[Normal Work](CAPACITY.md) supports direct execution and useful independent delegation. Swarm is explicitly requested for the current assignment. Host and project limits apply.

**[Get started](#start-with-codex) · [Compare modes](#choose-how-much-of-the-workflow-to-hand-over) · [App example](codex-software-development.md) · [Unity game example](codex-game-development.md)**

## Casual Astra chat vs. optimized TeamStaq

Same app or game, same coding budget. A casual user asks Astra to handle planning, cards, development and QA in plain chat with no project instructions, MCP or retrieval. TeamStaq Full Studio carries decisions, work status and test evidence across sessions.

| Estimated project tokens | Plain Astra | TeamStaq · high reuse | With fewer handoffs | Total saved vs. Astra with fewer handoffs |
| --- | ---: | ---: | ---: | ---: |
| Mature app · 100 tasks | 5,200,000 | 3,606,800 | 3,584,300 | **1,615,700 (31.1%)** |
| Large game · 250 tasks | 19,200,000 | 11,717,000 | 11,654,500 | **7,545,500 (39.3%)** |

<sub>The last two columns assume one Coordinator cuts the remaining session recovery budget by 25%. This is a projection. Both TeamStaq scenarios use 3,868 tokens per task for instructions and intake. If TeamStaq avoids half the projected repetition and rework, savings fall to **11.6% for the app** and **17.0% for the game**. Small tasks can cost more. [See the budgets, estimated reprompts and assumptions](BENCHMARKS.md#project-cost-assumptions).</sub>

## Measured benchmarks

| What we measured | Baseline | Optimized | Fewer tokens |
| --- | ---: | ---: | ---: |
| Six workflow stages · fresh agents vs. returning agents with verified handoffs | 7,142 | 3,810 | **46.7%** |
| Four knowledge lookups · routed files vs. SQLite search | 551 | 277 | **49.7%** |
| [32 real project lookups](BENCHMARKS.md#progressive-retrieval) · 1.7.1 vs. progressive, including scripted source checks | 91,164 | 75,754 | **16.9%** |

SQLite retrieval found **7/7 required rules** and **11/11 expected document matches**, with three extra matches and no stale passages. These synthetic benchmarks measure instruction text and retrieval quality. They don’t measure coding accuracy or total costs against Astra.

[Reproduce the benchmarks](BENCHMARKS.md#measured-instruction-reuse) · [Check retrieval results](BENCHMARKS.md#measured-context-retrieval)

## Choose how much of the workflow to hand over

- **Full Studio** manages the software development lifecycle from planning through release preparation.
- **Orchestrator** coordinates developers and smoke tests while you manage the board, QA and PRs.
- **Custom** lets you choose individual responsibilities.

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

Blank cells mean you manage that step. [Standard Codex features](https://developers.openai.com/codex/cli/features/) depend on your host and permissions.

## Project memory and handoffs

- **Local-first retrieval** uses SQLite FTS5 with optional vector search, MCP and GraphRAG.
- **Returning agents** receive changed requirements and board updates. QA reuses valid evidence and checks uncovered scenarios.
- **[Existing projects](LIFECYCLE.md)** keep their instructions and work in progress. [Resume assignments](CONTINUITY.md), [import project knowledge](MIGRATION.md) and recover managed files.
- **[Local diagnostics](DIAGNOSTICS.md)** flag stale context and ownership gaps. Preview reversible cleanup or run it on request. Usage counters are opt-in.

For explicitly authorized untracked maintenance and audits, ad hoc intake lets the Coordinator perform direct work and scoped verification without PM, QA or tracker routing. Delivery retains its normal gates.

## Start with Codex

Open your project in Codex and paste this into your **⭐ Coordinator** chat.

```text
Act as my ⭐ Coordinator in this chat. Read https://github.com/CoreyRo/TeamStaq/blob/main/INSTALL.md and ask for the workflow mode, any Custom features and six setup choices in one prompt. Then set up this project with my choices, preserve existing files, and verify setup.
```

With MCP enabled, ask the Coordinator to [verify MCP in this chat](INSTALL.md#verify-mcp-in-codex) after setup or updates. If tools remain missing or stale after reconnecting, save work, fully quit and restart Codex, reopen the same project and chat, then say **verify MCP**.

Python 3.10+ · Local Markdown or Linear · QA merging off by default · Release requires separate approval.

[Install](INSTALL.md) · [Update](INSTALL.md#update-teamstaq) · [Workflow guide](WORKFLOW.md) · [Skills](WORKFLOW.md#operating-skills) · [Templates](WORKFLOW.md#copyable-templates) · [Context and MCP](RUNTIME.md) · [Codex plugin](plugins/software-delivery-kit)

Created by Corey Rodems ([@CoreyRo](https://github.com/CoreyRo)) · [Credits](CREDITS.md)
