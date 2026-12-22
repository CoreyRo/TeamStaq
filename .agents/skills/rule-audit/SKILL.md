---
name: rule-audit
description: Audit changes to a standing rule across canonical procedures and generated projects.
---

# Rule audit

1. Trace the changed instruction and its former wording through rules, skills, references, templates, setup prompts, installer manifests, runtime defaults, upgrade paths and tests. Assign one procedural owner. Preserve project overrides and stricter gates.
2. Edit authoritative sources first. For a local project audit, inspect effective instructions, preview applicable reconciliation and verify authorized local changes. For a canonical kit release or installer change, run `python -B scripts/package_plugin.py` then `python -B scripts/package_plugin.py --check`. Verify skill discovery, links and rendered instructions. Search again for obsolete behavior including alternate phrasing.
3. For kit changes affecting installation or updates, compare a disposable fresh project and a trusted previous release upgraded by preview and apply. Check repeat preview, preserved preferences, companion instructions, local conflict refusal and rollback. Exercise the changed decision and its negative case. Record coverage, remaining gaps and measured context changes separately from inferred savings.
