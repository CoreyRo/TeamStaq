# GraphRAG and MCP for project knowledge

During TeamStaq setup, the Coordinator offers three choices for Microsoft GraphRAG. Set up locally now, connect an approved existing backend, or defer. Wait for a choice before configuring or connecting the graph workflow. Follow the project allowlist review, private model configuration, receipt validation, and scoped test query in the [project knowledge guide](KNOWLEDGE.md#guided-local-graphrag-setup). For the full setup choices, see the [installation guide](INSTALL.md#choose-project-knowledge-setup).

The [operational context compiler](CONTEXT.md) is the standard project retrieval route. It uses local SQLite FTS5, explicit dependency relationships and optional [local embeddings](VECTORS.md), independently of the GraphRAG choice. Microsoft GraphRAG remains an optional advanced route for synthesis across large or complex corpora. Plain search finds an exact key, phrase, or ruling. The kit exposes its local context and literal index through a read-only MCP server. Its graph workflow calls a separately configured executable with reviewed project files. The synthetic exercise below uses GraphRAG directly. Use the project knowledge guide for the TeamStaq wrapper and its index receipt.

## Try GraphRAG on three synthetic notes

In a scratch directory, create an isolated environment with `python -m venv .venv` using a supported Python version. Activate it with `source .venv/bin/activate` on macOS or Linux, or `.venv\Scripts\Activate.ps1` in PowerShell. Install and initialize GraphRAG within that environment. [GraphRAG quickstart](https://microsoft.github.io/graphrag/get_started/) · [Initialization options](https://microsoft.github.io/graphrag/config/init/)

```sh
python -m pip install graphrag
graphrag init --root ./graphrag-demo
```

Save the following rows as `graphrag-demo/input/feature-notes.csv`. Configure the generated settings to read CSV files from that input directory, with `text` as the text column and `title` as the title column. GraphRAG treats each CSV row as a document and can use the supplied `id`. The `feature` and `status` columns are metadata for this example. [GraphRAG input formats and metadata](https://microsoft.github.io/graphrag/index/inputs/)

```yaml
input:
  type: csv
  text_column: text
  title_column: title
```

```csv
id,title,text,feature,status
demo-01,CSV filter scope,The downloaded order rows follow the active status filter.,orders-csv,accepted
demo-02,CSV empty results,An empty result produces a header row and no data rows.,orders-csv,proposed
demo-03,Stock report layout,The stock report groups items by storage location.,stock-report,accepted
```

Use a dry run to inspect configuration without executing pipeline steps. If the command reports a provider configuration error, stop there. Finish setup only if you choose to configure a provider and accept the potential cost of indexing and querying. Review your installed version's options before continuing. [GraphRAG CLI](https://microsoft.github.io/graphrag/cli/)

```sh
graphrag index --root ./graphrag-demo --dry-run
```

Before approving a provider, confirm what text will leave your machine and set a provider-side spending limit or quota where supported. Start with one index of the three synthetic rows. Check usage before rerunning the index or pointing it at a larger corpus. Once you approve the provider and cost, build the index and try these queries. [GraphRAG CLI](https://microsoft.github.io/graphrag/cli/)

```sh
graphrag index --root ./graphrag-demo
graphrag query --root ./graphrag-demo --method basic 'Which filter controls the rows in the CSV download?'
graphrag query --root ./graphrag-demo --method local 'How do the notes connect the orders CSV to its filter and empty results behavior?'
graphrag query --root ./graphrag-demo --method global 'What common reporting concerns appear across these feature notes?'
```

- **Plain search** finds exact terms or IDs in the authorized originals. Use it to check the current wording and decision status.
- **Basic** is GraphRAG's vector retrieval baseline. It looks up the top matching text chunks by semantic similarity. Use it when people describe the same requirement in different words. [GraphRAG query overview](https://microsoft.github.io/graphrag/query/overview/)
- **Local** combines related graph entities with supporting source chunks. Try it when a question about one feature crosses several notes. [GraphRAG local search](https://microsoft.github.io/graphrag/query/local_search/)
- **Global** combines responses from community summaries in a map-reduce process. Try it for themes across the corpus when the added latency and resource cost are warranted. The tiny fixture illustrates the question shape. Evaluate quality and cost with an authorized representative corpus before adopting it. [GraphRAG global search](https://microsoft.github.io/graphrag/query/global_search/)

## Connect the kit's MCP server

With `mcp=on`, configure a local stdio server in your MCP host. Set the command to `python` and the arguments to `-B`, the absolute path to the kit's `runtime/kit.py`, `mcp`, `--root`, and the absolute path to your approved, initialized project. Reopen the host session if it only loads configuration at startup. Verify that it lists these eleven read-only tools:

- `get_context`, `get_rules`, `get_skill`, `search_knowledge`, `get_dependencies`, `get_changes_since`, `get_evidence` and `get_index_health` for operational context. For scoped factual lookups see [progressive knowledge search](KNOWLEDGE.md).
- `status` and `packet` for delivery status and slice records, and `search` for the literal knowledge index.

Use CLI `context sync` to refresh governing Markdown and the additional reviewed context corpus. Build the separate literal index from reviewed files with the CLI before trying `search`. Test the same known-answer context and literal queries through the client and CLI, then check their citations. A stale context index must be synchronized through the CLI or bypassed using the governing Markdown directly. For optional semantic retrieval, set the approved `TEAMSTAQ_MODEL_DIR` environment variable in the MCP server host configuration after populating vectors through the CLI. Use the separate CLI workflow for GraphRAG queries. With `mcp=off`, use direct CLI operations. [Operational context](CONTEXT.md) · [Runtime MCP](RUNTIME.md) · [Project knowledge](KNOWLEDGE.md)

## Example custom read-only MCP tool

This is an illustrative contract and host/client wiring. An implementation would need an MCP server, a search backend, and host configuration. A host's MCP client connects to the approved server using a supported transport. It discovers the tool with `tools/list`, then invokes it with `tools/call`, passing the name and arguments. The server validates arguments and enforces access before searching. It returns matching excerpts and provenance for the host to display. [MCP architecture and tool exchange](https://modelcontextprotocol.io/docs/learn/architecture)

The discovery result can include this illustrative tool definition.

```json
{
  "name": "query_feature_notes",
  "description": "Search authorized feature notes and return source excerpts.",
  "annotations": { "readOnlyHint": true },
  "inputSchema": {
    "type": "object",
    "properties": {
      "query": { "type": "string", "minLength": 1, "maxLength": 500 },
      "feature": { "type": "string", "minLength": 1 },
      "status": { "type": "string", "enum": ["accepted", "proposed"] }
    },
    "required": ["query", "feature"],
    "additionalProperties": false
  }
}
```

The first example shows `tools/call` parameters. The second shows illustrative output data.

```json
{
  "name": "query_feature_notes",
  "arguments": {
    "query": "What determines which orders appear in the download?",
    "feature": "orders-csv",
    "status": "accepted"
  }
}
```

```json
{
  "matches": [
    {
      "note_id": "demo-01",
      "source": "feature-notes.csv",
      "source_revision": "synthetic-v1",
      "status": "accepted",
      "excerpt": "The downloaded order rows follow the active status filter."
    }
  ],
  "index_revision": "synthetic-index-v1"
}
```

The illustrative server or its search backend applies the feature and status filters within the caller's authorized scope. These are MCP tool arguments. The GraphRAG CLI commands above search the configured index. Resolve that scope from trusted identity and project policy, independently of tool arguments. Before indexing, filter the corpus to approved sources or partition it by authorization boundary. At retrieval, enforce permissions again before sources or derived data enter the model context or response. Apply the same checks to chunks, graph relationships, summaries, caches, and citations. A model prompt and the read-only annotation provide no enforcement. A shared index with mixed permissions requires verified isolation of source records and derived artifacts before use. An output-only filter cannot isolate a summary derived from restricted content.

## Keep results traceable

Fingerprint the authorized source list and contents, metadata, permissions, and indexing settings. When any input changes, rebuild the affected partition from a complete authorized snapshot. Promote the new index after validation and identify its source revision in results. If permission changes or deletions make an older partition unsafe, disable access to it until the replacement is ready. For other stale snapshots, flag the age and fall back to current authorized sources when a decision depends on freshness.

Include a stable note ID, source location, and source revision for each result. Check the original and its decision status before citing a requirement. If a result lacks evidence, conflicts with another source, or yields no authorized matches, use plain search in current authorized originals and ask the accountable owner to resolve any remaining decision. [Project indexing and evidence recipes](03-Automation.md)
