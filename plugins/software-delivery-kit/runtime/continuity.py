"""Optional project-bound Coordinator and local workflow refresh. No host calls."""

import argparse
import hashlib
import json
import os
import secrets
from itertools import islice
from pathlib import Path

from adoption import direct, present, profile
from preferences import checked_path, enabled_features, project_root, skill_mirror_target
from storage import MAX_BYTES, initialized, locked_state, read_state
from workflow import ID, require_feature, require_role


def _project(root):
    return os.path.normcase(str(project_root(Path(root)).resolve(strict=True)))


def _sources(root):
    for name in ("AGENTS.md", "AGENTS.override.md", "AGENTS.software-delivery-kit.md"):
        yield root / name
    local = root / ".delivery-kit"
    if checked_path(local, directory=True, optional=True):
        for name in ("preferences.json", "policy.json", "project-profile.json"):
            yield local / name
        runtime = local / "runtime"
        if checked_path(runtime, directory=True, optional=True):
            yield from sorted(runtime.glob("*.py"))
    agents = root / ".agents"
    if not checked_path(agents, directory=True, optional=True):
        return
    skills = agents / "skills"
    if checked_path(skills, directory=True, optional=True):
        yield from _skill_sources(skills, root)


def _skill_sources(skills, root=None):
    for directory, children, files in os.walk(skills, onerror=_raise):
        children.sort()
        for child in children.copy():
            path = Path(directory) / child
            target = skill_mirror_target(root, path) if root is not None and Path(directory) == skills else None
            if target is None:
                checked_path(path, directory=True)
            else:
                children.remove(child)
                yield from _skill_sources(target)
        for name in sorted(files):
            path = Path(directory) / name
            if root is not None and Path(directory) == skills:
                # A dangling junction may be classified as a file by os.walk.
                skill_mirror_target(root, path)
            if name.lower().endswith(".md"):
                yield path


def _raise(error):
    raise error


def _revision_inputs(root):
    """Hash instruction inputs only. No mutable claims, acknowledgments or timestamps."""
    root = Path(_project(root))
    inputs = {}
    digest = hashlib.sha256(os.fsencode(root))
    for path in _sources(root):
        if checked_path(path, optional=True):
            digest.update(b"\0" + path.relative_to(root).as_posix().encode() + b"\0")
            content = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(65536), b""):
                    content.update(chunk)
            digest.update(content.digest())
            inputs[path.relative_to(root).as_posix()] = content.hexdigest()
    return digest.hexdigest(), inputs


def revision(root):
    return _revision_inputs(root)[0]


def _members(root, state):
    data = state.get("continuity")
    if data is None:
        return {}
    if not isinstance(data, dict) or data.get("project") != _project(root):
        raise ValueError("Roster belongs to another project or worktree.")
    members = data.get("members")
    if not isinstance(members, dict):
        raise ValueError("Invalid project roster.")
    # Ignore historical routing even before the first write after an upgrade.
    primary = {key: row for key, row in members.items()
               if isinstance(row, dict) and row.get("kind") == "coordinator"}
    if len(primary) > 1 or any(key != row.get("id") for key, row in primary.items()):
        raise ValueError("Invalid primary Coordinator registration.")
    return primary


def _check_member(row):
    if not isinstance(row, dict) or set(row) - {"id", "kind", "thread", "status"}:
        raise ValueError("Invalid member fields. Receipts cannot be imported.")
    for key in ("id", "thread"):
        if not isinstance(row.get(key), str) or not ID.fullmatch(row[key]):
            raise ValueError("Supply a simple member ID and host thread ID.")
    if row.get("kind") != "coordinator":
        raise ValueError("Register only the primary Coordinator.")
    if row.get("status") not in ("active", "paused", "inactive"):
        raise ValueError("Expected active, paused or inactive status.")


def _adopt(root, state, filename, features):
    profile(root)  # Refuse copied local state even before its first roster import.
    path = Path(root) / filename
    if ".." in path.parts or not path.is_relative_to(root):
        raise ValueError("Use a roster file within this project.")
    project_root(path.parent)
    checked_path(path)
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Roster file too large.")
    payload = json.loads(data)
    if not isinstance(payload, dict) or set(payload) != {"project", "members"}:
        raise ValueError("Supply project and members.")
    project = payload["project"]
    if not isinstance(project, str) or Path(project) != Path(_project(root)):
        raise ValueError("Supply this project's absolute worktree path.")
    if not isinstance(payload["members"], list) or len(payload["members"]) != 1:
        raise ValueError("Supply exactly one primary Coordinator.")
    row = payload["members"][0]
    _check_member(row)
    key = row["id"]
    require_role(features, key)
    members = _members(root, state)
    old = members.get(key)
    if members and (not old or old.get("thread") != row["thread"]):
        raise ValueError("Cannot silently replace the primary Coordinator.")
    if not old or old["status"] != row["status"]:
        members[key] = dict(row, registration=secrets.token_hex(16))
    state.setdefault("continuity", {"project": _project(root)})["members"] = members


def _active(row, features):
    if row["status"] != "active" or "orchestration" not in features:
        return False
    try:
        require_role(features, row["id"])
    except ValueError:
        return False
    return True


def _changes(previous, inputs):
    if previous is None:
        return {"reload": True}
    changed = sorted(name for name in inputs.keys() | previous.keys() if inputs.get(name) != previous.get(name))
    return {"reload": False, "changed": changed}


def _receipt(row, current):
    # Correlate an explicit host reply. This digest is not authentication.
    binding = [current, row["id"], row["thread"], row.get("registration"), row.get("ack")]
    return hashlib.sha256(json.dumps(binding).encode()).hexdigest()


def delivery(root, state, recipient, features, *, snapshot=None):
    """Return one refresh outside the shared retrieval cache. Never acknowledge on read."""
    members = _members(root, state)
    row = members.get(recipient)
    if not row:
        if any(key.casefold() == recipient.casefold() for key in members):
            raise ValueError("Use the exact registered recipient ID.")
        return None
    if not _active(row, features):
        return {"recipient": recipient, "status": "deferred"}
    current, inputs = snapshot or _revision_inputs(root)
    if row.get("ack") == current:
        return None
    previous = state["continuity"].get("versions", {}).get(row.get("ack"))
    return {"recipient": recipient, "status": "pending", "revision": current,
            "receipt": _receipt(row, current), **_changes(previous, inputs)}


def _report(root, state, features, snapshot=None):
    members = _members(root, state)
    current, inputs = snapshot or _revision_inputs(root)
    prior = state.get("continuity", {}).get("versions", {})
    updates = {}
    result = {"revision": current, "registered": len(members),
              "pending": [], "deferred": [], "acknowledged": []}
    for key, row in sorted(members.items()):
        if not _active(row, features):
            result["deferred"].append(key)
        elif row.get("ack") == current:
            result["acknowledged"].append(key)
        else:
            result["pending"].append(key)
            previous = prior.get(row.get("ack"))
            change = "initial" if previous is None else row["ack"]
            if change not in updates:
                updates[change] = dict(recipients=[], **_changes(previous, inputs))
            updates[change]["recipients"].append(key)
    if updates:
        for update in updates.values():
            update["recipients"].sort()
        result["updates"] = list(updates.values())
    return result


def health(root):
    return _report(root, read_state(root), enabled_features(root))


def pending(root, worker_id, *, state=None):
    """A registered primary must be current before dispatching any specialist."""
    members = _members(root, read_state(root) if state is None else state)
    if not members:
        return False
    key, row = next(iter(members.items()))
    return ((key.casefold() == worker_id.casefold() and key != worker_id)
            or not _active(row, enabled_features(root)) or row.get("ack") != revision(root))


def _recommend(root, features):
    saved = profile(root) or {}
    signals = {
        "gameplay": ("ProjectSettings/ProjectVersion.txt", "project.godot"),
        "web": ("package.json", "frontend/package.json"),
        "mobile": ("pubspec.yaml", "android"),
        "backend": ("pyproject.toml", "go.mod", "Cargo.toml"),
    }
    wanted = {role for role, paths in signals.items() if any(present(root, p) for p in paths)}
    if "game" in saved.get("signals", ()):
        wanted.add("gameplay")
    suffixes = {".uproject": "gameplay", ".xcodeproj": "mobile", ".sln": "backend", ".csproj": "backend"}
    with os.scandir(root) as entries:
        for entry in islice(entries, 1024):
            path = Path(entry.path)
            role = suffixes.get(path.suffix.lower())
            if role and direct(path):
                wanted.add(role)
    wanted = (wanted or {"engineering"}) | (features & {"pm", "qa", "release"})
    return {"suggested": sorted(wanted), "reuse": []}


def run(root, argv):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action")
    for name in ("plan", "status", "recommend"):
        actions.add_parser(name)
    actions.add_parser("adopt").add_argument("--file", required=True)
    ack = actions.add_parser("ack")
    ack.add_argument("--id", required=True)
    ack.add_argument("--revision", required=True)
    ack.add_argument("--receipt", help="Recipient's returned local context refresh receipt")
    args = parser.parse_args(argv)
    root = project_root(Path(root))
    features = enabled_features(root)
    require_feature(features, "orchestration")
    if args.action == "recommend":
        result = _recommend(root, features)
    elif args.action in ("adopt", "ack"):
        if not initialized(root):
            raise ValueError("Initialize the project before registering host activity.")
        with locked_state(root) as state:
            snapshot = None
            if args.action == "adopt":
                _adopt(root, state, args.file, features)
            else:
                members = _members(root, state)
                member = members.get(args.id)
                snapshot = _revision_inputs(root)
                current, inputs = snapshot
                if not member or not _active(member, features) or args.revision != current:
                    raise ValueError("Expected an active member and the current workflow revision.")
                if args.receipt is not None and args.receipt != _receipt(member, current):
                    raise ValueError("Refresh receipt does not match this recipient and revision.")
                member["ack"] = args.revision
                versions = state["continuity"].setdefault("versions", {})
                versions[current] = inputs
                used = {r.get("ack") for r in state["continuity"]["members"].values()}
                for key in list(versions):
                    if key not in used:
                        del versions[key]
                while len(versions) > 4:
                    del versions[next(iter(versions))]
            result = _report(root, state, features, snapshot)
    else:
        result = health(root)
    print(json.dumps(result))
    return 0
