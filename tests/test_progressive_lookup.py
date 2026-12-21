"""Progressive knowledge lookup preserves literal passages and source citations."""
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/software-delivery-kit/runtime"))
import context
import context_store


class ProgressiveLookupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.docs = {
            f"equipment-{number}.md": (
                f"# Equipment {number}\n\n" + "Earlier measurements. " * 25
                + f"\n\nCafé range is {number} meters."
            )
            for number in range(10)
        }
        self.index()

    def index(self):
        for path, body in self.docs.items():
            (self.root / path).write_text(body, encoding="utf8")
        with closing(context_store.connect(self.root)) as db:
            context.refresh(db, self.root, self.docs)

    def lookup(self, query="cafe", **options):
        return context.query(self.root, "search_knowledge", {"query": query, **options}, readonly=True)

    def unpack(self, page):
        sources = page["sources"]
        for source in sources:
            self.assertEqual(set(source), {"path", "revision"})
        self.assertEqual(len(sources), len({(s["path"], s["revision"]) for s in sources}))
        result = []
        for hit in page["hits"]:
            self.assertNotIn("path", hit)
            self.assertNotIn("revision", hit)
            key = hit["source"]
            self.assertIs(type(key), int)
            self.assertIn(key, range(len(sources)))
            result.append({**sources[key], **{k: v for k, v in hit.items() if k != "source"}})
        self.assertEqual({hit["source"] for hit in page["hits"]}, set(range(len(sources))))
        return result

    def test_pages_reassemble_legacy_results_in_both_detail_modes(self):
        for detail in ("full", "adaptive"):
            with self.subTest(detail=detail):
                legacy = self.lookup(detail=detail)
                self.assertEqual(len(legacy), 8)
                if detail == "adaptive":
                    self.assertTrue(all(hit.get("excerpt") for hit in legacy))
                window = "2"
                seen = set()
                combined = []
                for _ in range(4):
                    page = self.lookup(detail=detail, window=window)
                    unpacked = self.unpack(page)
                    self.assertEqual(len(unpacked), 2)
                    combined.extend(unpacked)
                    window = page.get("next")
                    if not window:
                        break
                    self.assertIsInstance(window, str)
                    self.assertNotIn(window, seen)
                    seen.add(window)
                self.assertFalse(window)
                self.assertEqual(combined, legacy)
                whole_page = self.lookup(detail=detail, window="8")
                self.assertEqual(self.unpack(whole_page), legacy)
                self.assertFalse(whole_page.get("next"))

    def test_cursor_rejects_changed_query_and_detail(self):
        cursor = self.lookup(detail="full", window="2")["next"]
        with self.assertRaises(ValueError):
            self.lookup("measurements", detail="full", window=cursor)
        with self.assertRaises(ValueError):
            self.lookup(detail="adaptive", window=cursor)

    def test_cursor_rejects_changed_ranked_results_after_sync(self):
        before = self.lookup()
        cursor = self.lookup(window="2")["next"]
        self.docs[before[-1]["path"]] = "# Replacement\n\nNo matching terms."
        self.index()
        self.assertNotEqual(self.lookup(), before)
        with self.assertRaises(ValueError):
            self.lookup(window=cursor)

    def test_invalid_window_rejected(self):
        for window in ("0", "03", "9", "invalid-cursor"):
            with self.subTest(window=window), self.assertRaises(ValueError):
                self.lookup(window=window)

    def test_readonly_lookup_does_not_write_to_database(self):
        database = context_store.state_directory(self.root) / "context.db"
        before = database.read_bytes()
        first = self.lookup(detail="adaptive", window="2")
        self.lookup(detail="adaptive", window=first["next"])
        self.assertEqual(database.read_bytes(), before)

    def test_miss_has_no_sources_or_hits(self):
        for window in ("2", "8"):
            with self.subTest(window=window):
                page = self.lookup("nonexistent", window=window)
                self.assertEqual(page["sources"], [])
                self.assertEqual(page["hits"], [])
                self.assertFalse(page.get("next"))
