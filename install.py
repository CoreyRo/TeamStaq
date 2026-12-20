"""Copy the kit's project instructions and Codex skills into an existing directory."""

import argparse
import hashlib
from io import BytesIO
import json
import os
import re
import runpy
from types import SimpleNamespace
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile
from pathlib import Path
import stat
import sys


NEW_SKILLS = ("markdown-kanban", "optimization-coordinator", "teamstaq-update")
WORKFLOW_SKILLS = (
    "context-efficiency", "slice-planning", "feedback-intake", "board-reconciliation",
    "pause-resume", "dev-shutdown", "rule-audit",
)
OPTIONAL_SKILLS = (
    "visual-qa", "ui-consistency", "accessibility", "performance-budget",
    "build-delivery", "installer-verification", "data-migration", "asset-provenance",
)
SKILLS = (
    *WORKFLOW_SKILLS, *OPTIONAL_SKILLS,
    "department-delegation",
    "markdown-kanban",
    "normal-work",
    "optimization-coordinator",
    "project-administration",
    "project-knowledge",
    "slice-operations",
    "teamstaq-update",
    "swarm",
    "verification-evidence",
)
INSTRUCTIONS = Path("AGENTS.md")
COMPANION = Path("AGENTS.software-delivery-kit.md")
CLOSE_REFERENCE = Path("skills/slice-operations/references/close.md")
SKILL_FILES = (
    *(Path(".agents", "skills", name, "SKILL.md") for name in SKILLS),
    Path(".agents") / CLOSE_REFERENCE,
)
ALLOWLIST = (INSTRUCTIONS, *SKILL_FILES)
TEMPLATE_FILES = tuple(
    Path("Templates", f"{name}.md")
    for name in ("AGENTS", "Evidence", "Product-Brief", "Pull-Request", "Retrospective", "Slice")
)


class InstallError(Exception):
    """The source or destination failed an installation check."""


def inspect_path(path, *, directory):
    """Check each component without following links."""
    if ".." in path.parts:
        raise InstallError(f"Use a path without parent traversal: {path}")
    components = (*reversed(path.parents), path)
    for component in components:
        try:
            info = component.lstat()
        except FileNotFoundError:
            return False
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise InstallError(f"Link or reparse point: {component}")
        if component != path or directory:
            if not stat.S_ISDIR(info.st_mode):
                raise InstallError(f"Expected a directory: {component}")
        elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise InstallError(f"Expected a regular file with one link: {component}")
    return True


def _plan_install(source, target, files):
    if not inspect_path(target, directory=True):
        raise InstallError(f"Target directory must already exist: {target}")

    plan = []
    destinations = {path: path for path in ALLOWLIST} if files is None else files
    for relative, original_path in destinations.items():
        original = source / original_path
        if not inspect_path(original, directory=False):
            raise InstallError(f"Missing kit file: {original}")
        contents = original.read_bytes()
        destination = target / relative
        if relative == INSTRUCTIONS and inspect_path(destination, directory=False):
            if destination.read_bytes() != contents:
                print(f"Preserve {INSTRUCTIONS}; review {COMPANION} for manual integration.")
                destination = target / COMPANION

        exists = inspect_path(destination, directory=False)
        if exists and destination.read_bytes() != contents:
            raise InstallError(f"Existing file differs: {destination}")
        plan.append((destination, contents, exists))

    return plan


def install(source, target, *, dry_run, files=None):
    for destination, contents, exists in _plan_install(source, target, files):
        relative = destination.relative_to(target)
        if exists:
            print(f"Already present: {relative}")
        elif dry_run:
            print(f"Would create: {relative}")
        else:
            # Recheck before creating directories and files. Exclusive creation
            # also prevents replacing a file that appeared since preflight.
            if inspect_path(destination, directory=False):
                raise InstallError(f"Destination appeared during installation: {destination}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            if inspect_path(destination, directory=False):
                raise InstallError(f"Destination appeared during installation: {destination}")
            with destination.open("xb") as output:
                output.write(contents)
            print(f"Created: {relative}")


DELIVERY_MODULES = ("context_decisions", "context_delta")
LIFECYCLE_MODULES = ("lifecycle", "adoption", "continuity", "migration", "policy", "diagnostics")
RUNTIME = (*LIFECYCLE_MODULES, *DELIVERY_MODULES, "instructions", "build_cache", "context", "context_store", "context_compiler", "context_vectors", "coordination", "dashboard", "evidence", "handoff", "integrations", "kit", "knowledge", "preferences",
           "storage", "workflow")
PROJECT_KIT = Path(".delivery-kit")
PREFERENCES_SCRIPT = PROJECT_KIT / "runtime" / "preferences.py"
PROJECT_MARKETPLACE = Path(".agents", "plugins", "marketplace.json")
PROJECT_CONFIG = Path(".codex", "config.toml")
CHECKSUM = re.compile(r"[a-f0-9]{64}")
COMMIT = re.compile(r"[a-f0-9]{40}")
ARCHIVE_LIMIT = 20 * 1024 * 1024
FILE_LIMIT = 1024 * 1024
ONBOARDING_HANDOFF = """
Start the Coordinator chat title with the star symbol ({star}), followed by
" Coordinator". Codex should continue with the handoff below in the same chat
right after setup. If you ran setup from a shell, paste the handoff into that chat.

Review the adoption profile. Use one Coordinator chat for the project. Reuse the
verified Coordinator and preserve active assignments, holds and local records.
Ignore retired routing records. Only with orchestration enabled,
the Coordinator delegates directly to specialist subagents on demand.
Use temporary subagents for bounded tasks. No separate chats or registration are required.
Use the confirmed setup
preferences. If they're missing, ask for them together and include this question.
Would you like to set up Microsoft GraphRAG now?
{preferences}
If I choose local or existing GraphRAG, review the TeamStaq GraphRAG guide and
Microsoft GraphRAG docs with me, including a local provider option. Confirm the
approved corpus, provider, data handling and potential costs before running setup.
Skip disabled integrations. Project data sharing and spending each require my explicit approval.
Collect credentials only through a separately approved flow.
Record GraphRAG as deferred in the project checkpoint if I decline, later
confirmation is pending, or verification is incomplete. Record it as verified
only after an approved index and sample query both succeed. Include the evidence.

Follow the installed AGENTS.md and any TeamStaq companion within project overrides.
Apply them in this chat now. Before substantive work run kit.py intake and resolve blockers.
Load context-efficiency only with context, slice-planning only with planning and
pause-resume for interrupted work. Keep mutable context in approved local state.
Apply only enabled procedures. Leave disabled responsibilities to the owner. Honor holds. PM never tests. Reuse verified coverage and preserve mandatory gates.
Leave optimization dormant until explicitly activated by the owner.

Check local context with the installed kit.py context get-index-health command.
If the index is unavailable, follow the authoritative Markdown directly.

TeamStaq GraphRAG guide:
https://github.com/CoreyRo/TeamStaq/blob/main/04-GraphRAG-and-MCP.md
"""
PREFERENCES_HANDOFF = """
{mode_policy}
Choose a tracker (markdown or linear), GitHub (on or off), dashboard (on or off),
project MCP (on or off), and GraphRAG (local, existing, or defer). Ask together with them:
May QA merge eligible PRs after required checks pass? No (default) or Yes.
{merge_policy}
On resume, honor saved choices. Missing qa_merge means off. Never auto-merge
without both github and qa_merge on. Preserve required reviews and release gates.
The default selections are shown in the command below. After I confirm the selections, run it from the
project root with TARGET replaced by the approved root and the selected values.
Choose MCP before installation and use --setup --no-mcp for a fresh install
with MCP off. Saving preferences controls subsequent use of integrations.

python .delivery-kit/runtime/preferences.py --root TARGET --tracker markdown --github off --dashboard off --mcp {mcp} --graphrag defer{merge_option}{mode_option}

The command records the choices locally in .delivery-kit/preferences.json and
creates TEAMSTAQ-CARDS.md only for enabled Markdown Kanban. To resume, read saved choices with
`python .delivery-kit/runtime/preferences.py --root TARGET --show`. On request,
rerun the setup preferences command with --reconfigure and the revised choices.
"""


CLOSE_COPIES = (Path(".agents") / CLOSE_REFERENCE, PROJECT_KIT / "plugin" / CLOSE_REFERENCE)


def _workflow_paths():
    for name in (*WORKFLOW_SKILLS, *OPTIONAL_SKILLS):
        for root in (Path(".agents"), PROJECT_KIT / "plugin"):
            yield root / "skills" / name / "SKILL.md"
    for name in (*DELIVERY_MODULES, "coordination", "context", "context_store", "context_compiler", "context_vectors"):
        yield PROJECT_KIT / "runtime" / f"{name}.py"


def _validate_workflow(payload):
    # Older releases have none of this group. Never silently drop a partial upgrade.
    modules = {PROJECT_KIT / "runtime" / f"{name}.py" for name in LIFECYCLE_MODULES}
    kit = payload.get(PROJECT_KIT / "runtime/kit.py", b"")
    if (modules.intersection(payload) or b"import lifecycle" in kit or b"import adoption" in kit) and modules - payload.keys():
        raise InstallError("Incomplete lifecycle payload")
    if b"import instructions" in kit and PROJECT_KIT / "runtime/instructions.py" not in payload:
        raise InstallError("Missing instructions.py")
    expected = set(_workflow_paths())
    additions = {PROJECT_KIT / "runtime" / f"{name}.py" for name in DELIVERY_MODULES}
    runtime = payload.get(PROJECT_KIT / "runtime/context.py", b"")
    if b"import instructions" in runtime:
        expected.add(PROJECT_KIT / "runtime/instructions.py")
    if not additions.intersection(payload) and not any(name.encode() in runtime for name in DELIVERY_MODULES):
        expected -= additions
    if (expected.intersection(payload) or b"context-efficiency" in payload.get(INSTRUCTIONS, b"")
            or b'"coordination"' in payload.get(PROJECT_KIT / "runtime/kit.py", b"")):
        missing = expected.difference(payload)
        if missing:
            raise InstallError(f"Incomplete workflow payload: {min(missing)}")


def _validate_close_reference(payload):
    # Releases before the closure guide shipped neither copy and linked neither.
    if all(path in payload for path in CLOSE_COPIES):
        return
    for path in CLOSE_COPIES:
        skill = payload.get(path.parents[1] / "SKILL.md")
        if path in payload or skill is None or b"references/close.md" in skill:
            raise InstallError("Incomplete slice-operations references/close.md payload.")


def _archive_files(archive, commit):
    prefix = f"TeamStaq-{commit}/"
    names = archive.namelist()
    if len(names) != len(set(names)):
        raise InstallError("Duplicate entry in the published archive.")
    for name in names:
        parts = name.rstrip("/").split("/")
        if not name.startswith(prefix) or any(part in ("", ".", "..") for part in parts) or "\\" in name:
            raise InstallError("Unexpected path in the published archive.")

    roots = [
        Path(path) for path in ("plugins/teamstaq", "plugins/software-delivery-kit")
        if prefix + path + "/.codex-plugin/plugin.json" in names
    ]
    if len(roots) != 1:
        raise InstallError("Expected one TeamStaq plugin in the archive.")
    sources = _source_files(roots[0])
    # Older pinned releases omit both copies of each new skill.
    for skill_name in NEW_SKILLS:
        skill = Path("skills", skill_name, "SKILL.md")
        destinations = (Path(".agents") / skill, PROJECT_KIT / "plugin" / skill)
        if all(prefix + sources[path].as_posix() not in names for path in destinations):
            for path in destinations:
                del sources[path]
    if prefix + sources[PREFERENCES_SCRIPT].as_posix() not in names:
        del sources[PREFERENCES_SCRIPT]
    optional = {PROJECT_KIT / "runtime" / f"{name}.py" for name in (*LIFECYCLE_MODULES, "instructions")}
    for path in optional:
        if prefix + sources[path].as_posix() not in names:
            del sources[path]
    payload = {}
    for path, entry in sources.items():
        if (path in CLOSE_COPIES or path in set(_workflow_paths())) and prefix + entry.as_posix() not in names:
            continue
        member = archive.getinfo(prefix + entry.as_posix())
        if member.is_dir() or member.file_size > FILE_LIMIT or stat.S_ISLNK(member.external_attr >> 16):
            raise InstallError(f"Unsupported archive member: {entry}")
        payload[path] = archive.read(member)
    _validate_close_reference(payload)
    _validate_workflow(payload)
    if PREFERENCES_SCRIPT not in payload and b"enabled_features" in payload.get(PROJECT_KIT / "runtime/kit.py", b""):
        raise InstallError("Mode-aware runtime requires preferences.py")
    return payload


def _source_files(plugin):
    sources = {path: path for path in (*ALLOWLIST, *TEMPLATE_FILES)}
    plugin_files = (
        Path(".codex-plugin", "plugin.json"),
        Path("skills", "delivery-kit-setup", "SKILL.md"),
        *(Path(*path.parts[1:]) for path in SKILL_FILES),
        *TEMPLATE_FILES,
    )
    sources.update({PROJECT_KIT / "plugin" / path: plugin / path for path in plugin_files})
    for module in RUNTIME:
        name = f"{module}.py"
        sources[PROJECT_KIT / "runtime" / name] = plugin / "runtime" / name
    return sources


def _runtime_args(runtime, target, command):
    # Isolated mode ignores PYTHONPATH, the process working directory and user
    # site packages. Explicitly add only the verified runtime's sibling modules.
    launcher = (
        "import runpy, sys; from pathlib import Path; "
        "sys.argv = sys.argv[1:]; sys.path.insert(0, str(Path(sys.argv[0]).parent)); "
        "runpy.run_path(sys.argv[0], run_name='__main__')"
    )
    return ["-I", "-B", "-c", launcher, str(runtime), "--root", str(target), command]


def _marketplace(existing):
    listing = json.loads(existing.decode("utf-8")) if existing else {
        "name": "teamstaq-marketplace",
        "interface": {"displayName": "TeamStaq"},
        "plugins": [],
    }
    if not isinstance(listing, dict) or not isinstance(listing.get("plugins"), list):
        raise InstallError("Project marketplace must contain a plugins list.")
    entry = {
        "name": "teamstaq",
        "source": {"source": "local", "path": "./.delivery-kit/plugin"},
        "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
        "category": "Productivity",
    }
    for plugin in listing["plugins"]:
        if not isinstance(plugin, dict):
            raise InstallError("Invalid plugin in project marketplace.")
        if plugin.get("name") == "teamstaq":
            if plugin == entry:
                return existing
            raise InstallError("A different TeamStaq marketplace entry exists.")
    listing["plugins"].append(entry)
    return (json.dumps(listing, indent=2, ensure_ascii=False) + "\n").encode()


def _mcp_config(existing, target):
    current = existing.decode("utf-8")
    # JSON basic strings and simple string arrays are also valid TOML.
    executable = str(Path(sys.executable).resolve())
    runtime = target / PROJECT_KIT / "runtime" / "kit.py"
    arguments = _runtime_args(runtime, target, "mcp")
    block = (
        "[mcp_servers.teamstaq]\n"
        f"command = {json.dumps(executable, ensure_ascii=False)}\n"
        f"args = {json.dumps(arguments, ensure_ascii=False)}\n"
    )
    if sys.version_info >= (3, 11):
        import tomllib

        parsed = tomllib.loads(current)
        servers = parsed.get("mcp_servers", {})
        if isinstance(servers, dict) and "teamstaq" in servers:
            if servers["teamstaq"] == {"command": executable, "args": arguments}:
                return existing
            raise InstallError("A different TeamStaq MCP server already exists.")
    else:
        # Python 3.10 has no TOML parser in the standard library.
        # Refuse ambiguous existing settings instead of overwriting them.
        for line in current.splitlines():
            if line.count(chr(34) * 3) or line.count(chr(39) * 3):
                raise InstallError("Use Python 3.11 or newer to merge multiline TOML safely.")
        if current.endswith(block):
            return existing
        if "teamstaq" in current.casefold():
            raise InstallError("A different TeamStaq MCP server may already exist.")

    if re.search(r"\bmcp_servers[\"']?\s*=", current):
        raise InstallError("Project MCP configuration uses an inline server table.")
    separator = "" if not current else "\n" if current.endswith("\n") else "\n\n"
    updated = current + separator + block
    if sys.version_info >= (3, 11):
        result = tomllib.loads(updated)
        expected = {"command": executable, "args": arguments}
        if result.get("mcp_servers", {}).get("teamstaq") != expected:
            raise InstallError("Could not add the TeamStaq MCP configuration safely.")
    return updated.encode("utf-8")


def _read_config(path):
    if not inspect_path(path, directory=False):
        return None
    with path.open("rb") as stream:
        data = stream.read(FILE_LIMIT + 1)
    if len(data) > FILE_LIMIT:
        raise InstallError(f"Project configuration exceeds the size limit: {path.name}")
    return data


def _replace_config(path, original, updated):
    if original == updated:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    if _read_config(path) != original:
        raise InstallError(f"Project configuration changed during installation: {path.name}")
    if original is None:
        with path.open("xb") as stream:
            stream.write(updated)
        return
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(updated)
        if _read_config(path) != original:
            raise InstallError(f"Project configuration changed during installation: {path.name}")
        os.chmod(temporary, stat.S_IMODE(path.stat().st_mode))
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def bootstrap(target, *, commit, checksum, dry_run):
    if not inspect_path(target, directory=True):
        raise InstallError("Target directory must already exist.")
    if not COMMIT.fullmatch(commit) or not CHECKSUM.fullmatch(checksum):
        raise InstallError("Supply a full commit SHA and archive SHA-256 from the installation guide.")
    url = f"https://codeload.github.com/CoreyRo/TeamStaq/zip/{commit}"
    with urlopen(url, timeout=30) as response:
        contents = response.read(ARCHIVE_LIMIT + 1)
    if len(contents) > ARCHIVE_LIMIT or hashlib.sha256(contents).hexdigest() != checksum:
        raise InstallError("Published archive checksum mismatch or size limit exceeded.")
    with ZipFile(BytesIO(contents)) as archive:
        payload = _archive_files(archive, commit)

    with TemporaryDirectory(prefix="teamstaq-") as temporary:
        source = Path(temporary).resolve()
        for path, data in payload.items():
            destination = source / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
        runtime = source / PROJECT_KIT / "runtime" / "kit.py"
        _setup(source, target, files={path: path for path in payload}, runtime=runtime, dry_run=dry_run)


def audit_instructions(runtime, target):
    result = subprocess.run([sys.executable, *_runtime_args(runtime, target, "instructions"), "audit"],
                            capture_output=True, timeout=30)
    if result.returncode:
        raise InstallError("Cannot audit project instructions. Check paths and preferences.")
    plan = json.loads(result.stdout)
    print(f"Instruction audit: {len(plan['omitted'])} superseded preferences, {len(plan['review'])} conflicts, "
          f"{len(plan.get('semanticReview', []))} for semantic review. "
          "Run kit.py instructions explain for details.")


def _trusted_module(runtime, name):
    path = runtime.with_name(name + ".py")
    if not inspect_path(path, directory=False):
        raise InstallError(f"Missing trusted module: {name}")
    return SimpleNamespace(**runpy.run_path(str(path)))


def setup_local(source, target, *, dry_run, no_mcp=False, demo=False):
    plugins = [
        path for path in (Path("plugins/teamstaq"), Path("plugins/software-delivery-kit"))
        if inspect_path(source / path / ".codex-plugin" / "plugin.json", directory=False)
    ]
    if len(plugins) != 1:
        raise InstallError("Expected one TeamStaq plugin in the source checkout.")
    plugin = plugins[0]
    _setup(
        source, target, files=_source_files(plugin), runtime=source / plugin / "runtime" / "kit.py",
        dry_run=dry_run, no_mcp=no_mcp, demo=demo,
    )


def _setup(source, target, *, files, runtime, dry_run, no_mcp=False, demo=False):
    if not inspect_path(target, directory=True):
        raise InstallError("Target directory must already exist.")
    marketplace = target / PROJECT_MARKETPLACE
    config = target / PROJECT_CONFIG
    original_marketplace = _read_config(marketplace)
    config_changes = [(marketplace, original_marketplace, _marketplace(original_marketplace))]
    if not no_mcp:
        original_config = _read_config(config)
        config_changes.append((config, original_config, _mcp_config(original_config or b"", target)))
    inspect_path(target / PROJECT_KIT / "state.json", directory=False)
    files_plan = _plan_install(source, target, files)
    modern = PROJECT_KIT / "runtime/lifecycle.py" in files
    if modern:
        profile = _trusted_module(runtime, "adoption").discover(target)
        print(f"Adoption scenario: {profile['scenario']}")
    plan = []
    for destination, data, exists in files_plan:
        relative = destination.relative_to(target)
        plan.append((relative, data if exists else None, data, 0o666 if os.name == "nt" else 0o644))
        if dry_run:
            print(f"{'Already present' if exists else 'Would create'}: {relative}")
    for path, original, updated in config_changes:
        plan.append((path.relative_to(target), original, updated, 0o666 if os.name == "nt" else 0o600))
        if dry_run and original != updated:
            print(f"Would update: {path.relative_to(target)}")

    audit = None

    def initialize():
        nonlocal audit
        executable = str(Path(sys.executable).resolve())
        init = _runtime_args(runtime, target, "init")
        if demo:
            init.append("--demo")
        elif not modern and b"--empty" in runtime.read_bytes():
            init.append("--empty")
        environment = dict(os.environ)
        if modern:
            environment["TEAMSTAQ_SETUP_DISCOVERY"] = json.dumps(profile)
        subprocess.run([executable, *init], check=True, timeout=30, env=environment)
        doctor = subprocess.run(
            [executable, *_runtime_args(runtime, target, "doctor")],
            check=True, capture_output=True, timeout=30,
        )
        report = json.loads(doctor.stdout)
        if "routing" in report and not report["routing"].get("checked"):
            raise InstallError("Installed TeamStaq assignment routing failed verification.")
        if not report.get("initialized"):
            raise InstallError("Installed TeamStaq runtime did not verify initialization.")
        audit = report.get("instructions")

    if modern:
        print(f"Ownership and private backups: {PROJECT_KIT / 'lifecycle'}")
        _trusted_module(runtime, "lifecycle").apply(target, plan, preview=dry_run, verify=initialize)
    elif not dry_run:
        # Historical pinned packages predate lifecycle records.
        install(source, target, dry_run=False, files=files)
        initialize()
        for path, original, updated in config_changes:
            _replace_config(path, original, updated)
    if dry_run:
        print(f"Would initialize and verify: {PROJECT_KIT}")
        return
    if audit:
        print(f"Instruction audit: {audit['omitted']} superseded preferences, {audit['review']} conflicts, "
              f"{audit.get('semanticReview', 0)} for semantic review. "
              "Run kit.py instructions explain for details.")
    if no_mcp:
        print("TeamStaq runtime is ready. Project MCP configuration was skipped.")
    else:
        print("TeamStaq runtime installed. MCP configured, chat access unverified. After saving MCP on, "
              "follow project-administration's live MCP check in the Coordinator chat. Call get_index_health "
              "and compare connectionId using kit.py doctor --chat-id ID. If tools remain missing or stale "
              "after reconnect, fully quit and restart Codex, reopen this same chat and say 'verify MCP'.")
    star = "\u2b50"
    try:
        star.encode(sys.stdout.encoding or "utf-8")
    except UnicodeEncodeError:
        star = "U+2B50 WHITE MEDIUM STAR"
    preferences = "This pinned release predates saved onboarding preferences."
    if PREFERENCES_SCRIPT in files:
        supports_merge = b"qa_merge" in (target / PREFERENCES_SCRIPT).read_bytes()
        supports_modes = b"enabled_features" in (target / PREFERENCES_SCRIPT).read_bytes()
        preferences = PREFERENCES_HANDOFF.format(
            mode_option=" --mode full-studio" if supports_modes else "",
            mode_policy=(
                "Ask for --mode full-studio (default, all stages), orchestrator (developer coordination, "
                "smoke, knowledge and context, owner handles planning, board, QA and releases) or custom. "
                "Only custom requires --features with comma-separated planning,pm,kanban,orchestration,"
                "smoke,qa,release,knowledge,context selections or none. Keep merge off without QA and release."
                if supports_modes else "This pinned release uses the full workflow."
            ),
            mcp="off" if no_mcp else "on",
            merge_option=" --qa-merge off" if supports_merge else "",
            merge_policy=(
                "Use --qa-merge on only with GitHub on and an explicit Yes from the owner."
                if supports_merge else "This pinned runtime lacks QA merge preferences. Keep QA merging off."
            ),
        )
    print(ONBOARDING_HANDOFF.format(star=star, preferences=preferences))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="Existing project directory")
    parser.add_argument("--dry-run", action="store_true", help="Show planned changes")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--setup", action="store_true", help="Install the full runtime from this trusted checkout")
    mode.add_argument("--from-public", action="store_true", help="Install the pinned public runtime")
    parser.add_argument("--no-mcp", action="store_true", help="Skip project MCP configuration with --setup")
    parser.add_argument("--demo", action="store_true", help="Seed an example on fresh --setup only")
    parser.add_argument("--commit", help="Full commit SHA for the published archive")
    parser.add_argument("--archive-sha256", help="SHA-256 of the published archive")
    args = parser.parse_args(argv)
    if args.demo and not args.setup:
        parser.error("--demo requires --setup")
    if args.no_mcp and not args.setup:
        parser.error("--no-mcp requires --setup")
    if args.from_public != bool(args.commit and args.archive_sha256) or (
        not args.from_public and (args.commit or args.archive_sha256)
    ):
        parser.error("--from-public requires --commit and --archive-sha256")

    try:
        target = args.target.absolute()
        if args.setup:
            setup_local(Path(__file__).absolute().parent, target, dry_run=args.dry_run, no_mcp=args.no_mcp, demo=args.demo)
        elif args.from_public:
            bootstrap(target, commit=args.commit, checksum=args.archive_sha256, dry_run=args.dry_run)
        else:
            install(Path(__file__).absolute().parent, target, dry_run=args.dry_run)
    except (InstallError, OSError, ValueError, KeyError, BadZipFile, subprocess.SubprocessError) as error:
        print(f"Installation stopped: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
