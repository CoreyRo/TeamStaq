import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                      / "plugins" / "software-delivery-kit" / "runtime"))
import knowledge


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.write("orders.md", "# Orders\nExport filtered orders as CSV.\n")
        self.write("notes.md", "See orders.md for [CSV].")

    def write(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_generated_folders_are_outside_both_corpora(self):
        for folder in ("QA", "qa-results", "QA-Reports", "QA-artifacts", "TestResults",
                       "test-results", "coverage", "Build", "BUILDS", "build-output",
                       "dist", "bin", "obj", "logs", "tmp", "CACHE", "temp", "vendor",
                       "deps", "dependencies", "node_modules", "qa-output", "artifacts"):
            path = f"nested/{folder}/report.md"
            self.write(path, "generated")
            for prepare in (knowledge.build_index, knowledge.graph_prepare):
                with self.subTest(path=path, prepare=prepare.__name__):
                    with self.assertRaisesRegex(ValueError, "supported source scope"):
                        prepare(self.root, [path])
        self.write("docs/qa-guide/build.md", "authored")
        knowledge.build_index(self.root, ["docs/qa-guide/build.md"])
        self.assertEqual("docs/qa-guide/build.md", knowledge.search(self.root, "authored")[0]["path"])

    def test_older_qa_cache_cannot_supply_results(self):
        self.write("QA/report.md", "obsolete")
        with patch.object(knowledge, "BLOCKED", knowledge.BLOCKED - {"qa"}):
            knowledge.build_index(self.root, ["QA/report.md"])
        self.assertEqual([], knowledge.search(self.root, "obsolete"))
        self.assertEqual(["QA/report.md"], knowledge.index_status(self.root)["stale"])

    def test_only_changed_files_and_matching_passages_are_read(self):
        paths = ["notes.md", "orders.md"]
        knowledge.build_index(self.root, paths)
        self.write("notes.md", "updated")
        with patch.object(knowledge, "source", wraps=knowledge.source) as read:
            self.assertEqual(1, knowledge.build_index(self.root, paths)["reused"])
            read.assert_called_once_with(self.root, "notes.md")
            read.reset_mock()
            self.assertEqual(1, len(knowledge.search(self.root, "filtered")))
            read.assert_called_once_with(self.root, "orders.md")
        self.assertEqual(0, knowledge.build_index(self.root, paths, refresh=True)["reused"])
        for name in ("trace.log.txt", "draft.tmp.md", "~draft.md"):
            self.write(name, "temporary")
            with self.assertRaises(ValueError):
                knowledge.build_index(self.root, [name])

    def test_partial_refresh_preserves_other_entries_and_checks_full_budget(self):
        paths = ["orders.md", "notes.md"]
        knowledge.build_index(self.root, paths)
        self.write("orders.md", "Changed order guidance.")
        with patch.object(knowledge, "source", wraps=knowledge.source) as read:
            self.assertEqual({"indexed": 2, "reused": 0, "removed": 0},
                             knowledge.build_index(self.root, ["orders.md"], refresh=True))
            read.assert_called_once_with(self.root, "orders.md")
        self.assertEqual("notes.md", knowledge.search(self.root, "[CSV]")[0]["path"])
        self.assertEqual("orders.md", knowledge.search(self.root, "Changed")[0]["path"])
        cache = self.root / ".delivery-kit/knowledge.json"
        original = cache.read_bytes()
        self.write(".delivery-kit/index-limits.json", '{"files": 1}')
        with self.assertRaisesRegex(ValueError, "budget exceeded"):
            knowledge.build_index(self.root, ["orders.md"], refresh=True)
        self.assertEqual(original, cache.read_bytes())
        with patch("builtins.print") as output:
            knowledge.run(self.root, ["index", "--refresh", "--replace", "orders.md"])
            self.assertEqual({"indexed": 1, "reused": 0, "removed": 1},
                             json.loads(output.call_args.args[0]))
        self.assertEqual([], knowledge.search(self.root, "[CSV]"))

    def test_literal_search_and_incremental_index(self):
        first = knowledge.build_index(self.root, ["orders.md", "notes.md"])
        self.assertEqual({"indexed": 2, "reused": 0, "removed": 0}, first)
        [match] = knowledge.search(self.root, "[CSV]")
        self.assertEqual(("notes.md", 1), (match["path"], match["line"]))
        [match] = knowledge.search(self.root, "EXPORT FILTERED")
        self.assertEqual("Orders", match["heading"])
        self.write("orders.md", "Updated order guidance.")
        self.assertEqual([], knowledge.search(self.root, "EXPORT FILTERED"))
        self.assertEqual(["orders.md"], knowledge.index_status(self.root)["stale"])
        self.assertEqual(1, knowledge.build_index(self.root, ["orders.md", "notes.md"])["reused"])
        self.assertEqual(1, knowledge.build_index(self.root, ["notes.md"])["removed"])

    def test_symbol_search_exact_qualified_declarations_and_bounds(self):
        self.write("module.py", "raise RuntimeError('must never execute')\n"
                   "class Exporter:\n"
                   "    async def export(self):\n"
                   "        def nested():\n"
                   "            pass\n"
                   "        return nested\n"
                   "def export_extra():\n"
                   "    pass\n"
                   "def export():\n" + "    # long body\n" * 20 + "    pass\n")
        self.write("unreviewed.py", "def export(): pass")
        self.write("broken.py", "def export(:")
        self.write("notes.md", "def export(): pass")
        knowledge.build_index(self.root, ["module.py", "broken.py", "notes.md"])
        [method] = knowledge.symbol(self.root, "Exporter.export")
        self.assertEqual(("module.py", "Exporter.export", "async-function", 3, 6),
                         tuple(method[key] for key in ("path", "symbol", "kind", "line", "declaration_end_line")))
        self.assertEqual("Exporter.export.nested", knowledge.symbol(self.root, "Exporter.export.nested")[0]["symbol"])
        matches = knowledge.symbol(self.root, "export")
        self.assertEqual(["Exporter.export", "export"], [item["symbol"] for item in matches])
        self.assertLessEqual(len(matches[1]["text"].splitlines()), 8)
        self.assertLessEqual(len(matches[1]["text"]), knowledge.MAX_QUERY + 120)
        self.assertEqual([], knowledge.symbol(self.root, "Export"))
        self.assertEqual([], knowledge.symbol(self.root, "exp"))
        with patch("builtins.print") as output:
            self.assertEqual(0, knowledge.run(self.root, ["symbol", "export", "--limit", "1"]))
            self.assertEqual([method], json.loads(output.call_args.args[0]))
        for name in ("export()", "Exporter.", ".export"):
            with self.assertRaises(ValueError):
                knowledge.symbol(self.root, name)
        self.write("module.py", "def export(): pass")
        self.assertEqual([], knowledge.symbol(self.root, "export"))
        knowledge.build_index(self.root, ["module.py"])
        self.assertEqual(1, knowledge.symbol(self.root, "export")[0]["line"])

    def test_impact_and_project_boundary(self):
        knowledge.build_index(self.root, ["notes.md"])
        [match] = knowledge.impact(self.root, ["orders.md"])["orders.md"]["references"]
        self.assertEqual("notes.md", match["path"])
        for path in ["../outside.md", str(self.root / "orders.md"), ".delivery-kit/secret.md"]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                knowledge.build_index(self.root, [path])
        self.write("large.md", "x" * (knowledge.MAX_BYTES + 1))
        with self.assertRaises(ValueError):
            knowledge.build_index(self.root, ["large.md"])
        alias = self.root / "alias.md"
        try:
            alias.symlink_to(self.root / "orders.md")
        except (OSError, NotImplementedError):
            return
        with self.assertRaises(ValueError):
            knowledge.build_index(self.root, [alias.name])

    def test_graph_contract_requires_approval_and_fresh_inputs_outputs(self):
        prefix = ".delivery-kit/graph/"
        executable = self.write("graphrag.exe", "")
        with patch.object(knowledge.subprocess, "run") as proc:
            prepared = knowledge.graph_prepare(self.root, ["orders.md"])
            self.assertEqual({"orders.md"}, prepared["sources"].keys())
            proc.assert_not_called()
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                knowledge.run(self.root, ["graph-index", "--executable", str(executable)])
            proc.assert_not_called()

            self.write(prefix + "settings.yaml", "example only")
            with self.assertRaisesRegex(ValueError, "missing or stale"):
                knowledge.graph_invoke(self.root, executable, "query", query="a question")

            proc.side_effect = lambda *args, **kwargs: self.write(
                prefix + "output/index.parquet", "synthetic output"
            )
            knowledge.run(self.root, ["graph-index", "--executable", str(executable),
                                      "--approve-provider"])
            index_args = proc.call_args.args[0]
            self.assertEqual(["index", "--root"], index_args[1:3])
            proc.side_effect = None
            knowledge.run(self.root, ["graph-query", "--executable", str(executable),
                                      "--approve-provider", "--method", "global", "--", "--literal"])
            query_args = proc.call_args.args[0]
            self.assertEqual(["--method", "global", "--", "--literal"], query_args[-4:])
            self.assertFalse(proc.call_args.kwargs["shell"])

            self.write(prefix + "output/index.parquet", "changed")
            with self.assertRaisesRegex(ValueError, "missing or stale"):
                knowledge.graph_invoke(self.root, executable, "query", query="a question")
            self.write("orders.md", "Changed source")
            with self.assertRaisesRegex(ValueError, "corpus is stale"):
                knowledge.graph_invoke(self.root, executable, "index")
            self.assertEqual(2, proc.call_count)

    def test_confirmed_archive_preserves_workspace_and_allows_reprepare(self):
        knowledge.graph_prepare(self.root, ["orders.md"])
        self.write(".delivery-kit/graph/settings.yaml", "reviewed settings")
        self.write(".delivery-kit/graph/output/example", "old index")
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            knowledge.run(self.root, ["graph-archive"])
        self.assertTrue((self.root / ".delivery-kit/graph").exists())
        with patch("builtins.print") as output:
            self.assertEqual(0, knowledge.run(self.root, ["graph-archive", "--confirm"]))
        archive_path = self.root / json.loads(output.call_args.args[0])["archive"]
        self.assertEqual("reviewed settings", (archive_path / "settings.yaml").read_text())
        self.assertEqual("old index", (archive_path / "output/example").read_text())
        knowledge.graph_prepare(self.root, ["notes.md"])
        self.assertTrue((archive_path / "input/source-001.txt").is_file())
        self.assertFalse((self.root / ".delivery-kit/graph/settings.yaml").exists())

    def test_index_rejects_hardlinked_cache(self):
        original = self.write("untouched.md", "{}")
        cache = self.root / ".delivery-kit/knowledge.json"
        cache.parent.mkdir()
        try:
            os.link(original, cache)
        except (OSError, NotImplementedError):
            cache.write_text("{}")
            actual_stat = Path.stat

            def linked_cache_stat(path, *args, **kwargs):
                result = actual_stat(path, *args, **kwargs)
                if path == cache and kwargs.get("follow_symlinks", True):
                    return SimpleNamespace(st_mode=result.st_mode, st_nlink=2)
                return result

            mocked_stat = patch.object(Path, "stat", linked_cache_stat)
            mocked_stat.start()
            self.addCleanup(mocked_stat.stop)
        with self.assertRaises(ValueError):
            knowledge.build_index(self.root, ["orders.md"])
        with self.assertRaises(ValueError):
            knowledge.search(self.root, "orders")
        self.assertEqual("{}", original.read_text())

    def test_index_first_write_protects_project_state(self):
        self.assertEqual([], knowledge.search(self.root, "orders"))
        self.assertFalse((self.root / ".delivery-kit").exists())
        knowledge.build_index(self.root, ["orders.md"])
        self.assertEqual("*", (self.root / ".delivery-kit/.gitignore").read_text().strip())

    def test_index_rejects_linked_cache(self):
        outside = self.write("untouched.md", "{}")
        cache = self.root / ".delivery-kit/knowledge.json"
        cache.parent.mkdir()
        try:
            cache.symlink_to(outside)
        except (OSError, NotImplementedError):
            cache.write_text("{}")
            actual_lstat = Path.lstat

            def linked_cache_lstat(path):
                if path == cache:
                    return SimpleNamespace(st_mode=0o120777)
                return actual_lstat(path)

            mocked_lstat = patch.object(Path, "lstat", linked_cache_lstat)
            mocked_lstat.start()
            self.addCleanup(mocked_lstat.stop)
        with self.assertRaises(ValueError):
            knowledge.build_index(self.root, ["orders.md"])
        with self.assertRaises(ValueError):
            knowledge.search(self.root, "orders")
        self.assertEqual("{}", outside.read_text())

    def test_graph_rejects_unreviewed_input(self):
        knowledge.graph_prepare(self.root, ["orders.md"])
        self.write(".delivery-kit/graph/input/unreviewed.txt", "outside the manifest")
        with self.assertRaisesRegex(ValueError, "input scope changed"):
            knowledge.graph_invoke(self.root, "graphrag", "index")

    def test_diagnosis_and_live_fallback_for_reviewed_candidates(self):
        self.write("docs/token-guide.md", "Authored discussion of authentication.")
        self.write("credentials/key.md", "never expose this secret")
        self.write("docs/workflow.md", "Choose status filtering before CSV export.")
        knowledge.build_index(self.root, ["orders.md", "notes.md"])
        self.write("orders.md", "# Orders\nChoose the new status filter.")
        paths = ["orders.md", "notes.md", "docs/workflow.md",
                 "docs/token-guide.md", "credentials/key.md", "../key.md"]
        result = knowledge.diagnose(self.root, paths)
        self.assertEqual({"state": "stale", "indexed": 2, "stale": 1}, result["local"])
        self.assertEqual(["stale", "current", "outside-index", "sensitive-name",
                          "reserved-path-component", "unreadable-or-unsafe"],
                         [item["state"] for item in result["candidates"]])
        encoded = json.dumps(result)
        for private in paths + ["never expose", "authentication"]:
            self.assertNotIn(private, encoded)
        approved = paths[:3]
        self.assertEqual([], knowledge.search(self.root, "new status filter"))
        [live] = knowledge.direct_search(self.root, approved, "new status filter")
        self.assertEqual(("orders.md", "Orders", 2),
                         (live["path"], live["heading"], live["line"]))
        with self.assertRaises(ValueError):
            knowledge.direct_search(self.root, paths, "token")
        knowledge.build_index(self.root, approved)
        self.assertEqual([live], knowledge.search(self.root, "new status filter"))
        self.assertEqual("notes.md", knowledge.search(self.root, "[CSV]")[0]["path"])
        self.assertEqual([], knowledge.search(self.root, "never expose"))

    def test_interrupted_local_rebuild_preserves_previous_cache(self):
        knowledge.build_index(self.root, ["orders.md", "notes.md"])
        cache = self.root / ".delivery-kit/knowledge.json"
        original = cache.read_bytes()
        with patch.object(knowledge.os, "replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                knowledge.build_index(self.root, ["notes.md"])
        self.assertEqual(original, cache.read_bytes())
        cache.write_text('{"truncated":', encoding="utf-8")
        self.assertEqual("unreadable-or-incompatible", knowledge.diagnose(self.root, [])["local"]["state"])
        with self.assertRaises(ValueError):
            knowledge.build_index(self.root, ["orders.md"], refresh=True)
        knowledge.build_index(self.root, ["orders.md", "notes.md"], refresh=True, replace=True)
        self.assertEqual("ready", knowledge.diagnose(self.root, [])["local"]["state"])
        self.assertEqual("orders.md", knowledge.search(self.root, "filtered orders")[0]["path"])

    def test_graph_diagnostics_distinguish_interruption_and_stale_artifacts(self):
        prefix = ".delivery-kit/graph/"
        executable = self.write("graphrag.exe", "")
        knowledge.graph_prepare(self.root, ["orders.md", "notes.md"])
        self.assertEqual("configuration-unreadable-or-missing",
                         knowledge.diagnose(self.root, [])["graph"])
        self.write(prefix + "settings.yaml", "embedding: existing model")
        with patch.object(knowledge.subprocess, "run") as proc:
            self.assertEqual("index-missing-or-interrupted", knowledge.diagnose(self.root, [])["graph"])
            proc.assert_not_called()
            proc.side_effect = OSError("interrupted")
            with self.assertRaises(OSError):
                knowledge.graph_invoke(self.root, executable, "index")
            self.assertEqual("index-missing-or-interrupted", knowledge.diagnose(self.root, [])["graph"])
            proc.side_effect = lambda *args, **kwargs: self.write(
                prefix + "output/embeddings.parquet", "synthetic embedding"
            )
            knowledge.graph_invoke(self.root, executable, "index")
            self.assertEqual("receipt-current", knowledge.diagnose(self.root, [])["graph"])
            self.write(prefix + "output/embeddings.parquet", "stale embedding")
            self.assertEqual("index-output-stale", knowledge.diagnose(self.root, [])["graph"])
            self.write(prefix + "settings.yaml", "embedding: changed model")
            self.assertEqual("index-configuration-stale", knowledge.diagnose(self.root, [])["graph"])
            self.write("notes.md", "changed input")
            self.assertEqual("source-scope-stale-or-incompatible", knowledge.diagnose(self.root, [])["graph"])
            self.assertEqual(2, proc.call_count)


if __name__ == "__main__":
    unittest.main()
