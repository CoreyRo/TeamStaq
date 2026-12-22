"""Bounded project knowledge and optional Microsoft GraphRAG commands."""

import argparse
import ast
import hashlib
import json
import os
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

from storage import prepare_state_directory, state_directory

MAX_FILES = 8192
MAX_BYTES = 8 * 1024 * 1024
MAX_TOTAL = 128 * 1024 * 1024
GRAPH_FILES = 128
GRAPH_BYTES = 128 * 1024
MAX_QUERY = 500
TEXT_TYPES = {".md", ".txt", ".rst", ".py", ".js", ".ts", ".tsx", ".cs",
              ".go", ".java", ".rb", ".rs", ".sql", ".html", ".css"}
BLOCKED = {"node_modules", "vendor", "dist", "build", "builds", "qa",
           "qa-results", "qa-reports", "qa-artifacts", "build-output",
           "testresults", "test-results", "coverage", "bin", "obj", "__pycache__",
           "secrets", "credentials", "private", "log", "logs", "cache", "caches",
           "temp", "tmp", "dependencies", "deps", "venv", "target", "out",
           "test-output", "qa-output", "qa-logs", "artifacts", "library", "packagescache", "generated",
           "intermediate", "saved", "deriveddatacache", "usersettings"}
BLOCKED_SUFFIXES = {".log", ".tmp", ".temp", ".cache", ".bak", ".swp", ".pyc"}
SENSITIVE = {"secret", "credential", "password", "token", "private-key"}


def root_path(root):
    return Path(root).resolve(strict=True)


def checked_path(base, relative):
    path = Path(relative)
    if path.is_absolute() or path.anchor or ".." in path.parts or not path.parts:
        raise ValueError("A project-relative path is required.")
    current = base
    for component in path.parts:
        current /= component
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or current.resolve() != current):
            raise ValueError("Linked paths are excluded.")
    return current


def source_path(base, relative):
    path = checked_path(base, relative)
    if source_exclusion(path.relative_to(base)):
        raise ValueError("Path is outside the supported source scope.")
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("An existing regular source file is required.")
    return path


def source_exclusion(path):
    if any(part.startswith(".") for part in path.parts):
        return "hidden-path"
    if any(part.casefold() in BLOCKED for part in path.parts):
        return "reserved-path-component"
    if path.name.startswith("~") or any(ext.casefold() in BLOCKED_SUFFIXES for ext in path.suffixes):
        return "temporary-file"
    if any(word in path.stem.casefold() for word in SENSITIVE):
        return "sensitive-name"
    if path.suffix.casefold() not in TEXT_TYPES:
        return "unsupported-file-type"
    return None


def source_identity(path, info):
    """Include metadata change time even when Windows st_ctime reports creation."""
    change = info.st_ctime_ns
    if os.name == "nt":
        import ctypes
        import msvcrt
        from ctypes import wintypes

        # FILE_BASIC_INFO has four LARGE_INTEGER times and a DWORD attribute mask.
        basic = (ctypes.c_longlong * 5)()
        with path.open("rb") as stream:
            handle = wintypes.HANDLE(msvcrt.get_osfhandle(stream.fileno()))
            if not ctypes.windll.kernel32.GetFileInformationByHandleEx(
                handle, 0, ctypes.byref(basic), ctypes.sizeof(basic)
            ):
                raise ctypes.WinError()
        change = basic[3]
    return [info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_ino, info.st_dev, change]


def source(base, relative):
    path = source_path(base, relative)
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or b"\0" in data:
        raise ValueError("Source exceeds the text file limits.")
    return path.relative_to(base).as_posix(), data.decode("utf-8-sig")


def fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_json(base, relative, default):
    path = checked_path(base, relative)
    if not path.exists():
        return default
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("State files must be private regular files.")
    return json.loads(path.read_text(encoding="utf-8"))


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(data, stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def lines_with_headings(text):
    heading = None
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith("#") and line.lstrip("#").startswith(" "):
            heading = line.lstrip("# ").strip()[:200]
        yield number, line, heading


def read_index(state):
    entries = read_json(state, "knowledge.json", {})
    if (not isinstance(entries, dict) or len(entries) > MAX_FILES
            or any(not isinstance(entry, dict)
                   or not isinstance(entry.get("text"), str)
                   or not isinstance(entry.get("digest"), str)
                   for entry in entries.values())):
        raise ValueError("Invalid or unsupported knowledge index schema.")
    return entries


def index_limits(base):
    defaults = {"files": 2048, "bytes": 1024 * 1024, "total": 32 * 1024 * 1024}
    caps = {"files": MAX_FILES, "bytes": MAX_BYTES, "total": MAX_TOTAL}
    configured = read_json(state_directory(base), "index-limits.json", {})
    if not isinstance(configured, dict) or any(
        key not in caps or type(value) is not int or not 1 <= value <= caps[key]
        for key, value in configured.items()
    ):
        raise ValueError("Invalid reviewed index limits.")
    return {**defaults, **configured}


def check_budget(limits, count, size, total):
    if count > limits["files"] or size > limits["bytes"] or total > limits["total"]:
        raise ValueError("Reviewed index budget exceeded. Narrow the list or review index-limits.json.")


def discover(root, directory):
    """Inspect names and sizes only. Discovery never expands the allowlist."""
    base = root_path(root)
    start = checked_path(base, directory)
    if not start.is_dir() or source_exclusion(start.relative_to(base) / "candidate.md"):
        raise ValueError("Select a supported project directory.")
    limits = index_limits(base)
    candidates = []
    total = examined = skipped = 0
    pending = [start]
    while pending:
        with os.scandir(pending.pop()) as items:
            for entry in items:
                examined += 1
                if examined > 50000:
                    raise ValueError("Discovery budget exceeded. Select a narrower directory.")
                path = Path(entry.path)
                relative = path.relative_to(base)
                info = path.lstat()
                if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    skipped += 1
                elif stat.S_ISDIR(info.st_mode) and not source_exclusion(relative / "candidate.md"):
                    pending.append(path)
                elif (stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and not source_exclusion(relative)
                      and info.st_size <= limits["bytes"]):
                    total += info.st_size
                    check_budget(limits, len(candidates) + 1, info.st_size, total)
                    candidates.append(relative.as_posix())
                else:
                    skipped += 1
    return {"candidates": sorted(candidates), "bytes": total, "excluded": skipped, "limits": limits}


def build_index(root, paths, *, refresh=False, replace=False):
    base = root_path(root)
    if not 1 <= len(paths) <= MAX_FILES:
        raise ValueError(f"Supply between 1 and {MAX_FILES} approved files.")
    state = prepare_state_directory(base)
    try:
        old = read_index(state)
    except ValueError:
        if not (refresh and replace):
            raise
        # Replacement is allowed only for a regular, unlinked local cache.
        cache = checked_path(state, "knowledge.json")
        if not cache.is_file() or cache.stat().st_nlink != 1:
            raise
        old = {}
    limits = index_limits(base)
    current = dict(old) if refresh and not replace else {}
    reused = total = 0
    for candidate in paths:
        checked = source_path(base, candidate)
        relative = checked.relative_to(base).as_posix()
        info = checked.stat()
        total += info.st_size
        check_budget(limits, len(paths), info.st_size, total)
        stamp = source_identity(checked, info)
        entry = old.get(relative, {})
        if not refresh and entry.get("stamp") == stamp and "text" in entry and "digest" in entry:
            current[relative] = entry
            reused += 1
            continue
        path, contents = source(base, candidate)
        if source_identity(checked, checked.lstat()) != stamp:
            raise ValueError("Knowledge source changed during indexing.")
        current[path] = {"digest": fingerprint(contents), "text": contents, "stamp": stamp}
    # Check the full retained corpus before committing a partial refresh.
    total = 0
    for entry in current.values():
        size = len(entry["text"].encode("utf-8"))
        stamp = entry.get("stamp")
        if isinstance(stamp, list) and stamp and type(stamp[0]) is int:
            size = max(size, stamp[0])
        total += size
        check_budget(limits, len(current), size, total)
    if reused != len(paths) or old.keys() != current.keys():
        atomic_json(checked_path(state, "knowledge.json"), current)
    return {"indexed": len(current), "reused": reused, "removed": len(old.keys() - current.keys())}


def check_query(query):
    if not isinstance(query, str) or not 1 <= len(query) <= MAX_QUERY or not query.strip():
        raise ValueError(f"Supply a nonempty query of at most {MAX_QUERY} characters.")


def ranked_matches(entries, query):
    literal = query.casefold()
    for path, entry in sorted(entries.items()):
        for number, line, heading in lines_with_headings(entry["text"]):
            start = line.casefold().find(literal)
            if start >= 0:
                excerpt_start = max(0, start - 60)
                yield {"path": path, "line": number, "heading": heading,
                       "text": line[excerpt_start:excerpt_start + MAX_QUERY + 120]}


def fresh_entries(base, entries):
    for path, entry in entries.items():
        try:
            _, contents = source(base, path)
        except (OSError, ValueError):
            continue
        if entry["digest"] == fingerprint(contents) and entry["text"] == contents:
            yield path, entry


def search(root, query, limit=5):
    """Return literal source excerpts from current, explicitly indexed files."""
    check_query(query)
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Limit must be between 1 and 20.")
    base = root_path(root)
    entries = read_index(state_directory(base))
    results = []
    for path in sorted(entries):
        entry = entries[path]
        if query.casefold() not in entry.get("text", "").casefold():
            continue
        for match in ranked_matches(dict(fresh_entries(base, {path: entry})), query):
            results.append(match)
            if len(results) == limit:
                return results
    return results


def declarations(text, name):
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        return
    stack = [(tree, "")]
    while stack:
        node, parent = stack.pop()
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            qualified = f"{parent}.{node.name}" if parent else node.name
            if name == qualified or ("." not in name and name == node.name):
                yield node, qualified
            parent = qualified
        stack.extend((child, parent) for child in reversed(list(ast.iter_child_nodes(node))))


def symbol(root, name, limit=5):
    """Locate exact Python declaration names in current, explicitly indexed sources."""
    check_query(name)
    if not all(part.isidentifier() for part in name.split(".")):
        raise ValueError("Supply an identifier or dotted lexical declaration name.")
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Limit must be between 1 and 20.")
    base = root_path(root)
    entries = read_index(state_directory(base))
    results = []
    for path, entry in sorted(entries.items()):
        if Path(path).suffix.casefold() != ".py":
            continue
        matches = list(declarations(entry["text"], name))
        if not matches or not list(fresh_entries(base, {path: entry})):
            continue
        lines = entry["text"].splitlines()
        for node, qualified in matches:
            start = node.lineno
            end = node.end_lineno
            excerpt = "\n".join(lines[start - 1:min(end, start + 7)])[:MAX_QUERY + 120]
            kind = ("class" if isinstance(node, ast.ClassDef) else
                    "async-function" if isinstance(node, ast.AsyncFunctionDef) else "function")
            results.append({"path": path, "symbol": qualified, "kind": kind,
                            "line": start, "end_line": start + len(excerpt.splitlines()) - 1,
                            "declaration_end_line": end, "revision": entry["digest"], "text": excerpt})
            if len(results) == limit:
                return results
    return results


def index_status(root):
    base = root_path(root)
    entries = read_index(state_directory(base))
    return {"indexed": len(entries),
            "stale": sorted(entries.keys() - dict(fresh_entries(base, entries)).keys())}


def diagnose(root, paths):
    """Inspect explicit reviewed candidates and index integrity without emitting contents."""
    base = root_path(root)
    if len(paths) > MAX_FILES:
        raise ValueError(f"Supply at most {MAX_FILES} reviewed candidate files.")
    try:
        entries = read_index(state_directory(base))
        fresh = set(dict(fresh_entries(base, entries)))
        local = {"state": "stale" if set(entries) - fresh else "ready" if entries else "empty",
                 "indexed": len(entries), "stale": len(set(entries) - fresh)}
    except (OSError, ValueError):
        entries, fresh = {}, set()
        local = {"state": "unreadable-or-incompatible"}
    candidates = []
    for number, candidate in enumerate(paths, 1):
        try:
            path = checked_path(base, candidate).relative_to(base)
            result = source_exclusion(path)
            if result is None:
                relative, _ = source(base, candidate)
                result = ("current" if relative in fresh else
                          "stale" if relative in entries else "outside-index")
        except (OSError, ValueError):
            result = "unreadable-or-unsafe"
        candidates.append({"candidate": number, "state": result})
    return {"local": local, "candidates": candidates,
            "graph": graph_diagnostics(base)}


def direct_search(root, paths, query, limit=5):
    """Search a reviewed list of live files without depending on the cache."""
    base = root_path(root)
    check_query(query)
    if not 1 <= len(paths) <= MAX_FILES or not 1 <= limit <= 20:
        raise ValueError("Supply a bounded source list and a limit between 1 and 20.")
    results = []
    for candidate in sorted(set(paths)):
        path, contents = source(base, candidate)
        if len(results) < limit:
            for result in ranked_matches({path: {"text": contents}}, query):
                results.append(result)
                if len(results) == limit:
                    break
    return results


def impact(root, paths):
    base = root_path(root)
    if not 1 <= len(paths) <= MAX_FILES:
        raise ValueError(f"Supply between 1 and {MAX_FILES} changed paths.")
    result = {}
    for candidate in paths:
        path = checked_path(base, candidate)
        relative = path.relative_to(base).as_posix()
        references = search(base, path.name, limit=5)
        result[relative] = {
            "references": [match for match in references if match["path"] != relative],
            "checks": ["Run focused checks for the changed file and verify referenced behavior."],
        }
    return result


def graph_prepare(root, paths):
    base = root_path(root)
    if not 1 <= len(paths) <= GRAPH_FILES:
        raise ValueError(f"Supply between 1 and {GRAPH_FILES} reviewed files.")
    workspace = checked_path(prepare_state_directory(base), "graph")
    docs = {}
    for candidate in paths:
        path, contents = source(base, candidate)
        if len(contents.encode("utf-8")) > GRAPH_BYTES:
            raise ValueError("GraphRAG source exceeds the text file limits.")
        docs[path] = contents
    workspace.parent.mkdir(parents=True, exist_ok=True)
    workspace.mkdir()
    try:
        inputs = workspace / "input"
        inputs.mkdir()
        manifest = {}
        for number, (path, contents) in enumerate(sorted(docs.items()), 1):
            name = f"source-{number:03}.txt"
            (inputs / name).write_bytes((f"Source: {path}\n\n" + contents).encode("utf-8"))
            manifest[path] = {"file": name, "digest": fingerprint(contents)}
        atomic_json(workspace / "sources.json", manifest)
    except Exception:
        shutil.rmtree(workspace)
        raise
    return {"workspace": ".delivery-kit/graph", "sources": manifest}


def graph_archive(root):
    base = root_path(root)
    workspace = checked_path(prepare_state_directory(base), "graph")
    if not workspace.is_dir():
        raise ValueError("There is no prepared GraphRAG workspace to archive.")
    archive = Path(tempfile.mkdtemp(prefix="graph-archive-", dir=workspace.parent))
    workspace.rename(archive / "graph")
    return {"archive": (archive / "graph").relative_to(base).as_posix()}


def verify_graph_inputs(base, workspace):
    manifest = read_json(workspace, "sources.json", {})
    if (not isinstance(manifest, dict) or not 1 <= len(manifest) <= GRAPH_FILES
            or any(not isinstance(item, dict)
                   or not isinstance(item.get("file"), str)
                   or not isinstance(item.get("digest"), str)
                   or Path(item["file"]).name != item["file"]
                   for item in manifest.values())):
        raise ValueError("Prepare a reviewed GraphRAG corpus first.")
    inputs = checked_path(workspace, "input")
    if {path.name for path in inputs.iterdir()} != {item["file"] for item in manifest.values()}:
        raise ValueError("GraphRAG input scope changed. Prepare a new reviewed workspace.")
    for relative, item in manifest.items():
        file = checked_path(inputs, item["file"])
        _, text = source(base, relative)
        with file.open("rb") as stream:
            copied = stream.read(GRAPH_BYTES + 8192)
        if fingerprint(text) != item["digest"] or copied != (
            f"Source: {relative}\n\n" + text
        ).encode("utf-8"):
            raise ValueError("GraphRAG corpus is stale. Prepare a new reviewed workspace.")
    return manifest


def digest_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(128 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def graph_configuration(workspace):
    paths = [checked_path(workspace, name) for name in ("settings.yaml", "settings.yml", "settings.json")]
    configs = [path for path in paths if path.is_file()]
    if len(configs) != 1:
        raise ValueError("Initialize and review exactly one GraphRAG settings file.")
    return {configs[0].name: digest_file(configs[0])}


def graph_outputs(workspace):
    output = checked_path(workspace, "output")
    if not output.is_dir():
        return {}
    hashes = {}
    for directory, subdirs, files in os.walk(output):
        for entry in sorted(subdirs + files):
            path = Path(directory) / entry
            relative = path.relative_to(workspace).as_posix()
            checked_path(workspace, relative)
            if path.is_file():
                hashes[relative] = digest_file(path)
    return hashes


def graph_diagnostics(base):
    """Check the local receipt without running any provider or returning private data."""
    try:
        workspace = checked_path(state_directory(base), "graph")
        if not workspace.is_dir():
            return "not-prepared"
        manifest = verify_graph_inputs(base, workspace)
    except (OSError, ValueError):
        return "source-scope-stale-or-incompatible"
    try:
        config = graph_configuration(workspace)
    except (OSError, ValueError):
        return "configuration-unreadable-or-missing"
    try:
        receipt = read_json(workspace, "indexed.json", {})
        if not receipt:
            return "index-missing-or-interrupted"
        if not isinstance(receipt, dict) or not {"sources", "config", "outputs"} <= receipt.keys():
            return "receipt-incompatible"
        if receipt["sources"] != manifest:
            return "index-source-stale"
        if receipt["config"] != config:
            return "index-configuration-stale"
        outputs = graph_outputs(workspace)
        if not outputs or receipt["outputs"] != outputs:
            return "index-output-stale"
    except (OSError, ValueError):
        return "receipt-or-output-unreadable"
    return "receipt-current"


def graph_invoke(root, executable, operation, query=None, method="local"):
    if operation not in {"index", "query"} or method not in {"local", "global"}:
        raise ValueError("Unsupported GraphRAG operation or query method.")
    base = root_path(root)
    workspace = checked_path(prepare_state_directory(base), "graph")
    manifest = verify_graph_inputs(base, workspace)
    config = graph_configuration(workspace)
    receipt_path = checked_path(workspace, "indexed.json")
    command = Path(executable)
    if (not command.is_absolute() or not command.is_file()
            or command.name.casefold() not in {"graphrag", "graphrag.exe"}):
        raise ValueError("Supply the absolute GraphRAG executable path.")
    args = [str(command), operation, "--root", str(workspace)]
    if operation == "query":
        check_query(query)
        receipt = {"sources": manifest, "config": config, "outputs": graph_outputs(workspace)}
        if not receipt["outputs"] or read_json(workspace, "indexed.json", {}) != receipt:
            raise ValueError("GraphRAG index is missing or stale. Review and explicitly index again.")
        args.extend(["--method", method, "--", query])
    else:
        receipt_path.unlink(missing_ok=True)
    subprocess.run(args, cwd=workspace, check=True, shell=False, timeout=1800)
    if operation == "index":
        outputs = graph_outputs(workspace)
        if (not outputs or verify_graph_inputs(base, workspace) != manifest
                or graph_configuration(workspace) != config):
            raise ValueError("GraphRAG indexing did not produce verifiable output.")
        atomic_json(receipt_path, {"sources": manifest, "config": config, "outputs": outputs})


def run(root, args):
    parser = argparse.ArgumentParser(prog="kit.py knowledge")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("index", "impact", "graph-prepare"):
        command = commands.add_parser(name)
        command.add_argument("paths", nargs="+")
        if name == "index":
            command.add_argument("--refresh", action="store_true", help="reread listed paths and retain other entries")
            command.add_argument("--replace", action="store_true",
                                 help="with --refresh, replace the complete reviewed list")
    commands.add_parser("status")
    commands.add_parser("discover").add_argument("directory")
    diagnostic = commands.add_parser("diagnose")
    diagnostic.add_argument("paths", nargs="*")
    direct = commands.add_parser("direct-search")
    direct.add_argument("query")
    direct.add_argument("paths", nargs="+")
    direct.add_argument("--limit", type=int, default=5)
    commands.add_parser("graph-archive").add_argument("--confirm", action="store_true", required=True)
    search_parser = commands.add_parser("search")
    search_parser.add_argument("query")
    search_parser.add_argument("--limit", type=int, default=5)
    symbol_parser = commands.add_parser("symbol")
    symbol_parser.add_argument("name")
    symbol_parser.add_argument("--limit", type=int, default=5)
    for name in ("graph-index", "graph-query"):
        graph = commands.add_parser(name)
        graph.add_argument("--executable", required=True)
        graph.add_argument("--approve-provider", action="store_true", required=True)
        if name == "graph-query":
            graph.add_argument("--method", choices=("local", "global"), default="local")
            graph.add_argument("query")
    options = parser.parse_args(args)
    if options.command in {"graph-index", "graph-query"}:
        graph_invoke(root, options.executable, options.command.removeprefix("graph-"),
                     getattr(options, "query", None), getattr(options, "method", "local"))
        return 0
    if options.command == "index":
        result = build_index(root, options.paths, refresh=options.refresh, replace=options.replace)
    elif options.command == "discover":
        result = discover(root, options.directory)
    elif options.command == "impact":
        result = impact(root, options.paths)
    elif options.command == "status":
        result = index_status(root)
    elif options.command == "diagnose":
        result = diagnose(root, options.paths)
    elif options.command == "direct-search":
        result = direct_search(root, options.paths, options.query, options.limit)
    elif options.command == "graph-prepare":
        result = graph_prepare(root, options.paths)
    elif options.command == "graph-archive":
        result = graph_archive(root)
    elif options.command == "symbol":
        result = symbol(root, options.name, options.limit)
    else:
        result = search(root, options.query, options.limit)
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0
