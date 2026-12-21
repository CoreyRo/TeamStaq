"""Compare legacy and paged lookup on the public benchmark_lookup fixture.

Run: python -B scripts/benchmark_progressive.py
Requires tiktoken and a locally available o200k_base vocabulary.
"""

import json
import sys
import tempfile
from pathlib import Path

from benchmark_lookup import CASES, missing_facts, prepare_corpus, valid_citation


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def unpack(page):
    return [dict({k: v for k, v in hit.items() if k != "source"},
                 **page["sources"][hit["source"]]) for hit in page["hits"]]


def measure(root, case, detail, window, encode):
    import context

    calls, passages = [], []

    def lookup(query, cursor=None):
        args = {"query": query, "detail": detail}
        if cursor is not None:
            args["window"] = cursor
        result = context.query(root, "search_knowledge", args)
        request = {"name": "search_knowledge", "arguments": args}
        hits = unpack(result) if cursor is not None else result
        request_json, response_json = compact(request), compact(result)
        call_id = len(calls) + 1
        wire_request = {"jsonrpc": "2.0", "id": call_id,
                        "method": "tools/call", "params": request}
        wire_response = {"jsonrpc": "2.0", "id": call_id,
                         "result": {"content": [{"type": "text", "text": response_json}],
                                    "isError": False}}
        calls.append({"args": args, "requestTokens": len(encode(request_json)),
                      "responseTokens": len(encode(response_json)),
                      "wireTokens": len(encode(compact(wire_request))) + len(encode(compact(wire_response))),
                      "citations": [{k: p[k] for k in ("path", "start_line", "end_line", "revision")}
                                    for p in hits],
                      "invalidCitations": sum(not valid_citation(p) for p in hits)})
        passages.extend(hits)
        return result.get("next") if cursor is not None else None

    def continue_lookup(query, cursor):
        seen = set()
        while cursor and (not case.facts or missing_facts(case, passages)):
            if cursor in seen:
                raise ValueError("Repeated continuation cursor")
            seen.add(cursor)
            cursor = lookup(query, cursor)

    cursor = lookup(case.query, window)
    initial_missing = missing_facts(case, passages)
    continue_lookup(case.query, cursor)
    # Keep the same detail and paging policy on the original benchmark's retry.
    # A new query (or repeat if no narrower follow-up is provided) gets a fresh window.
    if missing_facts(case, passages):
        cursor = lookup(case.followup or case.query, window)
        continue_lookup(case.followup or case.query, cursor)
    return {"case": case.name, "group": case.group, "expectedFacts": len(case.facts),
            "initialMissing": initial_missing, "finalMissing": missing_facts(case, passages),
            "missReturnedPassages": len(passages) if not case.facts else 0,
            "tokens": sum(c["requestTokens"] + c["responseTokens"] for c in calls),
            "wireTokens": sum(c["wireTokens"] for c in calls), "calls": calls}


def summarize(rows):
    expected = sum(row["expectedFacts"] for row in rows)
    first_missing = sum(len(row["initialMissing"]) for row in rows)
    final_missing = sum(len(row["finalMissing"]) for row in rows)
    return {"cases": len(rows), "factsExpected": expected,
            "firstFactsCovered": expected - first_missing, "finalFactsCovered": expected - final_missing,
            "initialFactsMissing": first_missing, "finalFactsMissing": final_missing,
            "tokens": sum(row["tokens"] for row in rows),
            "wireTokens": sum(row["wireTokens"] for row in rows),
            "retries": sum(len(row["calls"]) - 1 for row in rows),
            "invalidCitations": sum(c["invalidCitations"] for row in rows for c in row["calls"]),
            "missReturnedPassages": sum(row["missReturnedPassages"] for row in rows)}


def benchmark(encode):
    with tempfile.TemporaryDirectory(prefix="progressive-benchmark-") as directory:
        root = Path(directory).resolve()
        prepare_corpus(root)
        full = [measure(root, case, "full", None, encode) for case in CASES]
        adaptive = [measure(root, case, "adaptive", None, encode) for case in CASES]
        routed = [short if case.group == "targeted" else base
                  for case, base, short in zip(CASES, full, adaptive, strict=True)]
        progressive = [measure(root, case, "adaptive" if case.group == "targeted" else "full",
                               "2" if case.group == "targeted" else "8", encode) for case in CASES]
    arms = {"full": full, "adaptive": adaptive, "routed": routed, "progressive": progressive}
    comparisons = {}
    for group in ["all", *sorted({case.group for case in CASES})]:
        summaries = {name: summarize([row for row in rows if group == "all" or row["group"] == group])
                     for name, rows in arms.items()}
        summaries["progressiveSavingsPercent"] = round(
            100 * (1 - summaries["progressive"]["tokens"] / summaries["routed"]["tokens"]), 2)
        comparisons[group] = summaries
    return {"comparison": comparisons, "cases": arms,
            "tokenScope": "Compact MCP request parameters and decoded response JSON, including every call. "
                          "Wire token counts additionally include JSON-RPC envelopes and escaped MCP text content.",
            "retryPolicy": "Use adaptive detail for targeted routed/progressive cases, full elsewhere. "
                           "Continue the same query/detail with the opaque window cursor until sufficient "
                           "cited evidence is present or pages are exhausted. Missing facts after exhaustion "
                           "trigger one fresh follow-up (same query if no narrower follow-up was authored). "
                           "The no-fact fixture always exhausts pages to check that no hits are returned.",
            "oracleLimits": "Offline authored gold facts and citation validation control the stopping rule. "
                            "An actual client does not know the complete gold facts. Coverage is exact text "
                            "and citation coverage, not answer correctness or production recall. No inference, "
                            "network latency, model-specific tool wrapper, or answer tokens are measured."}


if __name__ == "__main__":
    import tiktoken

    encoding = tiktoken.get_encoding("o200k_base")
    print(json.dumps({"tokenizer": "o200k_base", **benchmark(encoding.encode_ordinary)}, indent=2))
