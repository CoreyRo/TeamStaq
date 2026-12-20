"""Preview or apply a reviewable update of TeamStaq's managed project files."""

import argparse
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
import stat
import sys

# Running a preview must leave both checkouts and the target untouched.
sys.dont_write_bytecode = True
SOURCE_ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(SOURCE_ROOT))
from install import _trusted_module, audit_instructions, COMPANION, INSTRUCTIONS, InstallError, inspect_path, _source_files, _validate_close_reference, _validate_workflow


PLUGIN_ROOTS = (Path("plugins/teamstaq"), Path("plugins/software-delivery-kit"))
PLUGIN_MANIFEST = Path(".codex-plugin/plugin.json")


@dataclass(frozen=True)
class FileState:
    contents: bytes
    mode: int


@dataclass(frozen=True)
class Change:
    destination: Path
    before: FileState | None
    after: FileState
    action: str
    detail: str = ""


def _relative(path):
    if not path.parts or path.anchor or ".." in path.parts or any(
        ":" in part or "\\" in part or part.endswith((".", " ")) for part in path.parts
    ):
        raise InstallError(f"Unsafe managed path: {path}")
    return path


def _plugin_root(source):
    found = [path for path in PLUGIN_ROOTS if inspect_path(source / path / PLUGIN_MANIFEST, directory=False)]
    if len(found) != 1:
        raise InstallError(f"Expected one TeamStaq plugin checkout at {source}")
    return found[0]


def _read(path):
    if not inspect_path(path, directory=False):
        return None
    return FileState(path.read_bytes(), stat.S_IMODE(path.stat().st_mode))


def _plan(source, baseline, target):
    roots = [source.absolute(), baseline.absolute(), target.absolute()]
    for root in roots:
        if not inspect_path(root, directory=True):
            raise InstallError(f"Directory must already exist: {root}")
    for index, root in enumerate(roots):
        if any(root.is_relative_to(other) or other.is_relative_to(root) for other in roots[:index]):
            raise InstallError("Source, baseline and target must be separate, non-nested directories.")

    source, baseline, target = roots
    new_paths = _source_files(_plugin_root(source))
    old_paths = _source_files(_plugin_root(baseline))
    baseline_payload = {}
    changes = []
    for relative, original in sorted(new_paths.items()):
        _relative(relative)
        new_file = source / _relative(original)
        after = _read(new_file)
        if after is None:
            raise InstallError(f"Missing new release file: {new_file}")
        previous = _read(baseline / _relative(old_paths[relative]))
        if previous is not None:
            baseline_payload[relative] = previous.contents
        destination = target / relative
        if relative == INSTRUCTIONS:
            # A companion marks an install whose primary instructions belong to the project.
            if inspect_path(target / COMPANION, directory=False):
                inspect_path(destination, directory=False)
                destination = target / COMPANION
        before = _read(destination)
        if before is not None and before.contents == after.contents:
            action, detail = "already-current", ""
        elif previous is None and before is None:
            action, detail = "create", ""
        elif before is None:
            action, detail = "conflict", "baseline file is missing from the target"
        elif previous is not None and before.contents == previous.contents:
            action, detail = "update", ""
        else:
            action, detail = "conflict", "target differs from the baseline"
        changes.append(Change(destination, before, after, action, detail))
    _validate_close_reference(baseline_payload)
    _validate_workflow(baseline_payload)
    return changes


def main(argv=None, *, source=SOURCE_ROOT):
    parser = argparse.ArgumentParser(
        description="Compare installed TeamStaq files against a clean checkout of the installed release. "
                    "Run this script from the reviewed new release. Preview is the default."
    )
    parser.add_argument("target", type=Path, help="existing project directory")
    parser.add_argument("--baseline", type=Path, required=True, help="clean checkout of the installed release")
    parser.add_argument("--apply", action="store_true", help="apply the plan only if every file passes preflight")
    args = parser.parse_args(argv)
    try:
        changes = _plan(source, args.baseline, args.target)
        runtime = SOURCE_ROOT / _plugin_root(SOURCE_ROOT) / "runtime/kit.py"
        audit_instructions(runtime, args.target.absolute())
        for change in changes:
            relative = change.destination.relative_to(args.target.absolute()).as_posix()
            suffix = f" ({change.detail})" if change.detail else ""
            print(f"{change.action}: {relative}{suffix}")
        if any(change.action == "conflict" for change in changes):
            print("Conflicts prevent the update. No files written.", file=sys.stderr)
            return 1
        root = args.target.absolute()
        plan = [(item.destination.relative_to(root), item.before.contents if item.before else None,
                 item.after.contents, item.after.mode) for item in changes]
        chat_check = False

        def verify_routing():
            nonlocal chat_check
            # Run trusted code only, never import modules from the target.
            if not (root / ".delivery-kit/runtime/workflow.py").is_file():
                return
            try:
                probe = subprocess.run([sys.executable, "-B", str(runtime), "--root", str(root), "doctor"],
                                       capture_output=True, timeout=30, check=True)
                report = json.loads(probe.stdout)
                chat_check = report.get("operations", {}).get("preferences", {}).get("mcp") == "on"
                if not report.get("routing", {}).get("checked"):
                    raise InstallError("Updated assignment routing failed verification.")
            except subprocess.SubprocessError as exc:
                raise InstallError("Cannot verify updated routing.") from exc

        _trusted_module(runtime, "lifecycle").apply(root, plan, preview=not args.apply, verify=verify_routing)
        if args.apply:
            print("Update complete.")
            if chat_check:
                print("Chat MCP unverified. Follow project-administration's live MCP check in the Coordinator "
                      "chat. Call get_index_health and compare connectionId using kit.py doctor --chat-id ID. "
                      "If tools remain missing or stale after reconnect, fully quit and restart Codex, "
                      "reopen this same chat and say 'verify MCP'.")
        else:
            print("Preview only. No files written.")
    except (InstallError, OSError, ValueError, KeyboardInterrupt) as exc:
        print(f"Update stopped: {exc or 'interrupted'}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
