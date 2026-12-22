"""Mode boundaries shared by writable CLI queries and read-only MCP calls."""
import json
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/software-delivery-kit/runtime"))

import context
import context_store
import kit
import preferences
import storage


class ModeContextTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.directory = self.root / ".delivery-kit"
        self.directory.mkdir()
        (self.directory / "state.json").write_text(json.dumps(storage.empty_state()))
        sources = {
            "AGENTS.md": "Owner approval required. Preserve holds.",
            "policy.md": "---\nid: policy\ntype: rule\nmandatory: true\n"
                         "requires: [slice-planning, contract]\n---\nAlways check the contract.",
            "contract.md": "---\nid: contract\n---\nOwner contract.",
            "notes.md": "Optional orange details.",
            context.compiler.CLOSE: "Orange legacy closure.",
        }
        sources[".agents/skills/project-knowledge/SKILL.md"] = "Find source decisions."
        for name in ("context-efficiency", "department-delegation", "verification-evidence",
                     "slice-operations", "slice-planning", "board-reconciliation"):
            sources[f".agents/skills/{name}/SKILL.md"] = f"Orange legacy {name}."
        for name, body in sources.items():
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body, encoding="utf8")
            if name.startswith(".agents/"):
                mirror = self.directory / "plugin" / Path(*Path(name).parts[1:])
                mirror.parent.mkdir(parents=True, exist_ok=True)
                mirror.write_text(body, encoding="utf8")
        with closing(context_store.connect(self.root)) as db:
            context.refresh(db, self.root, list(sources))
        self.args = {"role": "developer", "operation": "handoff", "task": "orange", "budget": 3000}

    def configure(self, mode, **extras):
        choices = {key: options[0] for key, options in preferences.CHOICES.items()}
        (self.directory / "preferences.json").write_text(json.dumps(dict(choices, mode=mode, **extras)))

    def test_intake_and_research_load_only_enabled_procedures(self):
        for operation, skill in (("assignment_intake", "department-delegation"),
                                 ("research", "project-knowledge"), ("docs", "project-knowledge")):
            args = dict(self.args, operation=operation)
            self.configure("orchestrator")
            self.assertIn(skill, context.query(self.root, "get_context", args, readonly=False)["mandatoryIds"])
            self.configure("custom", features=["context"])
            self.assertNotIn(skill, context.query(self.root, "get_context", args, readonly=False)["mandatoryIds"])

    def test_ad_hoc_context_keeps_project_rules_and_omits_delivery_routes(self):
        self.configure("full-studio")
        (self.directory / "policy.json").write_text(json.dumps({"regression": "milestone", "evidence": "fresh"}))
        args = dict(self.args, role="coordinator", operation="ad-hoc", task="verify documentation")
        result = context.query(self.root, "get_context", args, readonly=False)
        self.assertIn("runtime:ad-hoc", result["mandatoryIds"])
        self.assertIn("contract", result["mandatoryIds"])
        self.assertNotIn("slice-planning", result["mandatoryIds"])
        self.assertIn("Coordinator may execute directly", str(result))
        self.assertIn("Owner approval required", str(result))
        self.assertNotIn("Run remaining full regression", str(result))
        self.assertNotIn("Require current-target evidence", str(result))
        rules = context.query(self.root, "get_rules", {"role": "coordinator", "operation": "ad-hoc"})
        self.assertIn("runtime:ad-hoc", rules["mandatoryIds"])
        with self.assertRaisesRegex(ValueError, "tracked scope"):
            context.query(self.root, "get_context", dict(args, scope="COR-1"))
        target = self.root / ".agents/skills/verification-evidence/SKILL.md"
        target.write_text("Owner requires additional approval.", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "reconcile local edits"):
            context.query(self.root, "get_context", args, readonly=False)

    def test_mode_change_invalidates_cache_for_mcp(self):
        original = context.query(self.root, "get_context", self.args, readonly=False)
        self.assertIn("slice-planning", original["mandatoryIds"])
        self.configure("orchestrator")
        args = self.args
        result = kit._tool_call(self.root, {"name": "get_context", "arguments": args})
        self.assertFalse(result["cacheHit"])
        self.assertIn("contract", result["mandatoryIds"])
        self.assertNotIn("slice-planning", result["mandatoryIds"])
        self.assertNotIn("legacy", str(result))
        self.assertIn("Developers smoke-test", str(result))
        self.assertIn("Owner approval required", str(result))
        context.query(self.root, "get_context", args, readonly=False)
        self.assertTrue(context.query(self.root, "get_context", args)["cacheHit"])

    def test_modified_procedure_cannot_be_silently_replaced(self):
        self.configure("orchestrator")
        context.query(self.root, "get_context", self.args, readonly=False)
        target = self.root / ".agents/skills/department-delegation/SKILL.md"
        target.write_text("Owner requires additional approval.", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "reconcile local edits"):
            context.query(self.root, "get_context", self.args, readonly=False)

    def test_direct_task_includes_live_scope_smoke_and_holds(self):
        self.configure("orchestrator")
        task = {"id": "T1", "title": "Export", "acceptance": "Valid CSV",
                "smoke": {"result": "pass", "evidence": "report", "at": "today"}}
        state = dict(storage.empty_state(), tasks={"T1": task},
                     coordination={"checkpoints": {"T1": {"holds": ["wait"]}}})
        (self.directory / "state.json").write_text(json.dumps(state))
        result = context.query(self.root, "get_context", dict(self.args, scope="T1"))
        self.assertEqual(result["live"]["task"]["acceptance"], task["acceptance"])
        self.assertEqual(result["live"]["evidence"]["smoke"], task["smoke"])
        self.assertEqual(result["live"]["checkpoint"]["holds"], ["wait"])

    def test_rules_skills_dependencies_and_search_share_filters(self):
        self.configure("orchestrator")
        rules = context.query(self.root, "get_rules", {"role": "developer", "operation": "closure"})
        self.assertNotIn("board-reconciliation", rules["mandatoryIds"])
        self.assertNotIn("legacy", str(rules))
        deps = context.query(self.root, "get_dependencies", {"id": "policy"})
        self.assertEqual(["contract"], deps["requires"])
        for name, key in (("get_skill", "skill_id"), ("get_dependencies", "id")):
            with self.assertRaises(ValueError):
                context.query(self.root, name, {key: "slice-planning"})
        skill = context.query(self.root, "get_skill", {"skill_id": "verification-evidence"})
        self.assertIn("Hand evidence to the owner", str(skill))
        hits = context.query(self.root, "search_knowledge", {"query": "orange"})
        self.assertIn("notes.md", str(hits))
        self.assertNotIn("legacy", str(hits))
        self.assertNotIn("slice-planning", str(hits))

    def test_disabled_optional_search_keeps_mandatory_dependencies(self):
        for feature in ("knowledge", "context"):
            self.configure("custom", features=[feature])
            with patch.object(context_store, "search", side_effect=AssertionError):
                result = context.query(self.root, "get_context", self.args, model_dir="unavailable")
                with self.assertRaises(ValueError):
                    context.query(self.root, "search_knowledge", {"query": "orange"})
            self.assertIn("contract", result["mandatoryIds"])
            self.assertNotIn("notes.md", str(result))
            self.assertNotIn("department-delegation", result["mandatoryIds"])
            self.assertNotIn("Developers smoke-test", str(result))
