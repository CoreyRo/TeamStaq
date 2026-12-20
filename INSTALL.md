# Install TeamStaq

Use the [one-paste Codex request](README.md#start-with-codex) from the root of the project you want to set up, or follow the Python steps below. The project directory must already exist. Core setup uses Python 3.10 or newer and public repository access. It requires no external tracker or model-provider account.

For the one-paste flow, the Coordinator identifies the open project's root and reads its instructions, makes a temporary clone of the public TeamStaq repository, reviews `install.py`, asks for the choices below in one prompt, and runs the Python setup command against the actual target. Preserve existing files and configuration, report any setup conflict before proceeding, and summarize added files and configuration with the `doctor` result.

## Establish the Coordinator chat

Ask **“Install TeamStaq”** with the setup skill available in the target project. Check project records and host access before assigning a chat. Reuse the verified primary Coordinator. If a recorded chat is inaccessible, preserve its identity and report the gap. Only designate the current chat when no prior Coordinator exists. Send new work requests there so the Coordinator can capture scope, agree on acceptance evidence, and track delivery under your project's rules.

At initialization and resume, follow the [project administration skill](.agents/skills/project-administration/SKILL.md) to ensure exactly one leading ⭐ on the primary Coordinator chat's title. With orchestration enabled, the Coordinator assigns specialists directly as work becomes ready. Setup needs only the primary chat. Keep worker titles unchanged. If the supported title update is unavailable, follow the skill's manual alternative.

Once installed, register each substantive assignment before execution, including research and documentation: `python -B .delivery-kit/runtime/kit.py intake KIND [--card ID --verified]`, where KIND is `research`, `docs`, `mechanical`, `code`, `design`, `review` or `admin`. This is an explicit CLI step, not automatic interception of chat. See [assignment workflow](WORKFLOW.md#register-each-assignment). If the installed runtime lacks this command, use the [TeamStaq update procedure](#update-teamstaq) before relying on intake.

## Choose project knowledge setup

Before running setup, the Coordinator asks for the workflow mode, any Custom features and all six integration choices in one prompt and waits for your reply. You can accept the defaults or override individual choices.

| Setting | Choices | Default |
| --- | --- | --- |
| Workflow mode | `full-studio`, `orchestrator` or `custom` | `full-studio` |
| Tracker | `markdown` (project-local cards) or `linear` | `markdown` |
| GitHub integration | `on` or `off` | `off` |
| Local dashboard | `on` or `off` | `off` |
| Local search via MCP | `on` or `off` | `on` |
| Microsoft GraphRAG | `local`, `existing`, or `defer` | `defer` |
| Allow QA to squash-merge approved slice PRs? | Yes (`on`) or No (`off`) | No (`off`) |

Set `qa_merge` to `on` with `--qa-merge on` only after you explicitly answer Yes and enable GitHub. QA must verify the reviewed head, sign off, satisfy required checks and repository protections, and honor any holds or personal approval requirements before merging. Older projects without `qa_merge` default to `off`.

For example, reply “Use the defaults, but turn MCP off.” Choosing an integration records intent. Remote access requires separate authorization for the account and scope. Installation does not authorize costs or credentials. The Coordinator skips disabled integrations and offers the dashboard only when enabled.

- **`local`** sets up graph search on your machine. Review and approve a file allowlist, then configure compatible private local chat and embedding endpoints. Validate the approved index and run a test query. [Guided local setup](KNOWLEDGE.md#guided-local-graphrag-setup)
- **`existing`** uses an approved backend. Confirm its operator, exact project and corpus, authorized access, and where the queries and documents will go. Use its supported client to verify a scoped test query against an approved source. [Existing backend validation](KNOWLEDGE.md#connect-an-approved-existing-backend)
- **`defer`** skips graph setup. The standard [SQLite context subsystem](CONTEXT.md), local literal search for explicitly indexed files and read-only MCP tools (when enabled) work without GraphRAG.

## Workflow modes

[Compare features](README.md#choose-how-much-of-the-workflow-to-hand-over). New projects default to Full Studio. Profiles without a mode keep the same behavior. Choose a mode alongside the existing six settings. Tracker selection stays dormant without Kanban. Leave QA merge off unless QA and release are both managed and separately authorized.

After installation, run **one** command in the project root. The examples use local Markdown, no remote integrations and deferred GraphRAG. Match your saved integration choices. To change mode, add `--reconfigure` and supply the resulting settings, then verify with `--show`.

```sh
# Full Studio
python .delivery-kit/runtime/preferences.py --root . --mode full-studio --tracker markdown --github off --dashboard off --mcp off --graphrag defer --qa-merge off
# Orchestrator
python .delivery-kit/runtime/preferences.py --root . --mode orchestrator --tracker markdown --github off --dashboard off --mcp off --graphrag defer --qa-merge off
# Custom with development and QA, owner-managed board and PRs
python .delivery-kit/runtime/preferences.py --root . --mode custom --features orchestration,smoke,qa,knowledge,context --tracker markdown --github off --dashboard off --mcp off --graphrag defer --qa-merge off
python .delivery-kit/runtime/preferences.py --root . --show
```

Custom accepts a comma-separated list or `none`. Omitted responsibilities stay with you.

| Feature | TeamStaq responsibility |
| --- | --- |
| `planning` | Break goals into milestones and slices |
| `pm` | Coordinate intake and status updates without testing |
| `kanban` | Maintain the selected board |
| `orchestration` | Assign temporary subagents directly from the Coordinator chat and manage ownership |
| `smoke` | Run focused developer checks |
| `qa` | Independently verify uncovered cases and coordinate regression |
| `release` | Prepare milestone builds, PRs and release records |
| `knowledge` | Maintain and query project knowledge |
| `context` | Retrieve targeted instructions for each role |

Before changing a live project, reconcile open assignments and hand any newly disabled responsibility to the owner. Preserve boards, evidence and explicit holds. Mandatory project rules and approval gates always apply. A mode change alone never authorizes an integration or a release.

## Run the Python installer

Get a local clone of the public repository outside the project you are setting up and review its installer. Replace `TARGET` with the path to the existing project directory.

```sh
git clone https://github.com/CoreyRo/TeamStaq.git
cd TeamStaq
python install.py "TARGET" --setup
```

The setup command installs runtime files, templates, project instructions, and the [core and optional skills](WORKFLOW.md#operating-skills). The optional `optimization-coordinator` skill stays dormant until you explicitly activate it. Setup and onboarding instructions are provided separately. It initializes local state in `.delivery-kit/` and checks it with `doctor`. Operational context initialization uses SQLite FTS5 and the project's installed rules and skills. Additional knowledge sources require a reviewed selection. [Semantic retrieval](VECTORS.md) requires optional local packages and a separately approved model directory. Core setup installs no model and requires no cloud provider. For MCP off, run `python install.py "TARGET" --setup --no-mcp` to skip TeamStaq MCP configuration. Existing project guidance and configuration are preserved. If setup reports a conflict, review it before retrying.

After setup, run the preferences command from the target project's root. Replace `TARGET` with that project's path and substitute your choices for the defaults shown here.

Initial setup records local discovery categories. Preview a fresh scan with `python -B .delivery-kit/runtime/kit.py adopt` from the target root. Check the scenario, signals and any truncation against the project. Repeat with `--apply` only to update approved categories in the local worktree profile. Discovery grants no authority to index, transmit, migrate or start work.

```sh
python .delivery-kit/runtime/preferences.py --root "TARGET" --tracker markdown --github off --dashboard off --mcp on --graphrag defer --qa-merge off
```

The command saves the selected preferences in `.delivery-kit/preferences.json`. With Kanban enabled, Markdown creates `TEAMSTAQ-CARDS.md` at the project root. With Kanban enabled, use [Markdown Kanban](.agents/skills/markdown-kanban/SKILL.md) to manage those cards. Linear becomes the tracker once access to the approved project is verified. [Integration guide](INTEGRATIONS.md)

When resuming work, the Coordinator and skills read the saved preferences before using integrations. Run `python .delivery-kit/runtime/preferences.py --root "TARGET" --show` to inspect them. To change them, ask your Coordinator to reconfigure TeamStaq. Review the current choices, run the preferences command with `--reconfigure` and the selected mode, any Custom features and all six updated settings, and apply the corresponding local configuration while preserving unrelated settings. Skip any disabled integration, even if it has an existing configuration. Preserve existing cards and confirm the authoritative tracker after a switch.

The generated `.codex/config.toml` contains absolute interpreter and runtime paths, and the generated project marketplace points into `.delivery-kit/plugin`. The configured MCP tools read only the approved project root and accept no root override from tool arguments. These entries are specific to the target checkout and should not be shared as portable team configuration. For a Git target, keep `.codex/config.toml`, `.agents/plugins/marketplace.json`, and `.delivery-kit/` local with the `.git/info/exclude` file in that target repo when appropriate. The TeamStaq source repo `.agents/plugins/marketplace.json` is a separate tracked team catalog. `.git/info/exclude` only hides untracked files; if these settings are already tracked in a shared project, preserve the portable configuration and leave generated TeamStaq paths out of commits.

Keep `.delivery-kit/` local and ignored by Git. Never commit its state, evidence, or knowledge index.

## Verify MCP in Codex

After installation, upgrade or enabling MCP, the Coordinator must check the connection in the **existing project chat**. Skip this when MCP is off. A listed configuration, CLI search or successful `doctor --probe-mcp` only establishes local readiness.

1. Call TeamStaq’s native `get_index_health` tool in the Coordinator chat. From the project root run `python -B .delivery-kit/runtime/kit.py doctor --chat-id ID` with the returned `connectionId`. Require `chatIdentity` to match. The identifier checks the project path and loaded runtime. It cannot prove where a copied value came from.
2. With context enabled, check for a ready index. With knowledge also enabled, call `search_knowledge` in the same chat for a known approved term and compare the citation with its source. Report stale data separately from connection failures.
3. For a missing tool, unreachable server or mismatched identity, check project trust, the configured launch path and MCP preferences. Try reconnecting if available. If the tools remain missing or stale, tell the user to **save work, fully quit and restart Codex, reopen the same project and Coordinator chat, then say “verify MCP”**. Repeat the live checks. Do not restart automatically or lift holds. If still unavailable, report chat access unverified and use approved local fallback.

## Update TeamStaq

After applying the update, [verify MCP in Codex](#verify-mcp-in-codex) when enabled.

Start in the project's **⭐ Coordinator** chat and ask: **“Update TeamStaq.”** The update must fetch the official [TeamStaq repository](https://github.com/CoreyRo/TeamStaq) and plugin source even if the reported version or revision matches what is installed. Review incoming changes against the local project before applying them. Preserve local edits and configuration, resolve conflicts with the project owner rather than overwriting them, then run the supported setup/health check and summarize what changed and what was verified. A matching version is not a reason to skip fetching or refreshing.

If the installed project does not have `.agents/skills/teamstaq-update/SKILL.md`, use this bootstrap request in the Coordinator chat so it can obtain the official update procedure first:

```text
Fetch and read https://github.com/CoreyRo/TeamStaq/blob/main/.agents/skills/teamstaq-update/SKILL.md, then follow it to update TeamStaq in this project. Fetch the official repository and plugin even if the installed version appears current. Preserve local edits and configuration, resolve conflicts with me before overwriting, and verify the refreshed setup.
```

The update procedure is supplied by the TeamStaq repository. Do not treat the bootstrap request as proof that an update completed; review the reported fetch, preserved local changes, and health-check result.

For a full setup, after the authorized runtime update check the [context index health](RUNTIME.md#operational-context). Synchronize the local installed rules and previously approved sources as needed, preserving the project's context selection, existing preferences, tracker, evidence and execution state. A legacy project can explicitly migrate its existing approved literal Markdown selection with `context migrate`. Review the selection before migration and use `context sync` for the approved complete list when different. Use [the context guide](CONTEXT.md) for source selection, verification and fallback.

## Verify the runtime and open the example

```sh
python -B "PROJECT_ROOT/.delivery-kit/runtime/kit.py" doctor --root "PROJECT_ROOT"
# Only after an explicit fresh --setup --demo installation
python -B "PROJECT_ROOT/.delivery-kit/runtime/kit.py" packet EXPORT-01 --root "PROJECT_ROOT"
python -B "PROJECT_ROOT/.delivery-kit/runtime/kit.py" context get-index-health --root "PROJECT_ROOT"
```

Verify that `doctor` reports `"initialized": true`. Fresh projects start without sample tasks. For a disposable example use `python install.py "TARGET" --setup --demo`. With context enabled verify its health and retrieve a known installed rule or skill. If context is missing or stale, follow the [runtime context commands](RUNTIME.md#operational-context) and read the governing Markdown directly until retrieval works. Repeat setup preserves the existing board. The [runtime guide](RUNTIME.md) covers local cards, worker activity and context retrieval.

## Maintain an existing project

Ask **“Optimize my project”** for a local diagnostic review. Run `doctor`, `optimize` and `metrics show` through `python -B .delivery-kit/runtime/kit.py`. Keep observed counts separate from estimates. Preview policy changes with `policy set --communications concise`, for example. Add `--apply` only for an approved change, then run `policy verify`.

With knowledge and context enabled, for approved legacy sources review `migrate preview SOURCE` and require approval of its digest before `migrate apply SOURCE --approve SHA256`. Follow [project administration](.agents/skills/project-administration/SKILL.md#refresh-active-work) to preserve active ownership and holds. Apply current instructions to new assignments and brief affected workers at safe checkpoints.

Preview `repair`, `rollback` or `uninstall` as needed. Check the affected paths and backups. Repeat only the approved operation with `--apply`. Preserve owner changes and verify the result. See [lifecycle procedures](LIFECYCLE.md).

## Set up with the Codex plugin

To add the plugin to your Codex profile, run these commands.

```sh
codex plugin marketplace add CoreyRo/TeamStaq
codex plugin add teamstaq@teamstaq-marketplace
```

Use the verified Coordinator in the intended project and ask Codex to use the `delivery-kit-setup` skill to set up TeamStaq there. Use the same project-local setup command shown above, and follow the grouped setup choices above. Each project keeps its own local state and MCP configuration. Reopen the session if Codex needs to load the new project configuration.

## Use the Markdown files manually

Copy the kit's [project instructions](AGENTS.md) if your project needs them. If guidance already exists, integrate the relevant parts by hand. For project-local skill discovery, copy the skill folders you need from [.agents/skills](.agents/skills) into the same relative directory in your project. Keep each folder name and `SKILL.md` intact. Review existing files before making changes. Use the [templates](Templates) directly or copy the ones you need, updating relative links if you move the guides.

Open a fresh Codex session at your project root. Use the skill picker or your client's skill listing to look for `slice-operations` and `verification-evidence`. Ask Codex to summarize the project instructions it loaded. Review the project with your client's trust controls if prompted. Existing instructions and `AGENTS.override.md` can change discovery and precedence. [Codex skills guide](https://developers.openai.com/codex/skills/) · [Codex project instructions guide](https://developers.openai.com/codex/guides/agents-md/)

## Existing project instructions

Setup preserves a custom AGENTS.md and puts managed guidance in AGENTS.software-delivery-kit.md. Upgrade compares your files with both the previous release and the incoming release. It stops on edits to managed files. Keep your own preferences in AGENTS.override.md. Hosts that load only the override need a reminder there to follow AGENTS.md and the companion too.

From the project root, use the installed CLI.

```sh
python .delivery-kit/runtime/kit.py instructions audit
python .delivery-kit/runtime/kit.py instructions explain
python .delivery-kit/runtime/kit.py instructions reconcile
# After review and approval
python .delivery-kit/runtime/kit.py instructions reconcile --apply
python .delivery-kit/runtime/kit.py instructions verify --snapshot SAVED_ID
python .delivery-kit/runtime/kit.py instructions restore --snapshot SAVED_ID
python .delivery-kit/runtime/kit.py instructions restore --snapshot SAVED_ID --apply
# Only for approved indexing with context enabled
python .delivery-kit/runtime/kit.py context sync
```

Setup and upgrade preview audit existing files. Verify again after preference changes. Reconcile previews by default. Apply saves a private content-addressed snapshot in .delivery-kit. Use its printed ID for drift checks or recovery. Restore backs up current instructions before replacing saved files. It leaves later additions in place. Review those separately. Keep backups private.

The context compiler resolves complete standalone declarations in this order, AGENTS.override.md, AGENTS.md, then the companion. Examples follow.

```text
TeamStaq report language = English
TeamStaq report format = concise
TeamStaq test command = python -m unittest
```

Only the winning preference reaches get_context and get_rules. Commands are never executed by reconciliation. Conflicting declarations in one file and contradictory standalone github, mcp, dashboard or qa_merge on/off assignments require review. Settings and approvals still govern. Verify exits nonzero on conflict, missing instructions or drift from a supplied snapshot.

Free-form prose stays intact. Check it manually for conflicting instructions, especially inherited administrative procedures. Preserve project design decisions, holds and stricter safety requirements. Ask the owner about unresolved conflicts before affected work. Search results and historical decisions never grant authority.
