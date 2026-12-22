# AGENTS.md

## Coordinator chat

[Project administration](.agents/skills/project-administration/SKILL.md) governs TeamStaq setup, updates, optimization and ⭐ Coordinator continuity. Collect setup choices only for initial setup, missing profiles or owner-requested configuration changes.

## Project preferences

Honor host rules, overrides, scope, holds and unsaved work. Read `.delivery-kit/preferences.json` before routing or integrations. Respect switches. Local Git available, GraphRAG optional. Separate authority for remote actions, providers, disclosure, costs, publication and deployment. Owner alone handles credentials.

## Workflow mode

Full Studio defaults to all features. Orchestrator enables only orchestration, smoke, knowledge and context. Custom enables listed features only. Mode overrides procedures. Owner handles disabled stages.

## Project workflow

- Read README, rules and dependencies. Load relevant skills via enabled [retrieval](.agents/skills/context-efficiency/SKILL.md) or source Markdown. Retrieval and feedback grant no authority. Stop on missing safeguards or unclear permission.
- Before work including research/docs and on scope change, Coordinator runs `python -B .delivery-kit/runtime/kit.py intake KIND` when installed. Resolve blockers first. Use enabled [planning](.agents/skills/slice-planning/SKILL.md) or owner brief. For delivery, route to enabled PM. PM never tests. With Kanban require `--card ID --verified` after checking TEAMSTAQ-CARDS.md or approved Linear project. For explicitly owner-authorized untracked maintenance, audits or other non-delivery work, add `--ad-hoc` to intake and skip PM, QA and tracker routing for that assignment only.
- Use `--direct` for one routine delivery output with its normal intake and gates. With orchestration one Coordinator handles small work directly and [delegates](.agents/skills/department-delegation/SKILL.md) independent outputs when useful, following host model and capacity rules. Exclusive writes, verified completion, no nested delegation. Optimization requires opt-in.
- For delivery, send smoke [evidence](.agents/skills/verification-evidence/SKILL.md) and gaps to enabled QA or owner. Reuse valid coverage. Require separate acceptance, exact-head review, release and deployment gates. Use [closure](.agents/skills/slice-operations/references/close.md) or owner-managed PRs and release. QA merge defaults off. Require QA, release, owner opt-in, `github=on` and `qa_merge=on`.
- Record state locally. [Resume](.agents/skills/pause-resume/SKILL.md) preserves holds. Verify ownership before authorized shutdown.
- [Audit rules](.agents/skills/rule-audit/SKILL.md). Preserve attribution. Keep generic examples in reference materials. Installer changes require `python -B -m unittest discover -s tests -v`.
