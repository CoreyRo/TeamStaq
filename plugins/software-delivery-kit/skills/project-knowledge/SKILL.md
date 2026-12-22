---
name: project-knowledge
description: Find current project decisions and assess likely change impact with scoped source searches and verifiable references.
---

# Project knowledge

Use this procedure when `knowledge` is enabled. With context disabled in Custom mode, use the literal cache or direct scoped source queries. Leave disabled knowledge work to the owner.

Find decisions, implementations and change impact by scope, task key or symbol. Exclude generated QA and build folders at every depth from direct searches, corpus lists and GraphRAG. Apply runtime exclusions case-insensitively, including QA, QA-results, QA-reports, QA-artifacts, TestResults, test-results, coverage, build, builds, build-output, dist, bin and obj.

1. Keep mandatory [context](../context-efficiency/SKILL.md). Reuse current card facts, then cited lines or scoped `rg -n -F` on approved files. With context enabled, for approved SQLite-indexed facts use `search_knowledge` with `detail=adaptive`, `window="2"`. For broad, ambiguous or consequential work use full detail, `window="8"`. Check `sources[hit.source]`, lines and revision. Follow `next` as window with unchanged query/detail for gaps. Check conditions and exceptions in source. Refine misses. Limited hits cannot prove absence. Avoid duplicate reads, secrets and private state.
   For approved SQLite content, check `context get-index-health` and run `context sync` to reuse unchanged approved sources. Pass the complete additional reviewed allowlist when changing membership. Separate sources and checkpoints from the [disposable index](https://github.com/CoreyRo/TeamStaq/blob/main/CONTEXT.md). Exclude generated artifacts, logs, caches, dependencies and temporary files.
2. Resolve facts through the owning source. Use product records for decisions, the tracker for task status, code for behavior, and verification records for observed results. Label drafts, historical records, and stale summaries. Recheck drift-sensitive claims against the source that owns them.
3. For change impact, start with the actual changed paths or diff. Trace direct callers, consumers, public contracts, configuration, migrations, and relevant tests. Include the reason for each suspected impact and state any visibility gaps.
4. Report findings with a repository-relative path and line or heading when available. Distinguish confirmed references from hypotheses. For the optional separate literal cache, `knowledge index --refresh PATHS` rereads named approved sources and preserves other entries. Ordinary index with a complete reviewed list removes omitted paths. Verify results against live sources.

## Follow the saved knowledge choices

The setup skill asks for GraphRAG and MCP preferences in its grouped prompt. Read `.delivery-kit/preferences.json` before using these integrations. With `mcp=off`, skip MCP configuration and tools. Use direct source search or an approved local CLI where available.

- `graphrag=local` selects an isolated project-local workspace.
- `graphrag=existing` selects an already approved backend whose corpus, access, and provider scope cover this project.
- `graphrag=defer` skips graph preparation, indexing, and queries. Use local literal search or direct source search.

Use the [GraphRAG guide](https://github.com/CoreyRo/TeamStaq/blob/main/04-GraphRAG-and-MCP.md) and [runtime knowledge commands](https://github.com/CoreyRo/TeamStaq/blob/main/KNOWLEDGE.md) for the selected route. Before installing or configuring a provider, disclosing any project data remotely, or incurring possible cost, get explicit consent for the action and explain the provider, data destination, approved inputs, and potential cost. Leave GraphRAG pending while awaiting choices or required consent.

For an approved setup, review an explicit source allowlist and the resolved paths with the owner. Exclude secrets, private state, restricted files, and anything outside the approved list. For a local workspace, prepare it from the approved files with `graph-prepare`, review the prepared inputs and settings, then run `graph-index` using the approved executable and provider. For an already approved backend, confirm its isolation and run an authorized index or refresh of the reviewed corpus there. Run a real graph query against the resulting index. Use a known-answer question that spans two approved sources where possible and check the answer against the originals. Record the approved scope, index result, and query evidence. Report GraphRAG as verified only after observing a successful index and query against that corpus. A synthetic test can validate the workflow separately. If either check is blocked or fails, record it and continue with local literal search or direct source search.

## Maintain and recover knowledge

At setup and scope changes, compare the private reviewed allowlist with relevant changed, deleted and newly authored paths; use `context sync` for the approved MCP corpus. For literal-cache maintenance, refresh named paths and use the complete approved set to remove retired entries. Run `diagnose` against named candidates before repair. Candidate positions and reasons identify possible accidental exclusions without exposing file names, content or credentials. Privately inspect suspected legitimate documentation, preserve the credential and generated-output filters, and obtain approval for any source relocation or allowlist change. Refresh stale inputs only and preserve unaffected index entries.

Distinguish outdated owning documentation, stale indexes, unavailable retrieval services, incorrect connector settings and insufficient coverage. Use the maintenance diagnostic table and recovery procedures in the [runtime knowledge guide](https://github.com/CoreyRo/TeamStaq/blob/main/KNOWLEDGE.md#maintenance-and-recovery). Review source fingerprints, GraphRAG settings, embedding/model versions, output fingerprints, schema compatibility and receipt state. Compare CLI and authorized connector queries when diagnosing MCP; check the bound root, tool availability and sanitized startup errors. Observe the saved integration preferences, and keep any external provider or paid operation subject to prior owner authorization.

After an interruption, confirm writers have stopped. Use the SQLite recovery guide for context. Recover a corrupt literal cache with `knowledge index --refresh --replace COMPLETE_APPROVED_LIST`, and preserve the prior private graph workspace before replacing changed inputs. Revalidate approved routes and settings before retrying a graph index. Do not treat a missing receipt or successful indexing as proof of retrieval. If an integration remains blocked, use `direct-search` or scoped literal search over reviewed files.

Verify maintenance with representative known-answer queries from decisions, code and task references, including a cross-source question for graph retrieval and a known absent or excluded reference. Compare the answer and its citations against the owning live sources. Record expected and actual results, route, reviewed corpus/configuration scope and unresolved gaps privately; never include credentials or raw sensitive diagnostics.
