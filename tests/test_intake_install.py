"""Verify assignment intake is delivered by local setup and a managed upgrade."""

from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import install
from scripts import update


class IntakeInstallationTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.source = update.SOURCE_ROOT
        self.old = self.root / "old"
        self.old.mkdir()

    def install(self, source, target):
        with redirect_stdout(StringIO()) as output:
            install.setup_local(source, target, dry_run=False)
        self.assertIn("restart Codex", output.getvalue())
        self.assertIn("chat access unverified", output.getvalue())
        settings = dict(mode="full-studio", tracker="linear", github="off", dashboard="off",
                        mcp="on", graphrag="defer", qa_merge="off")
        (target / ".delivery-kit/preferences.json").write_text(json.dumps(settings))

    def run_update(self, target, *options):
        output = StringIO()
        with redirect_stdout(output):
            result = update.main([str(target), "--baseline", str(self.old), *options])
        self.assertEqual(result, 0, output.getvalue())
        return output.getvalue()

    def assert_intake_available(self, target, instructions):
        self.assertIn("kit.py intake", instructions.read_text(encoding="utf-8"))
        env = dict(os.environ)
        env.pop("DELIVERY_KIT_ROOT", None)
        result = subprocess.run(
            [sys.executable, "-B", ".delivery-kit/runtime/kit.py", "intake", "research"],
            cwd=target, env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertTrue(result.stdout, result.stderr)
        self.assertIs(json.loads(result.stdout)["ready"], False)
        kit = [sys.executable, "-B", ".delivery-kit/runtime/kit.py"]
        def run(*args, stdin=None):
            return json.loads(subprocess.run([*kit, *args], cwd=target, env=env, check=True,
                              capture_output=True, text=True, input=stdin, timeout=30).stdout)

        (target / "notes.md").write_text("# Routes\n\n" + "Other details. " * 30 +
                                         "\n\nJuniper42 has a bridge.\n", encoding="utf8")
        run("context", "sync", "notes.md")
        search = ("context", "search-knowledge", "--query", "Juniper42")
        self.assertEqual(run(*search), run(*search, "--detail", "full"))
        excerpt, = run(*search, "--detail", "adaptive")
        self.assertEqual(excerpt["text"], "Juniper42 has a bridge.")
        self.assertTrue(excerpt["excerpt"])
        request = {"jsonrpc": "2.0", "method": "tools/call", "id": 1,
                   "params": {"name": "search_knowledge",
                              "arguments": {"query": "Juniper42", "detail": "adaptive"}}}
        response = run("mcp", "--root", str(target), stdin=json.dumps(request) + "\n")
        self.assertFalse(response["result"]["isError"])
        self.assertEqual(json.loads(response["result"]["content"][0]["text"]), [excerpt])
        request["params"]["arguments"]["window"] = "2"
        response = run("mcp", "--root", str(target), stdin=json.dumps(request) + "\n")
        page = run(*search, "--detail", "adaptive", "--window", "2")
        self.assertEqual(json.loads(response["result"]["content"][0]["text"]), page)
        hit, = page["hits"]
        self.assertEqual(dict(hit, **page["sources"][hit.pop("source")]), excerpt)
        request["params"] = {"name": "get_index_health", "arguments": {}}
        response = run("mcp", "--root", str(target), stdin=json.dumps(request) + "\n")
        health = json.loads(response["result"]["content"][0]["text"])
        self.assertEqual(health["status"], "ready")
        self.assertNotIn("connectionId", run("context", "get-index-health"))
        self.assertNotIn("chatIdentity", run("doctor", "--probe-mcp"))
        self.assertEqual(run("doctor", "--chat-id", health["connectionId"])["chatIdentity"], "matched")
        return health["connectionId"]

    def test_fresh_install_and_upgrade_preserve_project_instructions(self):
        fresh = self.root / "fresh"
        fresh.mkdir()
        self.install(self.source, fresh)
        other_id = self.assert_intake_available(fresh, fresh / install.INSTRUCTIONS)

        plugin = update._plugin_root(self.source)
        for original in install._source_files(plugin).values():
            destination = self.old / original
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.source / original, destination)
        old_instructions = self.old / install.INSTRUCTIONS
        old_content = old_instructions.read_text(encoding="utf-8").replace(
            "kit.py intake", "kit.py prior-intake"
        ) + "\nSynthetic baseline marker.\n"
        old_instructions.write_text(old_content, encoding="utf-8")
        with (self.old / plugin / "runtime/kit.py").open("ab") as runtime:
            runtime.write(b"\n# Prior runtime fixture\n")

        target = self.root / "existing"
        target.mkdir()
        primary = target / install.INSTRUCTIONS
        project_rules = b"# Project instructions\n\nPreserve local project policy.\n"
        primary.write_bytes(project_rules)
        self.install(self.old, target)
        health = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                  "params": {"name": "get_index_health", "arguments": {}}}
        old_reply = subprocess.run([sys.executable, "-B", ".delivery-kit/runtime/kit.py", "mcp",
                                    "--root", str(target)], cwd=target, input=json.dumps(health) + "\n",
                                   capture_output=True, text=True, check=True, timeout=30)
        old_id = json.loads(json.loads(old_reply.stdout)["result"]["content"][0]["text"])["connectionId"]
        companion = target / install.COMPANION
        self.assertEqual(primary.read_bytes(), project_rules)
        self.assertEqual(companion.read_bytes(), old_instructions.read_bytes())

        self.assertIn(f"update: {install.COMPANION.as_posix()}", self.run_update(target))
        self.assertEqual(companion.read_bytes(), old_instructions.read_bytes())
        applied = self.run_update(target, "--apply")
        self.assertIn(f"update: {install.COMPANION.as_posix()}", applied)
        self.assertIn("restart Codex", applied)
        self.assertEqual(primary.read_bytes(), project_rules)
        self.assertEqual(companion.read_bytes(), (fresh / install.INSTRUCTIONS).read_bytes())
        current_id = self.assert_intake_available(target, companion)
        self.assertNotEqual(current_id, other_id)
        self.assertNotEqual(current_id, old_id)
        mismatch = subprocess.run([sys.executable, "-B", ".delivery-kit/runtime/kit.py", "doctor",
                                   "--chat-id", other_id], cwd=target, capture_output=True, text=True, timeout=30)
        self.assertEqual(mismatch.returncode, 2)
        self.assertIn("identity mismatch", mismatch.stderr)

        self.assertIn(f"already-current: {install.COMPANION.as_posix()}",
                      self.run_update(target, "--apply"))
        self.assertEqual(primary.read_bytes(), project_rules)
        self.assertEqual(companion.read_bytes(), (fresh / install.INSTRUCTIONS).read_bytes())
