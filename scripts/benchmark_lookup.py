"""Compare knowledge lookup payloads using a fictional public trail-map project.

Run with tiktoken and an available o200k_base vocabulary. No network service,
model inference, project files, or pre-existing retrieval index is needed.
"""

import hashlib
import json
import sys
import tempfile
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from textwrap import dedent

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/software-delivery-kit/runtime"))


DOCS = {
    "docs/map-design.md": """
        # Open Trail Atlas design

        Open Trail Atlas is a fictional open-source map for local walking trails.
        Its primary audience is casual walkers and volunteer trail stewards. The
        application runs on modest phones and offers a printable map for visitors
        without reliable mobile coverage. The map is maintained by volunteers.

        ## Map markers

        Markers use a common visual vocabulary across print and mobile. Each
        interactive marker opens a card with the available public information.
        Marker geometry is simplified on the overview map to avoid clutter.

        | Feature | Symbol | Card detail |
        | --- | --- | --- |
        | Water fountain | Blue droplet | Seasonal operating hours |
        | Public toilet | Purple square | Accessibility and opening hours |
        | Trail closure | Amber triangle | Reason and expected reopening |
        | Information board | White circle | Board title and last survey date |
        | Emergency refuge | Red diamond | Shelter number and access route |
        | Bicycle rack | Green rectangle | Capacity and covered spaces |
        | Picnic area | Brown circle | Table count and shade |

        Closure notices remain visible at all zoom levels. The card may contain
        an estimated reopening date, although the estimate is never represented
        as a guarantee. Visitors can share a permalink to an individual card.

        ## Offline mode

        The offline map is downloaded explicitly from the region selection screen.
        Tiles remain available until the visitor removes the downloaded region.
        Offline navigation uses the last confirmed closure notices. A banner
        indicates when the notices were last synchronized. This is particularly
        important in valleys where the network may be unavailable for hours.
        Emergency refuge numbers are included in the offline map package.
        The offline package does not include live community comments.
        When connectivity returns, closure notices refresh before community comments.
        A visitor can continue using the map while the refresh takes place.
    """,
    "docs/accessibility.md": """
        # Accessibility design

        The web and mobile layouts must work with assistive technology and support
        ordinary system settings. Icon labels should be short and descriptive.
        Headings in the trail card follow the same sequence on each screen.
        We review usability with screen magnification and keyboard navigation.

        ## Trail cards

        The card title is announced before the trail difficulty rating.
        Keyboard focus returns to the selected marker when a trail card closes.
        All rating badges include a visible text label alongside the color.
        A trail can have separate ratings for distance, grade and surface.
        The walking route preview uses the same labels as the printable map.

        ## Printable maps

        The legend is repeated on every printed map page.
        Print maps should remain legible when reproduced in grayscale. The
        publication script uses a separate style configuration for vector paths.
        Public toilet and emergency refuge symbols must retain distinct shapes.

        The print layout uses a quiet margin where a steward can add a date stamp.
        A plain text alternate route description is available from the same screen.
    """,
    "docs/field-survey.md": """
        # Field survey checklist

        Volunteers use a common checklist when surveying a trail. Complete the
        items that apply to the route and submit the form after reaching safety.
        When survey coverage is incomplete, record the reason and mark the route
        section as unverified. Reviewers can arrange a follow-up survey.

        ## Survey observations

        - Record the start and end points of the surveyed route.
        - Confirm the trail name against the sign at the main entrance.
        - Note the surface material and any abrupt changes along the route.
        - Record the steepest sustained grade as a percentage.
        - Measure the narrowest gate clearance in centimeters.
        - Report paving breaks, unstable boards and loose surface material.
        - Record standing water without assigning an estimated depth.
        - Count wayfinding posts near each junction.
        - Check the direction arrows on the public information boards.
        - Verify the water fountain operating hours against its posted sign.
        - Confirm whether the public toilet has step-free access.
        - Note bicycle rack capacity and any covered spaces.
        - Count the number of picnic tables at signed picnic areas.
        - Verify the shelter number of each emergency refuge.
        - Check each footbridge for a posted weight restriction.
        - Record dates displayed on temporary trail closure notices.
        - Attach one overview photograph of each obstructed path segment.
        - Exclude recognizable visitors and vehicle registration plates from photographs.
        - Confirm the date, start time and end time of the survey.
        - Submit the survey to the regional reviewer for publication review.

        Each route is reviewed before inclusion in the public atlas. A reviewer
        can request photographs of the signs when the submitted details conflict
        with the existing map or when a steward reports a recent change.
    """,
    "docs/publication.md": """
        # Publication procedure

        The atlas has a staging site for reviewing changes. Staging may contain
        incomplete descriptions, draft sketches and upcoming map layer work.
        It is useful for reviewing layout and confirming the publication pipeline.
        Staging pages are explicitly marked with a banner and are not indexed.

        ## Ordinary publication

        Survey changes must be reviewed by a regional reviewer before publication.
        The publisher creates the release bundle and compares its generated
        region index against the approved survey. A preview is checked for broken
        links, incorrect coordinate bounds and missing images. Publication creates
        an immutable snapshot that is retained for possible rollback.
        Publication batches normally run on Tuesday and Thursday mornings.
        Draft survey photographs are removed from the public release bundle.

        ## Emergency exception

        An urgent trail closure can be published before regional review when a
        municipal incident bulletin confirms the closure. Archive the bulletin
        with the publication record and notify the regional reviewer afterward.
        This exception applies only to a confirmed urgent trail closure. It does
        not authorize changing trail routes or removing accessibility ratings.
        Publish a correction as soon as the municipal bulletin is superseded.

        ## Release recovery

        If a published route has incorrect coordinates, restore the previous
        immutable snapshot and record which regions were affected. Confirm that
        the restored tiles and map index have the same publication identifier.
        Report a repair in the public release notes after verification.
    """,
    "docs/service-operations.md": """
        # Service operations

        The service publishes region packages to a read-only download endpoint.
        Worker health is checked independently of the download endpoint. The
        service can continue serving the previous published map during maintenance.
        A volunteer can inspect the public status page from a browser. Maintenance
        is responsible for the service and the publication team owns map content.

        ## Cache policy

        | Resource | Freshness interval | Invalidation |
        | --- | --- | --- |
        | Public map tiles | 24 hours | New map publication identifier |
        | Trail closure notices | 5 minutes | Municipal bulletin update |
        | Community comments | 15 minutes | Comment moderation decision |
        | Region package manifest | 1 hour | Completed region package |
        | Printed map PDF | 6 hours | New printable revision |

        When an origin endpoint is down, cached content may be returned until the
        service recovers. The public status page records the last successful sync.
        Never serve expired trail closure notices with a current freshness stamp.

        ## Download recovery

        Interrupted region downloads resume from the last verified block.
        If the manifest revision changed during an interruption, the client starts
        a new download and discards the incomplete package. When the package is
        complete, the client validates its manifest before replacing the current
        offline map. The previous map remains usable while this happens.

        ## Data retention

        Request logs are retained for fourteen days. These logs contain request
        timestamps, response status and region identifiers. The aggregate download
        count is published monthly. Individual request logs are not published.
        Moderation records follow the separate community handbook.
    """,
    "docs/community.md": """
        # Community handbook

        Visitors can submit reports of changed trail conditions from a trail card.
        Community reports supplement volunteer surveys and can point reviewers to
        routes that need fresh observations. Reports should state the date and
        location of the observation and avoid including personal details.

        ## Report moderation

        Comment moderators remove personal contact information from public reports.
        Reports containing threats or personal information are held for review.
        A moderator can request clarification using the user's contact preference.
        Moderators may hide a duplicate report but must retain its survey link.
        Community reports do not directly change a published trail closure notice.
        Route edits are forwarded to the regional survey reviewer.

        ## Retention

        Moderation decisions are retained for six months after a report is closed.
        A public summary records counts of reports and accepted corrections. We
        merge duplicate observations before calculating the monthly summary.
    """,
}
DOCS = {path: dedent(text).lstrip("\n") for path, text in DOCS.items()}


@dataclass(frozen=True)
class Fact:
    path: str
    quote: str


@dataclass(frozen=True)
class Case:
    name: str
    group: str
    query: str
    facts: tuple[Fact, ...]
    followup: str = ""


# Gold facts are authored with the corpus, independently of the search output.
# Quotes specify verifiable evidence rather than a model-generated answer.
CASES = (
    Case("marker", "targeted", "Emergency refuge marker symbol", (
        Fact("docs/map-design.md", "| Emergency refuge | Red diamond | Shelter number and access route |"),
    )),
    Case("cache-row", "targeted", "Printed map PDF cache freshness interval", (
        Fact("docs/service-operations.md", "| Printed map PDF | 6 hours | New printable revision |"),
    )),
    Case("keyboard-focus", "targeted", "Keyboard focus when a trail card closes", (
        Fact("docs/accessibility.md", "Keyboard focus returns to the selected marker when a trail card closes."),
    )),
    Case("survey-measurement", "targeted", "Survey narrowest gate clearance measurement", (
        Fact("docs/field-survey.md", "- Measure the narrowest gate clearance in centimeters."),
    )),
    Case("survey-photo", "targeted", "Survey photograph privacy", (
        Fact("docs/field-survey.md", "- Exclude recognizable visitors and vehicle registration plates from photographs."),
    )),
    Case("offline", "broad", "Offline map mode and refresh", (
        Fact("docs/map-design.md", "Offline navigation uses the last confirmed closure notices."),
        Fact("docs/map-design.md", "Emergency refuge numbers are included in the offline map package."),
        Fact("docs/map-design.md", "When connectivity returns, closure notices refresh before community comments."),
    )),
    Case("design-overview", "broad", "Trail map accessibility and printable maps", (
        Fact("docs/accessibility.md", "All rating badges include a visible text label alongside the color."),
        Fact("docs/accessibility.md", "The legend is repeated on every printed map page."),
        Fact("docs/accessibility.md", "Public toilet and emergency refuge symbols must retain distinct shapes."),
    )),
    Case("retention", "ambiguous", "What is the retention period?", (
        Fact("docs/service-operations.md", "Request logs are retained for fourteen days."),
        Fact("docs/community.md", "Moderation decisions are retained for six months after a report is closed."),
    )),
    Case("interruption", "ambiguous", "Recover from an interrupted download or publication", (
        Fact("docs/service-operations.md", "Interrupted region downloads resume from the last verified block."),
        Fact("docs/publication.md", "If a published route has incorrect coordinates, restore the previous"),
    ), "publication recovery"),
    Case("urgent-closure", "exception", "Can an urgent trail closure be published before regional review?", (
        Fact("docs/publication.md", "An urgent trail closure can be published before regional review when a\nmunicipal incident bulletin confirms the closure."),
        Fact("docs/publication.md", "This exception applies only to a confirmed urgent trail closure. It does\nnot authorize changing trail routes or removing accessibility ratings."),
    )),
    Case("offline-exclusion", "exception", "Does the offline map package include live community comments?", (
        Fact("docs/map-design.md", "The offline package does not include live community comments."),
    )),
    Case("cache-negation", "exception", "Can expired trail closure notices be served with a current freshness stamp?", (
        Fact("docs/service-operations.md", "Never serve expired trail closure notices with a current freshness stamp."),
    )),
    Case("duplicate-report", "exception", "Can moderators hide duplicate reports and remove survey links?", (
        Fact("docs/community.md", "Moderators may hide a duplicate report but must retain its survey link."),
    )),
    Case("missing", "miss", "Quantum cryptography key rotation", ()),
)


def prepare_corpus(root):
    import context
    import context_store

    for path, source in DOCS.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source, encoding="utf-8", newline="\n")
    with closing(context_store.connect(root)) as db:
        context.refresh(db, root, list(DOCS))


def gold_range(fact):
    source = DOCS[fact.path]
    assert source.count(fact.quote) == 1, fact
    start = source[:source.index(fact.quote)].count("\n") + 1
    return start, start + fact.quote.count("\n")


def valid_citation(passage):
    path = passage["path"]
    source = DOCS.get(path)
    if source is None:
        return False
    start, end = passage["start_line"], passage["end_line"]
    lines = source.splitlines()
    return (1 <= start <= end <= len(lines)
            and passage["text"] == "\n".join(lines[start - 1:end])
            and passage["revision"] == hashlib.sha256(source.encode("utf-8")).hexdigest())


def missing_facts(case, passages):
    missing = []
    for fact in case.facts:
        first, last = gold_range(fact)
        if not any(p["path"] == fact.path and valid_citation(p)
                   and p["start_line"] <= first <= last <= p["end_line"]
                   and fact.quote in p["text"] for p in passages):
            missing.append({"path": fact.path, "start_line": first, "end_line": last, "quote": fact.quote})
    return missing


def measure(root, case, adaptive, encode):
    import context

    calls, passages = [], []

    def lookup(args):
        start = time.perf_counter()
        result = context.query(root, "search_knowledge", args)
        elapsed = time.perf_counter() - start
        request = {"name": "search_knowledge", "arguments": args}
        request_tokens = len(encode(json.dumps(request, ensure_ascii=True, separators=(",", ":"))))
        response_tokens = len(encode(json.dumps(result, ensure_ascii=True, separators=(",", ":"))))
        calls.append({"args": args, "requestTokens": request_tokens, "responseTokens": response_tokens,
                      "latencyMs": round(elapsed * 1000, 3),
                      "citations": [{k: p[k] for k in ("path", "start_line", "end_line", "revision")}
                                    for p in result],
                      "invalidCitations": sum(not valid_citation(p) for p in result)})
        passages.extend(result)

    args = {"query": case.query}
    lookup(dict(args, detail="adaptive") if adaptive else args)
    initial_missing = missing_facts(case, passages)
    # A full replay cannot recover a source missing from the ranked candidate
    # set. Charge both arms for the same narrower follow-up when needed.
    if initial_missing:
        lookup({"query": case.followup or case.query})
    return {"case": case.name, "group": case.group, "expectedFacts": len(case.facts),
            "initialMissing": initial_missing, "finalMissing": missing_facts(case, passages),
            "missReturnedPassages": len(passages) if not case.facts else 0,
            "tokens": sum(c["requestTokens"] + c["responseTokens"] for c in calls),
            "calls": calls}


def summarize(rows):
    return {"cases": len(rows), "factsExpected": sum(row["expectedFacts"] for row in rows),
            "initialFactsMissing": sum(len(row["initialMissing"]) for row in rows),
            "finalFactsMissing": sum(len(row["finalMissing"]) for row in rows),
            "tokens": sum(row["tokens"] for row in rows),
            "retries": sum(len(row["calls"]) - 1 for row in rows),
            "invalidCitations": sum(c["invalidCitations"] for row in rows for c in row["calls"]),
            "missReturnedPassages": sum(row["missReturnedPassages"] for row in rows)}


def benchmark(encode):
    with tempfile.TemporaryDirectory(prefix="lookup-benchmark-") as directory:
        root = Path(directory).resolve()
        prepare_corpus(root)
        baseline = [measure(root, case, False, encode) for case in CASES]
        adaptive = [measure(root, case, True, encode) for case in CASES]
    groups = sorted({case.group for case in CASES})
    comparison = {}
    for group in ["all", *groups]:
        base = summarize([row for row in baseline if group == "all" or row["group"] == group])
        optimized = summarize([row for row in adaptive if group == "all" or row["group"] == group])
        comparison[group] = {"baseline": base, "adaptive": optimized,
                             "tokenSavingsPercent": round(100 * (base["tokens"] - optimized["tokens"])
                                                          / base["tokens"], 2)}
    # Route by the declared question type, never by which reply was cheaper.
    routed = summarize([short if base["group"] == "targeted" else base
                        for base, short in zip(baseline, adaptive, strict=True)])
    passed = (routed["tokens"] < comparison["all"]["baseline"]["tokens"]
              and comparison["all"]["tokenSavingsPercent"] > 0
              and all(not row["finalMissing"] and not row["missReturnedPassages"]
                      and not any(c["invalidCitations"] for c in row["calls"])
                      for row in baseline + adaptive)
              and all(left["initialMissing"] == right["initialMissing"]
                      for left, right in zip(baseline, adaptive, strict=True)))
    return {"passed": passed, "targetedOnly": routed,
            "tokenScope": "compact JSON request and response, including retries",
            "retryPolicy": "Both arms retry missing cited facts once with full passages. "
                           "Use publication recovery for the multi-topic interruption question.",
            "comparison": comparison, "baseline": baseline, "adaptive": adaptive}


if __name__ == "__main__":
    import tiktoken

    encoding = tiktoken.get_encoding("o200k_base")
    result = benchmark(encoding.encode_ordinary)
    print(json.dumps({"tokenizer": "o200k_base", **result}, indent=2))
    sys.exit(0 if result["passed"] else 1)
