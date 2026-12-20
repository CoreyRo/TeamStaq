"""Literal knowledge excerpts must preserve the baseline facts and access boundaries."""
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from scripts import benchmark_lookup as fixture

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/software-delivery-kit/runtime"))
import context
import context_store


class LookupTests(unittest.TestCase):
    def test_fixed_questions_have_no_new_misses(self):
        # CI uses bytes for structural checks. Published counts require o200k_base.
        result = fixture.benchmark(str.encode)
        self.assertTrue(result["passed"])
        for base, candidate in zip(result["baseline"], result["adaptive"], strict=True):
            self.assertEqual(base["initialMissing"], candidate["initialMissing"])
            self.assertFalse(candidate["finalMissing"])
            self.assertEqual(len(base["calls"]), len(candidate["calls"]))
            for left, right in zip(base["calls"], candidate["calls"], strict=True):
                self.assertFalse(right["invalidCitations"])
                def sources(call):
                    return [(c["path"], c["revision"]) for c in call["citations"]]
                self.assertEqual(sources(left), sources(right))
        totals = result["comparison"]["all"]
        self.assertLess(totals["adaptive"]["tokens"], totals["baseline"]["tokens"])
        self.assertEqual(totals["adaptive"]["missReturnedPassages"], 0)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def lookup(self, query, **options):
        return context.query(self.root, "search_knowledge", {"query": query, **options})

    def index(self, docs):
        for path, text in docs.items():
            (self.root / path).write_text(text, encoding="utf8")
        with closing(context_store.connect(self.root)) as db:
            context.refresh(db, self.root, docs)

    def test_preserves_rules_skills_decisions_dependencies_and_conditions(self):
        body = "# Timing\n\n" + "Earlier examples. " * 30 + "\n\nDelay is 25 seconds."
        self.index({"AGENTS.md": body, "guide.md": "---\ntype: skill\n---\n" + body,
                    "decision.md": "---\ntype: decision\n---\n" + body,
                    "rule.md": "---\ntype: rule\nrequires: [dep]\n---\n" + body,
                    "dependency.md": "---\nid: dep\n---\n" + body,
                    "exception.md": body + "\n\nUnless offline, then wait.",
                    "sample.md": body + "\n\n```\ncode\n```"})
        baseline = self.lookup("Delay")
        self.assertEqual(len(baseline), 7)
        self.assertEqual(baseline, self.lookup("Delay", detail="adaptive"))

    def test_unicode_multiline_citations_and_stale_sources(self):
        text = "# Equipment\n\n" + "Old measurements. " * 25 + "\n\nCafé range\ncontinues here.\n\n- Brass\n- Copper"
        self.index({"notes.md": text})
        self.assertEqual(self.lookup("cafe"), self.lookup("cafe", detail="full"))
        hit, = self.lookup("cafe", detail="adaptive")
        self.assertTrue(hit["excerpt"])
        self.assertEqual((hit["start_line"], hit["end_line"]), (5, 6))
        self.assertEqual(hit["text"], "Café range\ncontinues here.")
        self.assertEqual(hit["heading"], "# Equipment")
        self.assertIn("Copper", self.lookup("cafe Copper", detail="adaptive")[0]["text"])
        with self.assertRaises(ValueError):
            self.lookup("cafe", detail="invalid")
        (self.root / "notes.md").write_text("# Changed")
        with self.assertRaisesRegex(ValueError, "sync"):
            self.lookup("cafe", detail="adaptive")
