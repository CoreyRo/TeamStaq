import json
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                      / "plugins" / "software-delivery-kit" / "runtime"))
import context
import context_compiler
import context_store


class ContextStoreTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.db = context_store.connect(self.root)
        self.addCleanup(self.db.close)

    def write(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_index_and_metadata(self):
        paths = ["AGENTS.md", ".agents/skills/qa/SKILL.md", "rules/handoff.md", "decisions/older.md"]
        self.write(paths[0], "# Workflow\nRespect authorization.")
        self.write(paths[1], "---\nname: evidence-reuse\nversion: '2'\n---\n# Evidence\nReuse valid evidence.")
        self.write(paths[2], """---
id: qa-handoff
type: rule
authority: 95
roles:
  - developer
  - qa
triggers: [task_completed, ready_for_review]
mandatory: true
requires: evidence-reuse
related:
  - AGENTS.md
supersedes: [older]
---
# Handoff
Report verification directly to project management.
""")
        self.write(paths[3], "---\nid: older\nkind: decision\n---\nOld handoff procedure.")
        # "qa" is a reserved generated directory even under the documented skill exception.
        with self.assertRaises(ValueError):
            context_store.sync(self.db, self.root, paths)
        paths[1] = ".agents/skills/evidence-reuse/SKILL.md"
        self.write(paths[1], "---\nname: evidence-reuse\nversion: '2'\n---\n# Evidence\nReuse valid evidence.")
        result = context_store.sync(self.db, self.root, paths)
        self.assertEqual({"indexed": 4, "changed": 4, "reused": 0, "removed": 0}, result)
        rule = self.db.execute("SELECT * FROM rules WHERE id='qa-handoff'").fetchone()
        self.assertEqual(["developer", "qa"], json.loads(rule["roles"]))
        self.assertEqual(["task_completed", "ready_for_review"], json.loads(rule["triggers"]))
        self.assertEqual(1, rule["mandatory"])
        self.assertEqual(1, self.db.execute("SELECT mandatory FROM rules WHERE id='AGENTS.md'").fetchone()[0])
        self.assertEqual(95, self.db.execute("SELECT authority FROM documents WHERE key='qa-handoff'").fetchone()[0])
        self.assertEqual("2", self.db.execute("SELECT version FROM documents WHERE key='evidence-reuse'").fetchone()[0])
        self.assertEqual("evidence-reuse", self.db.execute("SELECT id FROM skills").fetchone()[0])
        self.assertEqual("older", self.db.execute("SELECT id FROM decisions").fetchone()[0])
        self.assertEqual({("evidence-reuse", "requires"), ("AGENTS.md", "related"), ("older", "supersedes")},
                         {tuple(row) for row in self.db.execute("SELECT target,kind FROM relationships")})
        [chunk] = context_store.search(self.db, "verification")
        match = self.db.execute("SELECT start_line,end_line,text FROM chunks WHERE id=?", (chunk,)).fetchone()
        self.assertEqual((15, 16), (match["start_line"], match["end_line"]))
        self.assertIn("Report verification", match["text"])
        self.write(paths[2], "---\nid: qa-handoff\ntype: rule\nrequires: [other]\n---\nRevised handoff.")
        context_store.sync(self.db, self.root, paths)
        self.assertEqual([("other", "requires")], [tuple(row) for row in self.db.execute(
            "SELECT target,kind FROM relationships WHERE source='qa-handoff'")])
        self.assertEqual(0, self.db.execute("SELECT mandatory FROM rules WHERE id='qa-handoff'").fetchone()[0])
        self.assertEqual([], context_store.search(self.db, "verification"))

    def test_reviewed_codex_skill_is_indexed_without_sibling_discovery(self):
        path = ".codex/skills/custom/SKILL.md"
        self.write(path, "# Custom skill")
        self.write(".codex/skills/unreviewed/SKILL.md", "# Private")
        context.refresh(self.db, self.root, [path])
        context.refresh(self.db, self.root)
        result = context_compiler.skill(self.db, "custom")
        self.assertEqual([path], [part["path"] for part in result["passages"]])
        self.assertEqual(["custom"], [r[0] for r in self.db.execute("SELECT id FROM skills")])
        for excluded in (".codex/skills/custom/notes.md", ".codex/skills/custom/sub/SKILL.md",
                         ".codex/skills/.hidden/SKILL.md", ".codex/skills/qa/SKILL.md"):
            with self.subTest(excluded=excluded), self.assertRaises(ValueError):
                context_store.sync(self.db, self.root, [excluded])

    def test_incremental_changes_preserve_identical_chunks_and_embeddings(self):
        first = self.write("guide.md", "# Alpha\nStable instructions.\n# Beta\nOld pass.")
        removed = self.write("remove.md", "Obsolete item")
        context_store.sync(self.db, self.root, ["guide.md", "remove.md"])
        retained = self.db.execute("SELECT id,hash FROM chunks WHERE text LIKE '# Alpha%'").fetchone()
        self.db.execute("INSERT INTO embeddings VALUES (?,?,?)", (retained["hash"], "test", b"vector"))
        self.db.execute("INSERT INTO retrieval_cache VALUES ('test','cached')")
        self.db.execute("INSERT INTO checkpoints VALUES ('saved','state')")
        self.db.execute("INSERT INTO metrics VALUES ('observed')")
        self.db.commit()
        result = context_store.sync(self.db, self.root, ["guide.md", "remove.md"])
        self.assertEqual(2, result["reused"])
        self.assertEqual("cached", self.db.execute("SELECT value FROM retrieval_cache").fetchone()[0])
        first.write_text("# New\nAdded line\n# Alpha\nStable instructions.\n# Beta\nNew pass.", encoding="utf-8")
        removed.unlink()
        self.assertEqual(["guide.md", "remove.md"], context_store.stale(self.db, self.root))
        result = context_store.sync(self.db, self.root, ["guide.md", "remove.md"])
        self.assertEqual((1, 1), (result["changed"], result["removed"]))
        self.assertEqual([], context_store.stale(self.db, self.root))
        self.assertEqual([], context_store.search(self.db, "obsolete"))
        self.assertEqual([], context_store.search(self.db, "old"))
        self.assertEqual([retained["id"]], context_store.search(self.db, "stable instructions"))
        self.assertEqual(3, self.db.execute("SELECT start_line FROM chunks WHERE id=?", (retained["id"],)).fetchone()[0])
        self.assertEqual(b"vector", self.db.execute("SELECT vector FROM embeddings").fetchone()[0])
        self.assertIsNone(self.db.execute("SELECT value FROM retrieval_cache").fetchone())
        self.assertEqual("state", self.db.execute("SELECT data FROM checkpoints").fetchone()[0])
        self.assertEqual("observed", self.db.execute("SELECT data FROM metrics").fetchone()[0])

    def test_scope_and_transactional_failure(self):
        self.write("guide.md", "Approved content")
        context_store.sync(self.db, self.root, ["guide.md"])
        for path in ("../outside.md", ".delivery-kit/private.md", "cache/generated.md",
                     ".agents/config.md", ".agents/skills/sample/private/key.md",
                     "docs/credential-notes.md", "binary.png"):
            with self.subTest(path=path):
                if not path.startswith("../"):
                    self.write(path, "private")
                with self.assertRaises(ValueError):
                    context_store.sync(self.db, self.root, ["guide.md", path])
        self.write("one.md", "---\nid: duplicate\n---\nOne")
        self.write("two.md", "---\nid: duplicate\n---\nTwo")
        with self.assertRaises(sqlite3.IntegrityError):
            context_store.sync(self.db, self.root, ["one.md", "two.md"])
        self.assertEqual(1, self.db.execute("SELECT COUNT(*) FROM documents").fetchone()[0])
        self.assertEqual(1, len(context_store.search(self.db, "approved")))
        self.assertEqual([], context_store.search(self.db, '"unmatched" OR private'))
        self.assertEqual([], context_store.search(self.db, "?!"))

    def test_readonly_and_redirected_database_files(self):
        self.write("guide.md", "Visible rule")
        context_store.sync(self.db, self.root, ["guide.md"])
        with context_store.connect(self.root, readonly=True) as reader:
            self.assertEqual(1, len(context_store.search(reader, "visible")))
            with self.assertRaises(sqlite3.OperationalError):
                reader.execute("DELETE FROM documents")
        reader.close()
        self.assertEqual("*", (self.root / ".delivery-kit/.gitignore").read_text().strip())
        original = self.write("outside.db", "untouched")
        sidecar = self.root / ".delivery-kit/context.db-wal"
        try:
            os.link(original, sidecar)
        except OSError:
            sidecar.write_text("placeholder")
            original_stat = Path.stat
            def sidecar_stat(path, *args, **kwargs):
                result = original_stat(path, *args, **kwargs)
                if path == sidecar and kwargs.get("follow_symlinks", True):
                    return SimpleNamespace(st_mode=result.st_mode, st_nlink=2,
                                           st_file_attributes=0)
                return result
            with patch.object(Path, "stat", sidecar_stat):
                with self.assertRaises(ValueError):
                    context_store.connect(self.root)
        else:
            with self.assertRaises(ValueError):
                context_store.connect(self.root)
        self.assertEqual("untouched", original.read_text())
        sidecar.unlink()

    def test_stale_fast_path_and_explicit_sync_hashes_all_sources(self):
        first = self.write("first.md", "First")
        second = self.write("second.md", "Second")
        paths = ["first.md", "second.md"]
        context_store.sync(self.db, self.root, paths)
        with patch.object(context_store, "read_source", wraps=context_store.read_source) as read:
            self.assertEqual([], context_store.stale(self.db, self.root))
            read.assert_not_called()
            first.write_text("Changed contents", encoding="utf-8")
            self.assertEqual(["first.md"], context_store.stale(self.db, self.root))
            read.assert_called_once_with(first)
            read.reset_mock()
            context_store.sync(self.db, self.root, paths)
            self.assertEqual([first, second], [call.args[0] for call in read.call_args_list])
            read.reset_mock()
            info = second.stat()
            os.utime(second, ns=(info.st_atime_ns, info.st_mtime_ns + 10_000_000))
            self.assertEqual([], context_store.stale(self.db, self.root))
            read.assert_called_once_with(second)
        context_store.sync(self.db, self.root, paths)
        self.assertEqual([], context_store.stale(self.db, self.root))

    def test_malformed_rule_metadata_and_non_markdown_sources(self):
        paths = ["AGENTS.md", "script.py"]
        host = "---\nmandatory: arbitrary host formatting\nroles: [invalid\n---\nFollow project rules."
        self.write(paths[0], host)
        self.write(paths[1], "---\nid: code\nmandatory: true\n---\nprint('code')\n")
        context_store.sync(self.db, self.root, paths)
        self.assertEqual([("AGENTS.md", 1)], [tuple(row) for row in self.db.execute(
            "SELECT id,mandatory FROM rules")])
        self.assertEqual(host, "\n".join(row[0] for row in self.db.execute(
            "SELECT text FROM chunks JOIN documents ON document_id=documents.id "
            "WHERE path='AGENTS.md' ORDER BY start_line")))
        self.assertEqual("script.py", self.db.execute(
            "SELECT key FROM documents WHERE path='script.py'").fetchone()[0])
        malformed = [
            "id: test\nmandatory: true\nroles: [qa",
            "id: test\nmandatory: false\nmandatory: true",
            "id: test\nmandatory: true\nroles:\n  nested: mapping",
            "id: test\nmandatory : true",
            "id: test\nmandatory: true\nroles: qa\n- pm",
            "id: test\nmandatory: maybe",
            "id: test\nmandatory true",
        ]
        for metadata in malformed:
            with self.subTest(metadata=metadata):
                self.write("rule.md", "---\n" + metadata + "\n---\nInstructions.")
                with self.assertRaises(ValueError):
                    context_store.sync(self.db, self.root, paths + ["rule.md"])
        self.write("rule.md", "---\nid: test\nmandatory: true\nInstructions.")
        with self.assertRaises(ValueError):
            context_store.sync(self.db, self.root, paths + ["rule.md"])
        self.assertEqual(2, self.db.execute("SELECT count(*) FROM documents").fetchone()[0])

    def test_schema_upgrade_requires_resync_and_preserves_checkpoint(self):
        self.write("guide.md", "Instructions")
        context_store.sync(self.db, self.root, ["guide.md"])
        with self.db:
            self.db.execute("INSERT INTO checkpoints VALUES ('saved','state')")
            self.db.execute("ALTER TABLE documents DROP COLUMN stamp")
            self.db.execute("PRAGMA user_version=1")
        self.db.close()
        with self.assertRaises(ValueError):
            context_store.connect(self.root, readonly=True)
        db = context_store.connect(self.root)
        self.addCleanup(db.close)
        self.assertEqual(["guide.md"], context_store.stale(db, self.root))
        context_store.sync(db, self.root, ["guide.md"])
        self.assertEqual([], context_store.stale(db, self.root))
        self.assertEqual("state", db.execute("SELECT data FROM checkpoints").fetchone()[0])


if __name__ == "__main__":
    unittest.main()
