"""Read and save explicit project onboarding choices."""

import argparse
import json
import os
import stat
import tempfile
from pathlib import Path


FEATURES = (
    "planning", "pm", "kanban", "orchestration", "smoke", "qa", "release", "knowledge", "context",
)
PRESETS = {
    "full-studio": frozenset(FEATURES),
    "orchestrator": frozenset(("orchestration", "smoke", "knowledge", "context")),
}
CHOICES = {
    "tracker": ("markdown", "linear"),
    "github": ("on", "off"),
    "dashboard": ("on", "off"),
    "mcp": ("on", "off"),
    "graphrag": ("local", "existing", "defer"),
    "qa_merge": ("off", "on"),
}
CARDS = """# TeamStaq cards

Copy this template for each approved slice. Replace the bracketed fields and use
stable, unique card IDs. Use one of these statuses: backlog, ready, in_progress,
review, done, blocked. Record the evidence link or path and the observed result
when closing a card.

## [SLICE-ID] — [User outcome]

- Parent: none
- Milestone: [Milestone ID]
- Children: [SLICE-ID.1]
- Status: backlog
- Owner: [Coordinator]
- Blocked by: [Prerequisite card IDs or none]
- Acceptance: Given [starting state], when [action through the normal entry
  point], then [expected result].
- Integrated evidence: [Result and link]

### [SLICE-ID.1] — [Testable scenario]

- Parent: [SLICE-ID]
- Milestone: [Milestone ID]
- Status: backlog
- Owner: [Assignee]
- Blocked by: [Prerequisite card IDs or none]
- Acceptance: Given [starting state], when [action], then [expected result].
- Evidence: [Result and link]
"""


def checked_path(path, *, directory=False, optional=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        if optional:
            return False
        raise
    reparse = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    if stat.S_ISLNK(info.st_mode) or reparse:
        raise ValueError(f"Linked path is unsupported: {path}")
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"Expected a directory: {path}")
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError(f"Expected a regular, unlinked file: {path}")
    return True


def project_root(raw):
    parts = raw.parts[1:] if raw.anchor else raw.parts
    if ".." in parts or (raw.anchor and not raw.is_absolute()):
        raise ValueError("Use a project path without traversal or a drive-relative path.")
    if os.name == "nt":
        is_reserved = getattr(os.path, "isreserved", lambda part: Path(part).is_reserved())
        if any(":" in part or part.endswith((".", " ")) or is_reserved(part) for part in parts):
            raise ValueError("Use a project path without reserved Windows names or aliases.")
        if raw.anchor.startswith(("\\\\?\\", "\\\\.\\")):
            raise ValueError("Windows device paths are unsupported.")
    root = raw if raw.is_absolute() else Path.cwd() / raw
    for ancestor in reversed(root.parents):
        checked_path(ancestor, directory=True)
    checked_path(root, directory=True)
    return root


def skill_mirror_target(root, path):
    """Resolve only a Windows junction from a direct skill to its same-name mirror."""
    if os.name != "nt" or path.parent != root / ".agents" / "skills":
        return None
    info = path.lstat()
    if getattr(info, "st_reparse_tag", None) != stat.IO_REPARSE_TAG_MOUNT_POINT:
        return None
    target = root / ".codex" / "skills" / path.name
    raw = os.readlink(path)
    if raw.startswith("\\\\?\\UNC\\"):
        raw = "\\\\" + raw[8:]
    else:
        raw = raw.removeprefix("\\\\?\\")
    if os.path.normcase(raw) != os.path.normcase(str(target)):
        raise ValueError(f"Linked path is unsupported: {path}")
    return project_root(target)


def selected_features(settings):
    mode = settings.get("mode", "full-studio")
    if mode == "custom":
        names = settings.get("features")
        if (not isinstance(names, list) or any(name not in FEATURES for name in names)
                or len(set(names)) != len(names)):
            raise ValueError("Custom mode requires a unique list of supported features.")
        return frozenset(names)
    if not isinstance(mode, str) or mode not in PRESETS or "features" in settings:
        raise ValueError("Invalid mode or features outside custom mode.")
    return PRESETS[mode]


def enabled_features(root):
    directory = project_root(Path(root)) / ".delivery-kit"
    if not checked_path(directory, directory=True, optional=True):
        return PRESETS["full-studio"]
    return selected_features(read_preferences(directory / "preferences.json") or {})


def read_preferences(path):
    if not checked_path(path, optional=True):
        return None
    with path.open("rb") as stream:
        raw = stream.read(1025)
    if len(raw) > 1024:
        raise ValueError("Preferences exceed the supported size.")
    current = json.loads(raw.decode("utf-8"))
    if isinstance(current, dict):
        current.setdefault("qa_merge", "off")
    if (
        not isinstance(current, dict)
        or current.keys() - {"mode", "features"} != CHOICES.keys()
        or any(current[key] not in options for key, options in CHOICES.items())
        or (current["github"] == "off" and current["qa_merge"] == "on")
    ):
        raise ValueError("Invalid project preferences.")
    features = selected_features(current)
    if current["qa_merge"] == "on" and not {"qa", "release"} <= features:
        raise ValueError("QA merge requires both qa and release features.")
    return current


def write_atomic(path, content, *, replace=False):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".teamstaq-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content.encode("utf-8"))
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            checked_path(path)
            os.replace(temporary, path)
        elif os.name == "nt":
            # Windows rename fails if the destination already exists.
            os.rename(temporary, path)
        else:
            # Publish a complete file without replacing a concurrently created entry.
            os.link(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def save_preferences(root, path, selections, reconfigure):
    lock = path.with_name("preferences.lock")
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise ValueError("Preferences are locked by another writer. Retry after it finishes.") from exc
    try:
        current = read_preferences(path)
        if current and "mode" not in selections:
            for key in ("mode", "features"):
                if key in current:
                    selections[key] = current[key]
        features = selected_features(selections)
        merge_supported = {"qa", "release"} <= features
        if selections["qa_merge"] is None:
            keep_merge = current and selections["github"] == "on" and merge_supported
            selections["qa_merge"] = current["qa_merge"] if keep_merge else "off"
        if selections["qa_merge"] == "on" and selections["github"] != "on":
            raise ValueError("--qa-merge on requires --github on.")
        if selections["qa_merge"] == "on" and not merge_supported:
            raise ValueError("--qa-merge on requires both qa and release features.")
        if current is not None and current != selections and not reconfigure:
            raise ValueError("Preferences already exist. Supply --reconfigure to change them.")
        if selections["tracker"] == "markdown" and "kanban" in features:
            cards = root / "TEAMSTAQ-CARDS.md"
            if not checked_path(cards, optional=True):
                try:
                    write_atomic(cards, CARDS)
                except FileExistsError:
                    checked_path(cards)
        if current != selections:
            write_atomic(path, json.dumps(selections, indent=2) + "\n", replace=current is not None)
        return selections
    finally:
        lock.rmdir()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, required=True, help="Existing project after TeamStaq setup")
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--show", action="store_true", help="Read saved preferences without changing files")
    operation.add_argument("--reconfigure", action="store_true", help="Replace saved selections explicitly")
    parser.add_argument("--mode", choices=(*PRESETS, "custom"))
    parser.add_argument("--features", help="Custom mode only. Comma-separated names or none: " + ", ".join(FEATURES))
    for key, options in CHOICES.items():
        parser.add_argument("--" + key.replace("_", "-"), choices=options)
    args = parser.parse_args(argv)
    selections = {key: getattr(args, key) for key in CHOICES}
    if args.show and any(value is not None for value in (*selections.values(), args.mode, args.features)):
        parser.error("--show cannot be combined with selections")
    if not args.show and any(value is None for key, value in selections.items() if key != "qa_merge"):
        parser.error("Supply all five selections: --tracker, --github, --dashboard, --mcp, --graphrag.")
    if args.mode is not None:
        selections["mode"] = args.mode
    if (args.mode == "custom") != (args.features is not None):
        parser.error("--features is required and only supported with --mode custom.")
    if args.features is not None:
        names = [] if args.features == "none" else [name.strip() for name in args.features.split(",")]
        if any(name not in FEATURES for name in names) or len(set(names)) != len(names):
            parser.error("Supply unique supported --features or none.")
        selections["features"] = [name for name in FEATURES if name in names]
    try:
        root = project_root(args.root)
        directory = root / ".delivery-kit"
        checked_path(directory, directory=True)
        path = directory / "preferences.json"
        if args.show:
            result = read_preferences(path)
            if result is None:
                raise ValueError("Project preferences have not been saved.")
        else:
            result = save_preferences(root, path, selections, args.reconfigure)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"TeamStaq preferences: {exc}\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
