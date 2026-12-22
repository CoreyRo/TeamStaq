import argparse
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/software-delivery-kit/runtime"))
import continuity
import storage
import workflow


class ContinuityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.directory = self.root / ".delivery-kit"
        self.state = self.directory / "state.json"
        with storage.locked_state(self.root) as state:
            state.update(holds={"A": "wait"}, assignments={"A": {"owner": "dev"}})
        self.rows = [
            dict(id="main", kind="coordinator", thread="host1", status="active"),
            dict(id="web", kind="department", thread="host2", status="active"),
            dict(id="dev", kind="worker", thread="host3", status="active", department="web"),
            dict(id="paused", kind="worker", thread="host4", status="paused", department="web"),
            dict(id="qa", kind="department", thread="host5", status="inactive"),
        ]

    def cli(self, *args):
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(continuity.run(self.root, list(args)), 0)
        self.assertNotIn("host3", output.getvalue())
        return json.loads(output.getvalue())

    def adopt(self, rows=None):
        payload = {"project": str(self.root), "members": self.rows[:1] if rows is None else rows}
        (self.root / "roster.json").write_text(json.dumps(payload))
        return self.cli("adopt", "--file", "roster.json")

    def ack(self, member, revision):
        return self.cli("ack", "--id", member, "--revision", revision)

    def test_plan_and_receipts_preserve_work(self):
        before = storage.read_state(self.root)
        report = self.adopt()
        self.assertEqual(report["pending"], ["main"])
        self.assertEqual(report["deferred"], [])
        self.assertTrue(continuity.pending(self.root, "dev"))
        for member in ("other", "paused", "qa", "dev"):
            with self.assertRaises(ValueError):
                self.ack(member, report["revision"])
        updated = self.ack("main", report["revision"])
        self.assertEqual(updated["acknowledged"], ["main"])
        self.assertFalse(continuity.pending(self.root, "dev"))
        timestamp = self.state.stat().st_mtime_ns
        self.assertEqual(updated, self.adopt())
        self.assertEqual(updated, self.cli())
        self.assertEqual(updated, self.cli("status"))
        self.assertEqual(timestamp, self.state.stat().st_mtime_ns)
        after = storage.read_state(self.root)
        del after["continuity"]
        self.assertEqual(before, after)
        (self.root / "AGENTS.md").write_text("new instructions")
        self.assertTrue(continuity.pending(self.root, "dev"))
        with self.assertRaises(ValueError):
            self.ack("main", report["revision"])

    def test_revision_tracks_sources_only(self):
        previous = continuity.revision(self.root)
        for name in ("AGENTS.md", ".agents/skills/qa/SKILL.md", ".agents/skills/qa/references/r.md",
                     "AGENTS.software-delivery-kit.md", ".delivery-kit/project-profile.json", ".delivery-kit/preferences.json",
                     ".delivery-kit/policy.json", ".delivery-kit/runtime/kit.py"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("one")
            current = continuity.revision(self.root)
            self.assertNotEqual(previous, current)
            path.write_text("two")
            previous = continuity.revision(self.root)
            self.assertNotEqual(current, previous)
        (self.root / "README.md").write_text("unrelated")
        self.assertEqual(previous, continuity.revision(self.root))

    @unittest.skipUnless(os.name == "nt", "Windows skill junction")
    def test_skill_mirror_refresh_and_link_validation(self):
        from _winapi import CreateJunction
        skills = self.root / ".agents" / "skills"
        skills.mkdir(parents=True)
        mirror = skills / "qa"
        canonical = self.root / ".codex" / "skills" / "qa"
        canonical.mkdir(parents=True)
        source = canonical / "SKILL.md"
        source.write_text("one")
        CreateJunction(str(canonical), str(mirror))
        revision = self.adopt()["revision"]
        self.ack("main", revision)
        source.write_text("two")
        update, = self.cli("status")["updates"]
        self.assertEqual(update["changed"], [".codex/skills/qa/SKILL.md"])

        other = self.root / "other"
        other.mkdir()
        nested = canonical / "nested"
        CreateJunction(str(other), str(nested))
        with self.assertRaisesRegex(ValueError, "Linked path"):
            continuity.revision(self.root)
        nested.rmdir()
        mirror.rmdir()
        CreateJunction(str(other), str(mirror))
        with self.assertRaisesRegex(ValueError, "Linked path"):
            continuity.revision(self.root)

        mirror.rmdir()
        source.unlink()
        canonical.rmdir()
        CreateJunction(str(other), str(canonical))
        CreateJunction(str(canonical), str(mirror))
        with self.assertRaisesRegex(ValueError, "Linked path"):
            continuity.revision(self.root)

    def test_reactivation_drops_old_receipt(self):
        rev = self.adopt()["revision"]
        self.ack("main", rev)
        self.adopt([dict(self.rows[0], status="paused")])
        self.assertTrue(continuity.pending(self.root, "dev"))
        self.assertIn("main", self.adopt([self.rows[0]])["pending"])

    def test_workflow_claim_checks_registered_recipient_first(self):
        self.adopt()
        parser = argparse.ArgumentParser()
        workflow.register(parser.add_subparsers(dest="command"))
        args = parser.parse_args(["worker", "claim", "dev", "--card", "A", "--file", "a",
                                  "--summary", "write"])
        with self.assertRaisesRegex(ValueError, "Refresh the primary Coordinator"):
            workflow.execute(self.root, args)
        self.assertEqual(storage.read_state(self.root)["workers"], [])

    def test_rejects_forged_or_conflicting_import_atomically(self):
        self.adopt()
        before = self.state.read_bytes()
        for row in (dict(self.rows[0], thread="other"), dict(self.rows[1], ack="made-up"),
                    dict(self.rows[2], id="new"), dict(self.rows[2], id="new", thread="new", department="none"),
                    dict(self.rows[0], id="main2", thread="other")):
            with self.assertRaises(ValueError):
                self.adopt([row])
            self.assertEqual(before, self.state.read_bytes())

    def claim(self, worker):
        parser = argparse.ArgumentParser()
        workflow.register(parser.add_subparsers(dest="command"))
        args = parser.parse_args(["worker", "claim", worker, "--department", "web",
                                  "--card", "A", "--file", "a", "--summary", "write"])
        workflow.execute(self.root, args)

    def test_unregistered_direct_claim(self):
        with storage.locked_state(self.root) as state:
            state["issues"].append(dict(id="A", milestone="M"))
        self.claim("dev")
        state = storage.read_state(self.root)
        self.assertNotIn("continuity", state)
        self.assertEqual(state["workers"][0]["id"], "dev")

    def test_upgrade_retires_routing_preserving_active_work(self):
        self.adopt()
        with storage.locked_state(self.root) as state:
            state["continuity"]["members"].update({row["id"]: row for row in self.rows[1:]})
            state["coordination"] = {"checkpoints": {"A": {"holds": ["owner"]}}}
            state["tasks"] = {"B": {"smoke": "passed", "qa": "pending"}}
            state["workers"].append(dict(id="existing", department="web", status="active", files=["b"], resources=[]))
            state["issues"].append(dict(id="A", milestone="M"))
        before = storage.read_state(self.root)
        report = self.cli("plan")
        self.assertEqual(report["pending"], ["main"])
        self.assertIsNone(continuity.delivery(self.root, before, "dev", {"orchestration"}))
        self.assertEqual(storage.read_state(self.root), before)
        self.ack("main", report["revision"])
        after = storage.read_state(self.root)
        self.assertEqual(list(after.pop("continuity")["members"]), ["main"])
        before.pop("continuity")
        self.assertEqual(before, after)
        with self.assertRaisesRegex(ValueError, "Explicit hold"):
            self.claim("dev")
        with storage.locked_state(self.root) as state:
            state["coordination"]["checkpoints"]["A"]["holds"].clear()
        for alias in ("main", "MAIN"):
            with self.assertRaises(ValueError):
                self.claim(alias)
        self.claim("dev")
        (self.root / "AGENTS.md").write_text("new policy")
        update, = self.cli()["updates"]
        self.assertEqual(update["recipients"], ["main"])
        self.assertEqual(update["changed"], ["AGENTS.md"])
        with self.assertRaisesRegex(ValueError, "Refresh"):
            self.claim("other")

    def test_copied_worktree_is_not_authority(self):
        self.adopt()
        with tempfile.TemporaryDirectory() as other:
            copy = Path(other).resolve()
            shutil.copy(self.root / "roster.json", copy)
            with storage.locked_state(copy):
                pass
            with self.assertRaisesRegex(ValueError, "worktree"):
                continuity.run(copy, ["adopt", "--file", "roster.json"])
            shutil.copy(self.state, copy / ".delivery-kit")
            with self.assertRaisesRegex(ValueError, "worktree"):
                continuity.health(copy)
            self.assertNotEqual(continuity.revision(copy), continuity.revision(self.root))

    def test_lazy_suggestions_and_mode_gates(self):
        (self.root / "package.json").touch()
        before = self.state.read_bytes()
        self.assertIn("web", self.cli("recommend")["suggested"])
        self.assertEqual(before, self.state.read_bytes())
        self.adopt()
        self.assertEqual(self.cli("recommend")["reuse"], [])
        settings = dict(mode="orchestrator", tracker="markdown", github="off", dashboard="off",
                        mcp="off", graphrag="defer", qa_merge="off")
        prefs = self.directory / "preferences.json"
        prefs.write_text(json.dumps(settings))
        self.assertNotIn("qa", self.cli("recommend")["suggested"])
        with self.assertRaisesRegex(ValueError, "primary Coordinator"):
            self.adopt([dict(self.rows[4], status="active")])
        prefs.write_text(json.dumps(dict(settings, mode="custom", features=[])))
        with self.assertRaisesRegex(ValueError, "orchestration is disabled"):
            self.cli("plan")
        self.assertEqual(continuity.health(self.root)["pending"], [])
