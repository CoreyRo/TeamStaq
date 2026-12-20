"""Command-line and stdio entry points for TeamStaq."""

import argparse
import hashlib
import importlib
import importlib.util
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path

import context as operational
from preferences import enabled_features, read_preferences
from storage import initialized, locked_state, read_state
from workflow import check_routing, execute, packet, register, require_feature, summary

MODULES = ("instructions", "context", "coordination", "dashboard", "knowledge", "integrations", "evidence")
GROUPED = {"repair": "lifecycle", "rollback": "lifecycle", "uninstall": "lifecycle",
           "metrics": "diagnostics", "optimize": "diagnostics"}
COMMAND_MODULES = {name: name for name in MODULES} | GROUPED | {
    "build-cache": "build_cache", "policy": "policy", "adopt": "adoption",
    "refresh": "continuity", "migrate": "migration",
}
PROTOCOLS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
MAX_FRAME = 64 * 1024
MAX_RESULT = 256 * 1024
EXAMPLE = [
    {
        "id": "EXPORT-01", "title": "Export filtered orders as CSV", "status": "backlog",
        "parentId": None, "blockedBy": [],
        "acceptance": "Apply a status filter, export CSV, and verify only matching rows.",
        "source": "example", "url": None, "milestone": "Reporting",
    },
    {
        "id": "EXPORT-01.1", "title": "Verify CSV reflects the selected filter", "status": "backlog",
        "parentId": "EXPORT-01", "blockedBy": [],
        "acceptance": "Use matching and nonmatching orders and check the downloaded rows.",
        "source": "example", "url": None, "milestone": "Reporting",
    },
]
TOOLS = {
    **operational.TOOLS,
    "search": ("Search the approved local index for literal project text.", {
        "query": {"type": "string", "minLength": 1, "maxLength": 256},
    }),
    "status": ("Read a summary of this project's local delivery cards.", {}),
    "packet": ("Read one exact parent slice and its blockers.", {
        "id": {"type": "string", "minLength": 1, "maxLength": 80},
    }),
}


def _root(path):
    root = Path(path).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Root must be an existing directory.")
    return root


def _available_tools(root):
    if root is None:
        return set(TOOLS)
    features = enabled_features(root)
    settings = read_preferences(root / ".delivery-kit" / "preferences.json")
    if settings and settings["mcp"] == "off":
        return set()
    names = set(operational.TOOLS)
    if "knowledge" in features:
        names.add("search")
    if not {"knowledge", "context"} <= features:
        names.discard("search_knowledge")
    if "kanban" in features:
        names.update(("status", "packet"))
    return names


def _tool_call(root, params, session=None):
    if root is None or not initialized(root):
        raise ValueError("Launch MCP with an explicitly approved, initialized project root.")
    name = params.get("name")
    if not isinstance(name, str) or name not in _available_tools(root):
        raise ValueError("Unknown read-only tool.")
    args = params.get("arguments", {})
    properties = TOOLS[name][1]
    required = set(properties) - operational.OPTIONAL.get(name, set())
    if not isinstance(args, dict) or not required <= set(args) <= set(properties):
        raise ValueError("Supply only the documented tool arguments.")
    for key, value in args.items():
        specification = properties[key]
        if specification["type"] == "integer":
            if type(value) is not int or not specification["minimum"] <= value <= specification["maximum"]:
                raise ValueError(f"Invalid argument: {key}.")
            continue
        if not isinstance(value, str) or not value.strip() or len(value) > specification["maxLength"]:
            raise ValueError(f"Invalid argument: {key}.")
    if name in operational.TOOLS:
        if name == "get_index_health" and "context" not in enabled_features(root):
            return {"status": "disabled"}
        return operational.query(root, name, args, model_dir=os.environ.get("TEAMSTAQ_MODEL_DIR"), session=session)
    if name == "search":
        knowledge = importlib.import_module("knowledge")
        return knowledge.search(root, args["query"], limit=5)
    state = read_state(root)
    return summary(state) if name == "status" else packet(state, args["id"])


def _tool_catalog(root=None):
    available = _available_tools(root)
    return [
        {
            "name": name, "description": description,
            "inputSchema": {
                "type": "object", "properties": properties, "required": [k for k in properties if k not in operational.OPTIONAL.get(name, ())],
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": True, "openWorldHint": False},
        }
        for name, (description, properties) in TOOLS.items() if name in available
    ]


def _write_message(message):
    payload = json.dumps(message, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    sys.stdout.buffer.write(payload + b"\n")
    sys.stdout.buffer.flush()


def _error(request_id, code, message):
    _write_message({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}})


def _connection_id(root):
    """Identify the project and runtime without disclosing its absolute path."""
    digest = hashlib.sha256(os.fsencode(os.path.normcase(str(root.resolve()))))
    digest.update(b"\0" + os.fsencode(os.path.normcase(str(Path(__file__).resolve()))))
    for name in ("kit", "context", "context_store", "context_compiler", "context_decisions", "workflow"):
        digest.update(hashlib.sha256(Path(__file__).with_name(name + ".py").read_bytes()).digest())
    return digest.hexdigest()[:24]


def mcp(root):
    session = {}
    # Capture once. An old process must not inherit a newer identity after an upgrade.
    connection_id = _connection_id(root) if root else None
    while True:
        raw = sys.stdin.buffer.readline(MAX_FRAME + 1)
        if not raw:
            return
        if len(raw) > MAX_FRAME:
            while raw and not raw.endswith(b"\n"):
                raw = sys.stdin.buffer.readline(MAX_FRAME + 1)
            _error(None, -32700, "Request exceeds the size limit.")
            continue
        try:
            message = json.loads(raw)
        except (ValueError, RecursionError):
            _error(None, -32700, "Invalid JSON.")
            continue
        if (
            not isinstance(message, dict)
            or message.get("jsonrpc") != "2.0"
            or not isinstance(message.get("method"), str)
        ):
            _error(None, -32600, "Invalid request.")
            continue
        if "id" not in message:
            continue
        request_id = message["id"]
        if type(request_id) not in (int, str):
            _error(None, -32600, "Invalid request ID.")
            continue
        method = message["method"]
        params = message.get("params", {})
        if not isinstance(params, dict):
            _error(request_id, -32602, "Expected object parameters.")
            continue
        if method == "initialize":
            requested = params.get("protocolVersion")
            result = {
                "protocolVersion": requested if requested in PROTOCOLS else PROTOCOLS[-1],
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "teamstaq", "version": "1.7.0"},
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            try:
                result = {"tools": _tool_catalog(root)}
            except (OSError, ValueError, TypeError):
                _error(request_id, -32603, "Check local project preferences.")
                continue
        elif method == "tools/call":
            try:
                if root is None:
                    result = {
                        "content": [{"type": "text", "text": "Configure an approved project with --root or DELIVERY_KIT_ROOT."}],
                        "isError": True,
                    }
                    _write_message({"jsonrpc": "2.0", "id": request_id, "result": result})
                    continue
                value = _tool_call(root, params, session)
                if params.get("name") == "get_index_health":
                    value = dict(value, connectionId=connection_id)
                data = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
                if len(data.encode("utf-8")) > MAX_RESULT:
                    raise ValueError("Result exceeds the size limit.")
                result = {"content": [{"type": "text", "text": data}], "isError": False}
            except (ImportError, OSError, ValueError, KeyError, TypeError, sqlite3.Error, RecursionError):
                result = {
                    "content": [{"type": "text", "text": "Tool request failed. Check arguments and local project state."}],
                    "isError": True,
                }
        else:
            _error(request_id, -32601, "Unknown method.")
            continue
        _write_message({"jsonrpc": "2.0", "id": request_id, "result": result})


def _forward(argv):
    root_parser = argparse.ArgumentParser(add_help=False)
    root_parser.add_argument("--root", default=".")
    args, remainder = root_parser.parse_known_args(argv[1:])
    root = _root(args.root)
    if argv[0] in GROUPED:
        result = importlib.import_module(GROUPED[argv[0]]).run(root, [argv[0], *remainder])
        return _emit(result)
    features = enabled_features(root)
    if argv[0] == "migrate":
        require_feature(features, "knowledge")
        require_feature(features, "context")
    gate = {"knowledge": "knowledge", "integrations": "kanban",
            "dashboard": "kanban", "evidence": "kanban"}.get(argv[0])
    if gate:
        require_feature(features, gate)
    if argv[0] == "integrations" and "sync" in remainder:
        settings = read_preferences(root / ".delivery-kit" / "preferences.json")
        if settings and (("github" in remainder and settings["github"] != "on") or
                         ("linear" in remainder and settings["tracker"] != "linear")):
            raise ValueError("This integration is disabled in project preferences.")
    module = importlib.import_module(COMMAND_MODULES[argv[0]])
    return _emit(module.run(root, remainder))


def _emit(result):
    if isinstance(result, (dict, list)):
        print(json.dumps(result, indent=2))
        return 0
    return result or 0


def _probe(root):
    """Exercise this trusted runtime only. Never execute a project-provided launch command."""
    import subprocess
    settings = read_preferences(root / ".delivery-kit/preferences.json")
    if not settings or settings["mcp"] != "on":
        return {"status": "disabled"}
    entry = Path(__file__).resolve()
    launcher = ("import sys,runpy;sys.path.insert(0,sys.argv.pop(1));"
                "sys.argv=sys.argv[1:];runpy.run_path(sys.argv[0],run_name='__main__')")
    messages = [{"jsonrpc": "2.0", "id": i, "method": method}
                for i, method in enumerate(("initialize", "tools/list"))]
    payload = "".join(json.dumps(m) + "\n" for m in messages).encode()
    try:
        child = subprocess.run([sys.executable, "-I", "-B", "-c", launcher, str(entry.parent),
                                str(entry), "--root", str(root), "mcp"], input=payload, timeout=15,
                               capture_output=True, check=True)
        hello, catalog = [json.loads(line)["result"] for line in child.stdout.splitlines()]
        tools = {row["name"] for row in catalog["tools"]}
        if hello["serverInfo"]["name"] == "teamstaq" and tools == _available_tools(root):
            return {"status": "verified", "tools": len(tools)}
    except (subprocess.SubprocessError, ValueError, OSError, KeyError, TypeError):
        pass
    return {"status": "failed"}


def _doctor(root):
    import adoption
    import continuity
    import diagnostics
    import instructions
    import lifecycle
    import policy

    def audit(path):
        plan = instructions.analyze(instructions.snapshot(path), read_preferences(path / ".delivery-kit/preferences.json"))
        return {key: len(plan[key]) for key in ("omitted", "review", "semanticReview")}

    result = {"python": ".".join(map(str, sys.version_info[:3])), "initialized": initialized(root),
              "optionalCommands": {tool: bool(shutil.which(tool)) for tool in ("git", "gh", "graphrag")},
              "modules": {name: importlib.util.find_spec(name) is not None
                          for name in (*COMMAND_MODULES.values(), "handoff")}}
    for key, check in (("instructions", audit), ("operations", diagnostics.health), ("policy", policy.load),
                       ("installation", lifecycle.health), ("continuity", continuity.health),
                       ("profile", adoption.profile), ("routing", check_routing)):
        try:
            result[key] = check(root)
        except (ValueError, OSError, TypeError, KeyError, sqlite3.Error) as exc:
            result[key] = {"error": type(exc).__name__}
    result["needsAttention"] = any(isinstance(v, dict) and "error" in v for v in result.values()) or bool(
        result["instructions"].get("review") or result["installation"].get("drift")
        or result["installation"].get("interrupted") or result["continuity"].get("pending")
        or result["operations"].get("issues") or not result["initialized"])
    return result


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        if argv and argv[0] in COMMAND_MODULES:
            return _forward(argv)
        cli = argparse.ArgumentParser(description=__doc__)
        cli.add_argument("--root", default=".", help="existing target project directory")
        parsers = cli.add_subparsers(dest="command", required=True)
        for command, help_text in (
            ("init", "initialize local state without overwriting existing state"),
            ("doctor", "check local runtime and optional dependencies"),
            ("mcp", "serve project-scoped read-only tools over stdio"),
        ):
            parsers.add_parser(command, help=help_text)
        parsers.choices["doctor"].add_argument("--probe-mcp", action="store_true",
                                              help="probe this runtime over isolated local stdio")
        parsers.choices["doctor"].add_argument("--chat-id", help="compare connectionId from this chat's TeamStaq get_index_health")
        seed = parsers.choices["init"].add_mutually_exclusive_group()
        seed.add_argument("--empty", action="store_true", help="start empty (default)")
        seed.add_argument("--demo", action="store_true", help="seed the worked example in new state")
        for command in COMMAND_MODULES:
            parsers.add_parser(command, help=f"run {command}")
        register(parsers)
        parsers.choices["handoff"].epilog = (
            "For evidence-aware plans, see handoff preview --help or handoff reconcile --help."
        )
        # Accept --root both before the command and after it.
        root_parser = argparse.ArgumentParser(add_help=False)
        root_parser.add_argument("--root")
        options, commands = root_parser.parse_known_args(argv)
        if len(commands) > 2 and commands[0] == "handoff" and commands[1] in ("preview", "reconcile"):
            return importlib.import_module("handoff").run(_root(options.root or "."), commands[1:])
        if commands and commands[0] in COMMAND_MODULES:
            forward = commands
            if options.root is not None:
                forward = [commands[0], "--root", options.root, *commands[1:]]
            return _forward(forward)
        args = cli.parse_args(commands)
        if args.command == "mcp":
            root_path = options.root or os.environ.get("DELIVERY_KIT_ROOT")
            if root_path and not Path(root_path).is_absolute():
                raise ValueError("Use an absolute approved project path for MCP.")
            mcp(_root(root_path) if root_path else None)
            return 0
        root = _root(options.root or ".")
        if args.command == "init":
            features = enabled_features(root)
            import adoption
            if adoption.profile(root) is None:
                profile = os.environ.get("TEAMSTAQ_SETUP_DISCOVERY")
                adoption.apply(root, json.loads(profile) if profile else None)
            example = args.demo and {"planning", "kanban"} <= features
            with locked_state(root) as state:
                new = not initialized(root)
                if new and example:
                    state["issues"].extend(EXAMPLE)
            if operational.defaults(root):
                try:
                    operational.initialize(root)
                except (sqlite3.Error, ValueError, OSError) as exc:
                    print(f"Local context unavailable ({exc}). Read project Markdown directly.", file=sys.stderr)
            result = {"initialized": True, "exampleAdded": new and example}
        elif args.command == "doctor":
            result = _doctor(root)
            if args.chat_id is not None:
                if result["operations"].get("preferences", {}).get("mcp") != "on":
                    raise ValueError("Chat check requires saved MCP opt-in.")
                if args.chat_id != _connection_id(root):
                    raise ValueError("MCP identity mismatch. Check the project and reconnect TeamStaq. "
                                     "If stale, fully quit and restart Codex, reopen the same chat and retry.")
                result["chatIdentity"] = "matched"
            if args.probe_mcp:
                result["stdio"] = _probe(root)
                if result["stdio"]["status"] == "failed":
                    result["needsAttention"] = True
        else:
            result = execute(root, args)
        if args.command == "intake":
            print(json.dumps(result, separators=(",", ":")))
            return 0 if result["ready"] else 2
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 2 if args.command == "start" and not result["started"] else 0
    except (ImportError, OSError, ValueError, KeyError, TypeError, sqlite3.Error) as exc:
        print(f"TeamStaq: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        sys.exit("Python 3.10 or newer is required.")
    sys.exit(main())
