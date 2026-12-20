"""Verify the Coordinator handoff at the installer entry point."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import install


ROOT = Path(__file__).resolve().parents[1]


class OnboardingTests(unittest.TestCase):
    def test_successful_setup_prints_actionable_handoff(self):
        with TemporaryDirectory() as directory:
            target = Path(directory).resolve()
            result = subprocess.run(
                [sys.executable, "-B", str(ROOT / "install.py"), str(target), "--setup"],
                check=True, capture_output=True, encoding="utf-8", timeout=45,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            )
            self.assertTrue((target / install.PROJECT_KIT / "state.json").is_file())
            self.assertTrue((target / install.PREFERENCES_SCRIPT).is_file())
            self.assertFalse((target / install.PROJECT_KIT / "preferences.json").exists())
            self.assertFalse((target / install.PROJECT_KIT / "graph").exists())
            setup = target / install.PROJECT_KIT / "plugin/skills/delivery-kit-setup/SKILL.md"
            for skill in (Path("skills/optimization-coordinator/SKILL.md"),
                          Path("skills/slice-operations/references/close.md")):
                canonical = (ROOT / ".agents" / skill).read_bytes()
                self.assertEqual((target / ".agents" / skill).read_bytes(), canonical)
                self.assertEqual((target / install.PROJECT_KIT / "plugin" / skill).read_bytes(), canonical)
            for instructions in (result.stdout, setup.read_text(encoding="utf-8")):
                policy = " ".join(instructions.split())
                self.assertIn("Use one Coordinator chat for the project.", policy)
                self.assertIn("Only with orchestration enabled, the Coordinator delegates directly "
                              "to specialist subagents on demand.", policy)
                self.assertIn("Use temporary subagents for bounded tasks.", policy)
                self.assertNotIn("verified roster refresh", policy)
                self.assertNotIn("Keep the existing Coordinator and department ownership", policy)
                self.assertIn("May QA merge eligible PRs after required checks pass? No (default) or Yes.", policy)
                self.assertIn("Use --qa-merge on only with GitHub on and an explicit Yes from the owner.", policy)
                self.assertIn("Missing qa_merge means off.", policy)
                self.assertIn("Never auto-merge without both github and qa_merge on.", policy)
                for rule in ("context-efficiency", "slice-planning", "pause-resume", "PM never tests",
                             "Reuse verified coverage", "optimization dormant"):
                    self.assertIn(rule, policy)
                self.assertNotIn("QA sends Main and DevOps", policy)

        self.assertIn("Start the Coordinator chat title with the star symbol (\u2b50)", result.stdout)
        self.assertIn("Codex should continue with the handoff below in the same chat", result.stdout)
        self.assertIn("If you ran setup from a shell, paste the handoff", result.stdout)
        self.assertIn("ask for them together", result.stdout)
        self.assertIn("GraphRAG (local, existing, or defer)", result.stdout)
        self.assertIn("python .delivery-kit/runtime/preferences.py --root TARGET --tracker markdown "
                      "--github off --dashboard off --mcp on --graphrag defer --qa-merge off", result.stdout)
        self.assertIn("preferences.py --root TARGET --show", result.stdout)
        self.assertIn("--reconfigure and the revised choices", result.stdout)
        self.assertIn("Would you like to set up Microsoft GraphRAG now?", result.stdout)
        self.assertIn("04-GraphRAG-and-MCP.md", result.stdout)
        self.assertIn("local provider option", result.stdout)
        self.assertIn("before running setup", result.stdout)
        self.assertIn("Project data sharing and spending each require my explicit approval.", result.stdout)
        self.assertIn("Record GraphRAG as deferred", result.stdout)
        self.assertIn("Record it as verified", result.stdout)
        self.assertIn("only after an approved index and sample query both succeed", result.stdout)

    def test_no_mcp_skips_existing_configuration_and_uses_off_in_handoff(self):
        with TemporaryDirectory() as directory:
            target = Path(directory).resolve()
            config = target / install.PROJECT_CONFIG
            config.parent.mkdir()
            original = b'[mcp_servers.teamstaq]\ncommand = "other"\n'
            config.write_bytes(original)
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(install.main([str(target), "--setup", "--no-mcp"]), 0)
            self.assertEqual(config.read_bytes(), original)
            self.assertTrue((target / install.PROJECT_MARKETPLACE).is_file())
            self.assertIn("--mcp off --graphrag defer --qa-merge off", output.getvalue())
            self.assertNotIn("restart Codex", output.getvalue())

    def test_no_mcp_leaves_absent_config_absent(self):
        with TemporaryDirectory() as directory, redirect_stdout(StringIO()):
            target = Path(directory).resolve()
            self.assertEqual(install.main([str(target), "--setup", "--no-mcp"]), 0)
            self.assertFalse((target / install.PROJECT_CONFIG).exists())

    def test_no_mcp_requires_setup(self):
        for flags in ([], ["--from-public", "--commit", "a" * 40, "--archive-sha256", "b" * 64]):
            with self.subTest(flags=flags), redirect_stderr(StringIO()) as errors:
                with self.assertRaises(SystemExit) as exit_info:
                    install.main(["TARGET", "--no-mcp", *flags])
                self.assertEqual(exit_info.exception.code, 2)
                self.assertIn("--no-mcp requires --setup", errors.getvalue())

    def test_setup_initializes_only_the_local_runtime(self):
        with TemporaryDirectory() as directory, redirect_stdout(StringIO()):
            target = Path(directory).resolve()
            with patch.object(install, "urlopen", side_effect=AssertionError("Unexpected network")):
                with patch.object(install.subprocess, "run", wraps=subprocess.run) as child:
                    self.assertEqual(install.main([str(target), "--setup"]), 0)
            self.assertEqual([call.args[0][-1] for call in child.call_args_list], ["init", "doctor"])

    def test_setup_handoff_works_on_ascii_stdout(self):
        with TemporaryDirectory() as directory:
            target = Path(directory).resolve()
            result = subprocess.run(
                [sys.executable, "-B", str(ROOT / "install.py"), str(target), "--setup"],
                check=True, capture_output=True, encoding="ascii", timeout=45,
                env={**os.environ, "PYTHONIOENCODING": "ascii"},
            )
        self.assertIn("star symbol (U+2B50 WHITE MEDIUM STAR)", result.stdout)
        self.assertIn("Would you like to set up Microsoft GraphRAG now?", result.stdout)

    def test_preview_and_basic_install_do_not_start_onboarding(self):
        with TemporaryDirectory() as directory:
            target = Path(directory).resolve()
            for flags in (["--setup", "--dry-run"], []):
                with self.subTest(flags=flags), redirect_stdout(StringIO()) as output:
                    self.assertEqual(install.main([str(target), *flags]), 0)
                    self.assertNotIn("Microsoft GraphRAG now?", output.getvalue())
                    self.assertFalse((target / install.PROJECT_KIT).exists())
            self.assertTrue((target / install.INSTRUCTIONS).is_file())

    def test_failed_setup_does_not_offer_handoff(self):
        with TemporaryDirectory() as directory:
            target = Path(directory).resolve()
            config = target / install.PROJECT_CONFIG
            config.parent.mkdir()
            config.write_text('[mcp_servers.teamstaq]\ncommand = "other"\n', encoding="utf-8")
            with redirect_stdout(StringIO()) as output, redirect_stderr(StringIO()) as errors:
                self.assertEqual(install.main([str(target), "--setup"]), 1)
            self.assertIn("Installation stopped", errors.getvalue())
            self.assertNotIn("Microsoft GraphRAG now?", output.getvalue())
            self.assertFalse((target / install.PROJECT_KIT).exists())
