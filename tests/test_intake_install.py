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
        with redirect_stdout(StringIO()):
            install.setup_local(source, target, dry_run=False, no_mcp=True)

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

    def test_fresh_install_and_upgrade_preserve_project_instructions(self):
        fresh = self.root / "fresh"
        fresh.mkdir()
        self.install(self.source, fresh)
        self.assert_intake_available(fresh, fresh / install.INSTRUCTIONS)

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

        target = self.root / "existing"
        target.mkdir()
        primary = target / install.INSTRUCTIONS
        project_rules = b"# Project instructions\n\nPreserve local project policy.\n"
        primary.write_bytes(project_rules)
        self.install(self.old, target)
        companion = target / install.COMPANION
        self.assertEqual(primary.read_bytes(), project_rules)
        self.assertEqual(companion.read_bytes(), old_instructions.read_bytes())

        self.assertIn(f"update: {install.COMPANION.as_posix()}", self.run_update(target))
        self.assertEqual(companion.read_bytes(), old_instructions.read_bytes())
        self.assertIn(f"update: {install.COMPANION.as_posix()}", self.run_update(target, "--apply"))
        self.assertEqual(primary.read_bytes(), project_rules)
        self.assertEqual(companion.read_bytes(), (fresh / install.INSTRUCTIONS).read_bytes())
        self.assert_intake_available(target, companion)

        self.assertIn(f"already-current: {install.COMPANION.as_posix()}",
                      self.run_update(target, "--apply"))
        self.assertEqual(primary.read_bytes(), project_rules)
        self.assertEqual(companion.read_bytes(), (fresh / install.INSTRUCTIONS).read_bytes())
