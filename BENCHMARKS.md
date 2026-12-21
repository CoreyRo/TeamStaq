# TeamStaq token estimates and benchmarks

[Back to TeamStaq](README.md)

## Project cost assumptions

Imagine a nontechnical project manager asking Astra to plan features, make cards, implement them, test the result and prepare release notes. In plain chat, the user brings the backlog, decisions and test results into each session by hand. There are no standing project instructions, MCP tools, retrieval system or agent workflow. With TeamStaq Full Studio the same user requests the same deliverables and uses returning workers, scoped retrieval and verified handoffs.

The high-reuse scenario budgets **3,868 tokens per task (3,810 instruction tokens plus one 58-token intake reply)**, extrapolating one [synthetic six-stage workflow](#measured-instruction-reuse) to each task. This is the only measured input. All other budgets are estimates, including how much rework, duplicate QA and context sharing TeamStaq prevents. We held implementation costs equal. Neither project was run end to end. Tool metadata, machine time and billing are outside this comparison.

| Estimated project tokens | Plain Astra | TeamStaq · high reuse | With fewer handoffs | Total saved vs. Astra with fewer handoffs |
| --- | ---: | ---: | ---: | ---: |
| Mature app · 100 tasks | 5,200,000 | 3,606,800 | 3,584,300 | **1,615,700 (31.1%)** |
| Large game · 250 tasks | 19,200,000 | 11,717,000 | 11,654,500 | **7,545,500 (39.3%)** |

### What could fewer handoffs save?

The budgets below already assume one Coordinator and high reuse. The last two columns above explore what happens if keeping decisions in one chat also eliminates one in four equally costly session recaps still in those budgets. We have no observed recap rate, so 25% is an illustrative assumption. If those recaps are already gone, use the high-reuse totals.

| Share of remaining recovery work avoided | Extra app tokens saved | App savings vs. Astra | Extra game tokens saved | Game savings vs. Astra |
| --- | ---: | ---: | ---: | ---: |
| 0% | 0 | 30.6% | 0 | 39.0% |
| 25% | 22,500 | 31.1% | 62,500 | 39.3% |
| 50% | 45,000 | 31.5% | 125,000 | 39.6% |

Only the 90,000 app and 250,000 game recovery budgets change. Instruction reuse, repeated explanations, coding, corrections and QA stay fixed. The detailed tables use the 0% row.

### Mature application · 100 tasks

An existing web and mobile application spans authentication, messaging, notifications, payments and administration. Several milestones require changes across clients and shared services.

| Estimated token use | Casual user in plain Astra | TeamStaq with high reuse |
| --- | ---: | ---: |
| Planning and backlog management | 180,000 | 110,000 |
| Project context retrieval | 650,000 | 220,000 |
| Implementation | 2,000,000 | 2,000,000 |
| Instructions and intake | 0 | 386,800 |
| Repeated explanations | 350,000 | 70,000 |
| Forgotten requirements and rework | 480,000 | 180,000 |
| QA and regression testing | 650,000 | 390,000 |
| Duplicate verification | 280,000 | 40,000 |
| Cross-session recovery | 420,000 | 90,000 |
| Documentation and release management | 190,000 | 120,000 |
| **Projected total** | 5,200,000 | 3,606,800 |

### Large game · 250 tasks

A Unity team develops combat, inventory, crafting, AI, progression, saves, UI and audio across multiple releases. The model assumes the team can reuse earlier decisions and verification evidence when the relevant inputs stay unchanged.

| Estimated token use | Casual user in plain Astra | TeamStaq with high reuse |
| --- | ---: | ---: |
| Architecture and planning | 600,000 | 350,000 |
| Codebase and project knowledge | 2,800,000 | 850,000 |
| Gameplay implementation | 6,000,000 | 6,000,000 |
| Instructions and intake | 0 | 967,000 |
| Repeated context and explanations | 1,800,000 | 300,000 |
| Cross-system integration fixes | 1,500,000 | 850,000 |
| Forgotten decisions and rework | 1,200,000 | 350,000 |
| QA and regression testing | 2,400,000 | 1,400,000 |
| Duplicate testing and builds | 1,100,000 | 150,000 |
| Session recovery and handoffs | 1,400,000 | 250,000 |
| Documentation and release management | 400,000 | 250,000 |
| **Projected total** | 19,200,000 | 11,717,000 |

### Accuracy, follow-up prompts and continuity

For an illustrative estimate, suppose a task with a missed requirement needs one correction cycle and two extra user prompts. Allocate 12,000 tokens per cycle for the app and 10,000 for the game, including the exchange and revised work. Divide each forgotten-requirements budget above by that cost. For example, 480,000 ÷ 12,000 gives 40 app tasks needing correction, leaving 60 of 100 passing on the first attempt.

| Scenario estimate | App · plain Astra | App · TeamStaq | Game · plain Astra | Game · TeamStaq |
| --- | ---: | ---: | ---: | ---: |
| Tasks needing a requirements correction | 40 | 15 | 120 | 35 |
| Tasks needing no requirements correction | 60% | 85% | 52% | 86% |
| Extra user prompts for corrections | 80 | 30 | 240 | 70 |
| Context and recovery tokens | 1,420,000 | 380,000 | 6,000,000 | 1,400,000 |

These are consequences of assumed budgets, **not measured accuracy or typical user behavior**. A task can need no requirements correction and still contain bugs. Context totals combine retrieval, repeated explanations and session recovery. All these costs are already counted above. To measure actual outcomes, compare similar tasks using the same model and acceptance criteria.

| Outcome | What to record |
| --- | --- |
| First-pass accuracy | Acceptance criteria passed before the first correction, divided by all criteria |
| Reprompting | User corrections per completed task, excluding scope changes |
| Continuity | Decisions the user had to repeat after a handoff or restart |
| Verification reuse | Checks repeated despite valid evidence for the same inputs and environment |
| Total cost | All input and output tokens across every participating chat and retry |

### When does the extra work pay off?

Each modeled task includes all six stages, from planning through closure. The budgets assume TeamStaq avoids 19,800 tokens per app task and 33,800 per game task before instruction costs. The “half” columns assume half as much work is avoided while charging the full instruction cost. Below 3,868 tokens of avoided work, even high reuse costs more than plain chat.

| Instruction delivery | Tokens including intake | App · full savings assumption | App · half | Game · full savings assumption | Game · half |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fresh workers | 7,200 | 24.2% | 5.2% | 34.6% | 12.6% |
| Returning workers | 5,610 | 27.3% | 8.3% | 36.7% | 14.7% |
| Returning workers with eligible decisions | 3,868 | 30.6% | 11.6% | 39.0% | 17.0% |

For example, at half the assumed benefit, the app saves (9,900 − 3,868) × 100 = **603,200 tokens**. The game saves (16,900 − 3,868) × 250 = **3,258,000 tokens**. The headline totals already include instruction reuse. Adding the retrieval and instruction percentages would double-count savings.

## Measured instruction reuse

In a six-stage synthetic workflow, the current TeamStaq compiler delivered **46.7% fewer instruction passage tokens** when workers retained their instructions and three handoffs qualified for shorter runtime decisions. All three columns use TeamStaq. The project estimates above compare different workflows and do not apply this percentage.

| Stage | Fresh workers | Returning workers | Returning workers with eligible decisions |
| --- | ---: | ---: | ---: |
| Planning | 784 | 784 | 784 |
| Design | 813 | 813 | 813 |
| Implementation | 702 | 172 | 172 |
| Smoke handoff | 1,456 | 926 | 342 |
| QA review | 1,562 | 1,562 | 990 |
| Closure | 1,825 | 1,295 | 709 |
| **Total** | **7,142** | **5,552** | **3,810** |

Run `python -B scripts/benchmark_login.py` with `tiktoken` installed to reproduce all three columns. The separate intakeTokens field counts the compact reply for one verified Linear code card (APP-123). The project tables add this once per task. Further checks, changed scope and tool framing can increase actual costs. The [fixture](scripts/benchmark_login.py) uses synthetic card states and passing evidence for closure. The same developer handled design through smoke, the coordinator returned for closure and QA started fresh. Counts cover passage bodies only, tokenized with `o200k_base`. They exclude board data, receipts, tool framing, code generation and replies. Edited procedures or missing evidence can require longer guidance.

## Measured context retrieval

The following small benchmark measures retrieved text only. It does not validate the project-wide projections above.

TeamStaq supplied **277 tokens instead of 551** across four benchmark tasks. The biggest reduction came when resuming paused work. Finding the checkpoint took **37 tokens of context**, down from 133.

| Task | Routed text baseline | TeamStaq FTS5 | Tokens saved | Reduction |
| --- | ---: | ---: | ---: | ---: |
| Resume paused work and find the checkpoint | 133 | 37 | 96 | **72.2%** |
| Review a failed export and route QA evidence | 141 | 57 | 84 | **59.6%** |
| Find earlier verification for a download | 141 | 82 | 59 | **41.8%** |
| Record duplicate feedback and keep its screenshot | 136 | 101 | 35 | **25.7%** |
| **All four tasks** | **551** | **277** | **274** | **49.7%** |

| Retrieval quality across four lookups | Routed files | SQLite FTS5 |
| --- | ---: | ---: |
| Required rule matches | 7/7 | 7/7 |
| Expected document matches | 11/11 | 11/11 |
| Extra document matches | 5 | 3 |
| Stale passages | 0 | 0 |

Run `python -B scripts/benchmark_context.py --tokens` with `tiktoken` installed. The baseline loads all standing rules and the routed procedure on each request. The keyword filter was tuned on these four tasks. Both columns count passage text using `o200k_base` and exclude metadata, generated replies and other session context.

[See the benchmark method, limitations and optional semantic search results](CONTEXT.md#measurements-from-the-workflow-upgrade).

## Progressive retrieval

We replayed 32 questions against the same private game design index using 1.7.1 and 1.8.0. Both used adaptive excerpts for specific facts and full passages for broader decisions. Progressive lookup requested two or eight hits respectively and shared citations within each page.

| Question set | 1.7.1 tokens | Progressive tokens | Saved | Required lines initially found by both |
| --- | ---: | ---: | ---: | ---: |
| 8 narrow facts | 15,139 | 5,325 | 64.8% | 10/10 |
| 24 broader decisions | 76,025 | 70,429 | 7.4% | 245/324 |
| **Total** | **91,164** | **75,754** | **16.9%** | **255/334** |

Reviewers identified required lines in advance. Both versions returned the same required lines with matching text and citations. For 23 broader questions the replay used those references to supply missing sections, adding 15,047 tokens to each side. This measures evidence coverage with scripted follow-up. It cannot establish independent answer accuracy or predict which gaps a model will catch. A lookup with few matches can cost more.

Run `python -B scripts/benchmark_progressive.py` with tiktoken for a separate public fixture. Across 14 cases both recovered 19/20 facts initially and 20/20 after one retry, with zero invalid citations. Routed lookup used 17,329 tokens and progressive used 12,943 (25.3% less). Both comparisons count compact request parameters and decoded results with o200k_base. They exclude tool definitions, reasoning and answers. The older test below uses a different accounting boundary.

## Adaptive knowledge lookup

For verified facts, reuse existing context. For a known file and term, start with a narrow literal search. When searching across indexed files, the [knowledge skill](KNOWLEDGE.md) recommends adaptive excerpts for specific lookups and full passages for broader questions. The default API response remains full. Mandatory instruction retrieval is unchanged.

| Search workload | Full passages | Adaptive excerpts | Difference |
| --- | ---: | ---: | ---: |
| Five targeted questions | 5,726 | 5,473 | 253 fewer (4.4%) |
| Two broad questions | 2,478 | 2,486 | 8 more |
| Two ambiguous questions | 3,632 | 3,567 | 65 fewer |
| Four exception and negation checks | 5,688 | 5,668 | 20 fewer |
| One absent term | 18 | 22 | 4 more |
| All 14 with adaptive requested every time | 17,542 | 17,216 | 326 fewer (1.9%) |
| All 14 with adaptive requested only for targeted questions | 17,542 | 17,289 | 253 fewer (1.4%) |

Both methods retrieved 19 of 20 expected facts on the first attempt. Both missed the same publication recovery fact. One narrower follow-up per method brought coverage to 20/20. All citations matched source lines and revisions. Neither returned hits for the absent term.

Run `python -B scripts/benchmark_lookup.py` with `tiktoken` and `o200k_base`. The [fixture](scripts/benchmark_lookup.py) counts compact JSON tool requests and results, including retries, across six synthetic Markdown files. The evaluator knows the expected facts and can detect a missing answer. Real users may miss gaps or need additional reads. Counts exclude tool definitions, host framing, model reasoning and responses. These are retrieval measurements, not end-to-end savings or a comparison with ripgrep.
