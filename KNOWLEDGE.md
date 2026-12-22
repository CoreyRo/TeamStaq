# Project knowledge

TeamStaq provides an operational context compiler and a separate literal knowledge index. Start with [operational context](CONTEXT.md) to retrieve applicable rules, skills, decisions, dependencies and live delivery state from the project-local SQLite database. For approved content accessed via MCP search_knowledge, maintain the SQLite corpus with context sync. The separate literal knowledge cache is an optional project-local lookup over reviewed source files. Pass the target project as `--root`. The examples assume `kit.py` is in the current directory and the target has already been initialized.

```sh
python kit.py context --root ./project sync README.md docs/export.md
python kit.py context --root ./project search-knowledge --query "Export filtered orders"
python kit.py context --root ./project get-index-health
```

For facts already verified and current, reuse them. Read known source lines directly. If you know the term and approved file, use a scoped literal search such as `rg -n -F -- "retry delay" docs/export.md`. Respect exclusions. Avoid paying for both searches when one answers the question.

For a specific lookup across approved indexed sources, use MCP `search_knowledge` with `detail=adaptive` or run the following command.

```sh
python kit.py context --root ./project search-knowledge --detail adaptive --window 2 --query "retry delay"
```

Start with two hits for a narrow fact. For broad, ambiguous or consequential questions use `--window 8` with full detail. Each hit references its path and revision in `sources[hit.source]` on that page. If evidence is incomplete, pass `next` unchanged as the next window with the same query and detail. Restart on stale results. Check the owning section for exceptions before relying on an excerpt. Omit the window for the original flat list.

Adaptive lookup keeps the same ranked candidates and can narrow long passages to contiguous blocks around literal matches. Check the path, line range, revision and optional heading. An `excerpt: true` result is partial. Read surrounding lines when conditions or exceptions matter. Use default full detail for broad, ambiguous or consequential questions. Refine the terms if the right source is missing. Both modes return up to eight ranked candidates. Neither proves absence. Rules, skills, declared decisions and required sources retain their normal passages. Mandatory context, approvals and index permissions remain unchanged.

Context sync includes the installed governing Markdown and kit-owned skills automatically. The arguments form the complete additional owner-reviewed Markdown list; omitted additional paths are removed when supplying a replacement list. With no paths, sync retains the prior reviewed list. Resolve missing files or supply a complete replacement list before pruning. Context uses FTS5 by default, with [optional local semantic retrieval](VECTORS.md). The context compiler applies mandatory rules and explicit dependencies before ranking and budgeting additional passages. Markdown remains authoritative and local delivery state remains in `.delivery-kit/state.json`.

The literal index is independent of the SQLite context corpus. Its commands support explicitly reviewed text and source files. In Custom mode with knowledge enabled and context disabled, use literal knowledge or direct scoped source search. With knowledge disabled, use the enabled context tools for governing material and direct source inspection as needed.

```sh
python kit.py knowledge --root ./project index README.md docs/export.md
python kit.py knowledge --root ./project search "Export filtered orders"
python kit.py knowledge --root ./project status
python kit.py knowledge --root ./project impact docs/export.md
```

Supply the complete reviewed file list to ordinary index commands; omitted entries are removed. To reread only named approved files while preserving other cached entries, use `knowledge index --refresh PATHS`. To force a complete replacement, including corrupt-cache recovery, use `knowledge index --refresh --replace COMPLETE_APPROVED_LIST`. Remove deleted or retired paths through complete-list replacement. Search verifies matching content against live files, including untouched entries after a partial refresh. Keep secrets, personal data, generated output, links and hidden paths outside the corpus. See reviewed discovery and limits below. Keep `.delivery-kit/` private and out of source control.

## Reviewed discovery and limits

Run `python kit.py knowledge --root ./project discover docs` to list candidate paths and total size in a selected directory. Discovery examines at most 50,000 entries and skips links, temporary files, generated output, oversized files and reserved paths. It reads no document bodies and indexes nothing. Review paths and content before indexing. Narrow the directory if discovery exceeds the budget.

Context and literal indexing each default to 2,048 files, 1 MiB per file and 32 MiB total. Context counts governing documents too. After reviewing scope, set optional positive integer limits in private `.delivery-kit/index-limits.json`, for example `{"files":3000,"bytes":2097152,"total":67108864}`. Upper bounds are 8,192 files, 8 MiB per file and 128 MiB total. GraphRAG preparation retains its separate 128-file and 128 KiB per-file limits. Context sync checks file identity, size, modification time and metadata change time. It skips unchanged document bodies while rehashing rules, skills, the closure reference and required dependencies. Run `python kit.py context --root ./project sync --verify-all` after restoring timestamps, moving files between filesystems or whenever metadata may be unreliable. This rehashes every approved source. Both paths retain unchanged passages and reuse embeddings for matching content and model identities. The literal index skips replacement when all entries are unchanged.

## Carry over reviewed knowledge

Enable context and knowledge. Obtain permission to inspect the source. Prepare a sanitized, offline project-relative export of relevant decisions, domain descriptions or design documents. Keep the original system and backup intact. Exclude administrative history, personal data, secrets and executable configuration. Common credential patterns are rejected, but screening cannot establish that an export is safe. Review it privately before preview.

```sh
python kit.py migrate --root ./project preview exports/design.json
python kit.py migrate --root ./project apply exports/design.json --approve REVIEWED_APPROVAL_DIGEST
python kit.py context --root ./project search-knowledge --query "filtered orders"
```

Preview is read-only. Check the path, SHA-256, record count, size and destination. After explicit approval, substitute the returned approval digest for the placeholder. A changed snapshot or different project requires a new preview. Apply preserves prior reviewed context paths, writes a plain historical reference in `.delivery-kit/adopted/` with source and hash, and indexes it for context retrieval. Repeating the same apply reuses the snapshot. A conflict stops for reconciliation. Stop competing writers before adoption. If interrupted, compare the destination with the reviewed export before retrying. To retire a snapshot, supply a complete reviewed context list omitting its target. Keep private backups and the original export for recovery.

Supported inputs are UTF-8 `.txt`, `.md`, `.rst`, `.json` and closed SQLite exports (`.sqlite`, `.sqlite3`, `.db`) without journal or WAL sidecars. Use up to 32 MiB of input and 10,000 records within the configured output budget. JSON accepts a list of objects or arrays named like the supported SQLite tables `decisions`, `documents`, `records` and `text_units`. For example, `[{"id":7,"decision":"Keep active filters","rationale":"Match the visible orders"}]`. Include nonempty text in `text`, `content`, `body`, `decision`, `rationale` or `description`. IDs, titles, names, paths, hashes and replacement references can accompany that text. Other fields, views, SQL dumps, legacy embeddings and provider settings are excluded. Export incompatible formats to reviewed text first.

Imported material never defines active rules or grants authority. Verify historical decisions against current sources, especially replacements. Use the existing approved local model only if semantic retrieval is needed. Follow [local vector sync](VECTORS.md) to fill missing embeddings. Adoption itself never runs a model.

## Literal search

Search is case-insensitive and literal. Results include a relative source path, one-based line number, bounded excerpt, and Markdown heading when available. Stale or deleted files are omitted. Use status to identify entries to refresh. Impact accepts explicit changed paths, including deleted paths, and suggests where to look based on literal filename mentions in indexed sources. It can miss dependencies expressed through aliases, types, or runtime configuration. Confirm affected callers and tests in the project.

For an exact Python declaration, include the relevant `.py` files in the reviewed literal index and use `knowledge symbol`. For example:

```sh
python kit.py knowledge --root ./project symbol Exporter.export --limit 5
```

The lookup uses Python AST parsing without executing source. It identifies classes, functions and async functions, with dotted lexical qualification for methods and nested declarations. An unqualified identifier matches exact declaration names, including multiple scopes; a dotted identifier matches its exact lexical name. Results are case-sensitive and carry the project-relative path, declaration line range, bounded excerpt line range, kind, qualified name and source revision hash. It skips syntax-invalid and stale files, uses the same approved source scope and does not resolve imports, aliases, assignments or dynamic symbols. Read the cited source for the full implementation when needed.

With `mcp=on` and the MCP configuration loaded by your client, the bound project's read-only MCP server exposes both literal `search` and the operational context tools described in [operational context](CONTEXT.md). With `mcp=off`, use the CLI. Context updates, literal indexing and GraphRAG commands run from the CLI. Check retrieved claims and citations against the current source files.

## Maintenance and recovery

Maintain a private reviewed allowlist for each corpus. Compare changed and deleted project paths against it at scope changes and before depending on stale results. Recheck the contents of new or changed paths. Context synchronization reuses unchanged passage hashes, updates relationships, invalidates retrieval caches when sources change and removes stale documents. Use `context get-index-health` and `context sync` to maintain it. Follow [context recovery](CONTEXT.md) if the context database is incompatible or damaged, preserving delivery state and authorized source lists. Maintain the literal cache only when needed. Refresh named approved files with `--refresh`, or supply the complete approved list to replace the set and prune omitted paths.

```sh
python kit.py knowledge --root ./project diagnose README.md docs/export.md
python kit.py knowledge --root ./project index README.md docs/export.md
python kit.py knowledge --root ./project direct-search "Export filtered orders" README.md docs/export.md
```

The literal knowledge diagnostic inspects the named candidates, existing literal cache, and local graph receipt without contacting providers. Candidate numbers correspond to the input order. It omits paths, contents, configuration values and exception details, including for excluded candidates. Keep the input list private. For an authored document marked `reserved-path-component`, `hidden-path`, or `sensitive-name`, inspect it privately and determine whether the filter caught legitimate documentation. Move genuinely non-sensitive documentation to an appropriate reviewed source location if authorized, then update the allowlist and references. Preserve the exclusions for generated output and credentials. The context index additionally allows explicit Markdown within `.agents/skills/` subject to the remaining source filters. An eligible `outside-index` candidate indicates a possible coverage gap in the literal index.

Use the following distinctions when diagnosing retrieval:

| Observation | Action |
| --- | --- |
| Direct source is outdated | Correct the owning documentation through its owner, then refresh affected inputs. |
| Direct source is current but the local index is stale | Synchronize context, or reindex the literal reviewed list; use literal `--refresh` to reread changed paths when timestamp reuse is unreliable. |
| Local CLI retrieval succeeds and the approved connector fails | Check the saved MCP preference, client configuration, bound project root, runtime path, tool availability and sanitized startup errors. Retest the same known-answer query through the connector. |
| Local index is unreadable or incompatible | Stop index writers and follow the context recovery guide for SQLite, or preserve the private literal cache if useful and run `knowledge index --refresh --replace` with the complete reviewed list. Redirected or hardlinked cache paths must be corrected separately. |
| Graph configuration, source receipt or output is stale | Inspect the private settings and allowlist, model and embedding versions, dimensions, prompts, schema and provider compatibility. Confirm approved routes and costs before archiving/rebuilding. |
| Fresh indexed sources omit a known answer | Compare the direct source with the allowlist and query; investigate exclusion, missing documents, ranking or semantic retrieval coverage. |

An interrupted literal index replacement leaves the prior cache available until a complete replacement is written. After writers have stopped, rebuild from the reviewed allowlist; a corrupt literal cache can be explicitly replaced with `--refresh --replace` and the complete reviewed list. An interrupted graph index has no valid receipt. Archive its private workspace with the confirmed command below and prepare a replacement when inputs changed. If the reviewed inputs and settings remain current, explicitly index again using the approved provider. Graph receipts detect changes to copied inputs, settings and output artifacts (including stored embeddings) but cannot establish that a remote model, schema, provider or connector is still compatible. Check those separately through the approved operator or local service. Never enable an external service, disclose project data, or incur indexing costs without authorization.

After maintenance, use representative known-answer queries from current decisions, code and task references across the approved corpus. Include a cross-document question when testing graph retrieval and a known absent or excluded reference. Compare returned paths, line numbers, headings and excerpts against the live sources. Record the expected answer, observed answer, citation, route, corpus/configuration revision, and any unresolved gaps privately. A current receipt or successful indexing establishes integrity, while retrieval coverage and service availability require their own observed checks. If an integration is unavailable, use direct literal search over reviewed files and record the blocked route.

Microsoft GraphRAG defaults to `defer`. Skip graph work while deferred. Choose `local` or `existing` to start the corresponding guided procedure below. Verify access, data scope, model routes, and any costs separately before use.

## Guided local GraphRAG setup

Begin after choosing `graphrag=local` in the [installation guide](INSTALL.md#choose-project-knowledge-setup). Start with a few project-relative text files. Inspect their contents and have the project owner approve the exact paths before copying or indexing them. Exclude credentials, personal data, and any material outside the approved audience. The file list passed to `graph-prepare` is the allowlist for that workspace. The Coordinator leads that review.

For a stale workspace, stop active GraphRAG commands and run this archival step before preparing the replacement.

```sh
python kit.py knowledge --root ./project graph-archive --confirm
```

Prepare a separate workspace from the complete reviewed list. Preparation copies the selected text into `.delivery-kit/graph/input/`, creates `sources.json` with source paths and fingerprints, and refuses to overwrite an existing workspace. Archives retain copied inputs, configuration, any workspace credentials, and outputs. Keep them private.

```sh
python kit.py knowledge --root ./project graph-prepare docs/export.md
```

In a private directory, create and activate a virtual environment with a Python version supported by your chosen GraphRAG release. Run `python -m pip install graphrag` there and initialize the prepared workspace with `graphrag init --root ./project/.delivery-kit/graph`, using a path that resolves from your current directory. [GraphRAG setup](https://microsoft.github.io/graphrag/get_started/)

Edit the generated settings for that release. Set the provider, endpoint, and model ID for both the chat model and embedding model to the intended private local services. The chat model must handle the extraction prompts and structured responses. The embedding model must support the configured embedding endpoint. Verify both routes on synthetic text, including where the service sends requests and stores logs or caches. Check that provider defaults and fallback routes keep project text local. Use environment variables or the workspace's private `.env` for any credentials the provider requires. Keep credential values out of chat, committed settings, source files, and evidence. [GraphRAG configuration](https://microsoft.github.io/graphrag/config/yaml/)

Before indexing, compare `sources.json` and the files in `input/` against the approved allowlist. Review the settings, prompts, model routes, and storage paths. Keep text input at `input/` and artifacts under `output/` inside the workspace. Confirm the configuration and source scope with the owner before running the external executable.

```sh
python kit.py knowledge --root ./project graph-index --executable /absolute/path/to/graphrag --approve-provider
python kit.py knowledge --root ./project graph-query --executable /absolute/path/to/graphrag --approve-provider --method local "Which orders are in the CSV?"
```

On Windows, pass the absolute path to `graphrag.exe`. After indexing, inspect `indexed.json` and verify that its source entries match the reviewed manifest and that the expected artifacts exist under `output/`. The CLI checks the original and copied inputs, settings fingerprint, and output fingerprints against that receipt before querying. It supports the local and global query methods. Here, the local method asks about one feature in the prepared corpus. Compare the answer and its source references with the approved original. Record the reviewed scope, receipt location, test query, expected source, and observed result in the private setup note. A receipt verifies file integrity. Review changes to prompts, credentials, provider routes, and access separately. If the corpus changes, review the new allowlist and rebuild. [GraphRAG CLI](https://microsoft.github.io/graphrag/cli/)

## Connect an approved existing backend

Begin after choosing `graphrag=existing` in the [installation guide](INSTALL.md#choose-project-knowledge-setup). Use the operator's documented client. Confirm the approved project, corpus revision and source allowlist, retrieval permissions, and model and storage destinations before connecting. Check that the operator enforces the same access boundary for underlying documents and derived summaries. Validate one permitted, narrowly scoped query with a known source, and verify corpus isolation with authorized synthetic fixtures or operator-provided evidence. Record the approved scope, operator-provided index evidence, and query outcome privately. TeamStaq's `graph-query` expects a prepared local workspace and its own receipt. Keep literal search available if the connection or validation is pending.
