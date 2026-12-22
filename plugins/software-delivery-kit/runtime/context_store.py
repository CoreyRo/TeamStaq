"""Local SQLite index of explicitly reviewed project sources."""

import json
import os
import re
import sqlite3
import stat
from collections import defaultdict, deque
from pathlib import Path

from preferences import skill_mirror_target

from knowledge import MAX_BYTES, MAX_FILES, check_budget, index_limits, checked_path, fingerprint, root_path, source_exclusion, source_identity
from storage import prepare_state_directory, state_directory


SCHEMA_VERSION = 2
SCHEMA = """
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY, path TEXT UNIQUE NOT NULL, key TEXT UNIQUE NOT NULL,
    hash TEXT NOT NULL, version TEXT NOT NULL, authority INTEGER NOT NULL, stamp TEXT
);
CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    text TEXT NOT NULL, start_line INTEGER NOT NULL, end_line INTEGER NOT NULL, hash TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS chunks_document ON chunks(document_id);
CREATE INDEX IF NOT EXISTS chunks_hash ON chunks(hash);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(text, content='chunks', content_rowid='id');
CREATE TRIGGER IF NOT EXISTS chunks_insert AFTER INSERT ON chunks BEGIN
    INSERT INTO chunks_fts(rowid, text) VALUES (new.id, new.text);
END;
CREATE TRIGGER IF NOT EXISTS chunks_delete AFTER DELETE ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, text) VALUES ('delete', old.id, old.text);
END;
CREATE TRIGGER IF NOT EXISTS chunks_update AFTER UPDATE OF text ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, text) VALUES ('delete', old.id, old.text);
    INSERT INTO chunks_fts(rowid, text) VALUES (new.id, new.text);
END;
CREATE TABLE IF NOT EXISTS skills (
    id TEXT PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS rules (
    id TEXT PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    roles TEXT NOT NULL, triggers TEXT NOT NULL, mandatory INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
    id TEXT PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS relationships (
    source TEXT NOT NULL REFERENCES documents(key) ON DELETE CASCADE ON UPDATE CASCADE,
    target TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('requires', 'related', 'supersedes')),
    PRIMARY KEY(source, target, kind)
);
CREATE TABLE IF NOT EXISTS embeddings (
    hash TEXT NOT NULL, model TEXT NOT NULL, vector BLOB NOT NULL, PRIMARY KEY(hash, model)
);
CREATE TABLE IF NOT EXISTS retrieval_cache (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS metrics (data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS checkpoints (id TEXT PRIMARY KEY, data TEXT NOT NULL);
PRAGMA user_version = 2;
COMMIT;
"""

LIST_FIELDS = {"roles", "triggers", "requires", "related", "supersedes"}
SCALAR_FIELDS = {"id", "name", "type", "kind", "version", "authority", "mandatory"}


def connect(root, readonly=False):
    base = root_path(root)
    state = state_directory(base)
    if not readonly:
        state = prepare_state_directory(base)
    path = checked_path(state, "context.db")
    for suffix in ("", "-journal", "-wal", "-shm"):
        candidate = checked_path(state, "context.db" + suffix)
        if candidate.exists():
            info = candidate.stat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Context database files must be private regular files.")
    uri = path.as_uri() + ("?mode=ro" if readonly else "?mode=rwc")
    db = sqlite3.connect(uri, uri=True)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0 and not readonly:
            if db.execute("SELECT name FROM sqlite_master LIMIT 1").fetchone():
                raise ValueError("Existing context database has an unsupported schema.")
            db.executescript(SCHEMA)
        elif version == 1 and not readonly:
            with db:
                db.execute("BEGIN IMMEDIATE")
                if db.execute("PRAGMA user_version").fetchone()[0] == 1:
                    db.execute("ALTER TABLE documents ADD COLUMN stamp TEXT")
                    db.execute("PRAGMA user_version=2")
                    db.execute("DELETE FROM retrieval_cache")
        elif version != SCHEMA_VERSION:
            raise ValueError("Context database has an unsupported schema version.")
        if readonly:
            db.execute("PRAGMA query_only=ON")
        return db
    except Exception:
        db.close()
        raise


def approved_path(base, candidate):
    relative = Path(candidate)
    parts = relative.parts
    if len(parts) == 4 and parts[:2] == (".agents", "skills") and parts[-1] == "SKILL.md" and ".." not in parts:
        parent = checked_path(base, Path(*parts[:2]))
        try:
            mirror = skill_mirror_target(base, parent / parts[2])
        except FileNotFoundError:
            mirror = None
        if mirror is not None:
            candidate = mirror.relative_to(base) / parts[-1]
    path = checked_path(base, candidate)
    relative = path.relative_to(base)
    parts = relative.parts
    if (parts[:2] == (".delivery-kit", "adopted") and len(parts) == 3
            and re.fullmatch(r"[0-9a-f]{64}\.txt", parts[2])):
        return path
    agents_doc = parts[:2] == (".agents", "skills") and len(parts) >= 4 and path.suffix.casefold() == ".md"
    codex_skill = len(parts) == 4 and parts[:2] == (".codex", "skills") and parts[-1] == "SKILL.md"
    if agents_doc or codex_skill:
        # The explicit documentation exception does not waive the remaining source filters.
        scope = relative.__class__(*parts[2:])
    else:
        scope = relative
    if source_exclusion(scope):
        raise ValueError("Path is outside the supported context source scope.")
    return path


def file_stamp(info):
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError("Context sources must be private regular files.")
    if info.st_size > MAX_BYTES:
        raise ValueError("Context source exceeds text limits.")
    return (info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_ino)


def source_stamp(path):
    info = path.lstat()
    file_stamp(info)
    return json.dumps(source_identity(path, info))


def read_source(path):
    before = file_stamp(path.lstat())
    with path.open("rb") as stream:
        opened = file_stamp(os.fstat(stream.fileno()))
        # Windows path stat and descriptor stat can use different ctime semantics.
        if opened[:2] != before[:2] or opened[3] != before[3]:
            raise ValueError("Context source changed during indexing.")
        data = stream.read(MAX_BYTES + 1)
        if file_stamp(os.fstat(stream.fileno())) != opened:
            raise ValueError("Context source changed during indexing.")
    if file_stamp(path.lstat()) != before:
        raise ValueError("Context source changed during indexing.")
    if len(data) > MAX_BYTES or b"\0" in data:
        raise ValueError("Context source exceeds text limits.")
    return data.decode("utf-8-sig")


def scalar(value):
    value = value.strip()
    if value.startswith('"'):
        match = re.fullmatch(r'("(?:[^"\\]|\\.)*")(?:\s+#.*)?', value)
        if not match:
            raise ValueError("Malformed quoted context metadata.")
        return json.loads(match.group(1))
    if value.startswith("'"):
        match = re.fullmatch(r"('(?:[^']|'')*')(?:\s+#.*)?", value)
        if not match:
            raise ValueError("Malformed quoted context metadata.")
        return match.group(1)[1:-1].replace("''", "'")
    # Strip YAML inline comments only when preceded by whitespace.
    value = value.split(" #", 1)[0].strip()
    if (not value or value[0] in "!&*|>{[" or any(c in value for c in "[]{}")
            or re.search(r":\s", value)):
        raise ValueError("Unsupported context metadata scalar.")
    return value


def metadata_list(value):
    value = value.strip()
    if not value or value.startswith("#"):
        return []
    inline = re.fullmatch(r"\[(.*)\](?:\s+#.*)?", value)
    if inline:
        items = inline.group(1).split(",")
        if len(items) == 1 and not items[0].strip():
            return []
        return [scalar(item) for item in items]
    return [scalar(value)] if value else []


def frontmatter(text):
    """Read a restricted, flat frontmatter subset; never evaluate YAML tags or objects."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, 0
    recognized = LIST_FIELDS | SCALAR_FIELDS
    field_hint = re.compile(r"^\s*([a-z_]+)(?=\s*:|\s|$)", re.IGNORECASE)
    try:
        end = next(number for number in range(1, len(lines)) if lines[number].strip() == "---")
    except StopIteration:
        if any((match := field_hint.match(line)) and match.group(1).casefold() in recognized
               for line in lines[1:]):
            raise ValueError("Unclosed context metadata block.")
        return {}, 0
    metadata = {}
    active_list = None
    known_field = False
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = re.fullmatch(r"\s*-\s+(.+)", line)
        if item and active_list:
            metadata[active_list].append(scalar(item.group(1)))
            continue
        field = re.fullmatch(r"([a-z_]+):\s*(.*)", line)
        active_list = None
        if not field:
            match = field_hint.match(line)
            if match and match.group(1).casefold() in recognized:
                raise ValueError("Malformed context metadata field.")
            if known_field and (line[0].isspace() or line.startswith("-")):
                raise ValueError("Unsupported nested context metadata.")
            continue
        name, value = field.groups()
        if name in recognized:
            if name in metadata:
                raise ValueError("Duplicate context metadata field.")
            known_field = True
        else:
            known_field = False
        if name in LIST_FIELDS:
            metadata[name] = metadata_list(value)
            if not value or value.startswith("#"):
                active_list = name
        elif name in SCALAR_FIELDS:
            metadata[name] = scalar(value)
    return metadata, end + 1 if metadata else 0


def document_metadata(relative, text):
    kernel = relative in {"AGENTS.override.md", "AGENTS.md", "AGENTS.software-delivery-kit.md"}
    meta, body_start = frontmatter(text) if relative.lower().endswith(".md") and not kernel else ({}, 0)
    parts = relative.split("/")
    inferred_skill = len(parts) == 4 and parts[:2] in ([".agents", "skills"], [".codex", "skills"]) and parts[-1] == "SKILL.md"
    kind = meta.get("type", meta.get("kind", ""))
    if kernel:
        kind = "rule"
        meta["mandatory"] = "true"
        default_authority = 110 if relative == "AGENTS.override.md" else 100 if relative == "AGENTS.md" else 90
    elif inferred_skill or kind == "skill":
        kind, default_authority = "skill", 50
    elif kind == "rule" or any(field in meta for field in ("roles", "triggers", "mandatory")):
        kind, default_authority = "rule", 80
    elif kind == "decision":
        default_authority = 40
    else:
        default_authority = 10
    key = meta.get("id") or (meta.get("name") if kind == "skill" else None)
    key = key or (parts[2] if inferred_skill else relative)
    authority = int(meta.get("authority", default_authority))
    mandatory = str(meta.get("mandatory", "false")).casefold()
    if mandatory not in {"true", "false"}:
        raise ValueError("Mandatory metadata must be true or false.")
    if mandatory == "true" and kind != "rule":
        raise ValueError("Mandatory context metadata must identify a rule.")
    return {
        "key": key, "kind": kind, "version": meta.get("version") or fingerprint(text),
        "authority": authority, "roles": meta.get("roles", []), "triggers": meta.get("triggers", []),
        "mandatory": int(mandatory == "true"), "body_start": body_start,
        "relationships": [(target, name) for name in ("requires", "related", "supersedes")
                          for target in meta.get(name, [])],
    }


def passages(text, body_start):
    """Keep bounded line ranges while retaining stable hashes for unchanged passages."""
    lines = text.splitlines()
    start = body_start
    size = 0
    for number in range(body_start, len(lines)):
        line = lines[number]
        boundary = line.startswith("#") or number - start >= 40 or size + len(line) > 4000
        if boundary and number > start:
            content = "\n".join(lines[start:number])
            if content.strip():
                yield content, start + 1, number, fingerprint(content)
            start, size = number, 0
        size += len(line) + 1
    if start < len(lines):
        content = "\n".join(lines[start:])
        if content.strip():
            yield content, start + 1, len(lines), fingerprint(content)


def index_passages(db, document_id, text, body_start):
    previous = defaultdict(deque)
    for row in db.execute("SELECT id, hash FROM chunks WHERE document_id=? ORDER BY start_line", (document_id,)):
        previous[row["hash"]].append(row["id"])
    for content, start, end, digest in passages(text, body_start):
        if previous[digest]:
            chunk_id = previous[digest].popleft()
            db.execute("UPDATE chunks SET start_line=?,end_line=? WHERE id=?", (start, end, chunk_id))
        else:
            db.execute("INSERT INTO chunks(document_id,text,start_line,end_line,hash) VALUES (?,?,?,?,?)",
                       (document_id, content, start, end, digest))
    db.executemany("DELETE FROM chunks WHERE id=?", [(chunk_id,) for ids in previous.values() for chunk_id in ids])


def index_metadata(db, document_id, meta):
    key = meta["key"]
    for table in ("skills", "rules", "decisions"):
        db.execute(f"DELETE FROM {table} WHERE document_id=?", (document_id,))
    db.execute("DELETE FROM relationships WHERE source=?", (key,))
    if meta["kind"] == "rule":
        db.execute("INSERT INTO rules VALUES (?,?,?,?,?)", (key, document_id, json.dumps(meta["roles"]),
                   json.dumps(meta["triggers"]), meta["mandatory"]))
    elif meta["kind"] in {"skill", "decision"}:
        table = "skills" if meta["kind"] == "skill" else "decisions"
        db.execute(f"INSERT INTO {table} VALUES (?,?)", (key, document_id))
    db.executemany("INSERT OR IGNORE INTO relationships VALUES (?,?,?)",
                   [(key, target, kind) for target, kind in meta["relationships"]])


def governed_paths(db):
    """Verify every rule, routed procedure and possible required dependency."""
    return {row[0] for row in db.execute("""
        SELECT path FROM documents
        WHERE id IN (SELECT document_id FROM rules UNION SELECT document_id FROM skills)
           OR key IN (SELECT target FROM relationships WHERE kind='requires')
           OR path = '.agents/skills/slice-operations/references/close.md'
    """)}


def sync(db, root, paths, *, verify_all=True):
    """Replace the reviewed allowlist transactionally, retaining unchanged passage identities."""
    base = root_path(root)
    paths = list(paths)
    if len(paths) > MAX_FILES:
        raise ValueError(f"Supply at most {MAX_FILES} reviewed files.")
    current = {}
    limits = index_limits(base)
    total = 0
    for candidate in paths:
        path = approved_path(base, candidate)
        if path.exists():
            stamp = source_stamp(path)
            size = path.stat().st_size
            total += size
            check_budget(limits, len(paths), size, total)
            current[path.relative_to(base).as_posix()] = (path, stamp)
    changed = reused = 0
    with db:
        db.execute("BEGIN IMMEDIATE")
        old = {row["path"]: row for row in db.execute("SELECT * FROM documents")}
        governed = set() if verify_all else governed_paths(db)
        removed = old.keys() - current.keys()
        db.executemany("DELETE FROM documents WHERE id=?", [(old[path]["id"],) for path in removed])
        for relative, (path, stamp) in current.items():
            existing = old.get(relative)
            if not verify_all and relative not in governed and existing and existing["stamp"] == stamp:
                reused += 1
                continue
            text = read_source(path)
            if stamp != source_stamp(path):
                raise ValueError("Context source changed during synchronization.")
            digest = fingerprint(text)
            if existing and existing["hash"] == digest and existing["stamp"] is not None:
                if existing["stamp"] != stamp:
                    db.execute("UPDATE documents SET stamp=? WHERE id=?", (stamp, existing["id"]))
                reused += 1
                continue
            meta = document_metadata(relative, text)
            fields = (meta["key"], digest, meta["version"], meta["authority"], stamp)
            if existing:
                document_id = existing["id"]
                db.execute("UPDATE documents SET key=?,hash=?,version=?,authority=?,stamp=? WHERE id=?",
                           (*fields, document_id))
            else:
                document_id = db.execute(
                    "INSERT INTO documents(path,key,hash,version,authority,stamp) VALUES (?,?,?,?,?,?)",
                    (relative, *fields),
                ).lastrowid
            index_passages(db, document_id, text, meta["body_start"])
            index_metadata(db, document_id, meta)
            changed += 1
        if changed or removed:
            db.execute("DELETE FROM retrieval_cache")
            db.execute("DELETE FROM embeddings WHERE hash NOT IN (SELECT hash FROM chunks)")
    return {"indexed": len(current), "changed": changed, "reused": reused, "removed": len(removed)}


def stale(db, root):
    base = root_path(root)
    changed = []
    for row in db.execute("SELECT path, hash, stamp FROM documents ORDER BY path"):
        try:
            path = approved_path(base, row["path"])
            # A migrated index must reparse sources once under the current metadata schema.
            if row["stamp"] is None:
                changed.append(row["path"])
                continue
            stamp = source_stamp(path)
            if stamp == row["stamp"]:
                continue
            contents = read_source(path)
            if stamp == source_stamp(path) and fingerprint(contents) == row["hash"]:
                continue
        except (OSError, ValueError):
            pass
        changed.append(row["path"])
    return changed


def match_expression(query):
    if not isinstance(query, str) or not query.strip() or len(query) > 500:
        raise ValueError("Supply a nonempty query of at most 500 characters.")
    terms = re.findall(r"\w+", query, flags=re.UNICODE)
    return " OR ".join(f'"{term}"' for term in dict.fromkeys(terms))


def ranked_hits(db, query, limit, marker=None):
    """Rank literal query terms with FTS5; user input cannot inject MATCH syntax."""
    expression = match_expression(query)
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100.")
    if not expression:
        return []
    return db.execute(
        "SELECT rowid, CASE WHEN ? IS NOT NULL THEN highlight(chunks_fts,0,?,'') END "
        "FROM chunks_fts WHERE chunks_fts MATCH ? ORDER BY rank,rowid LIMIT ?",
        (marker, marker, expression, limit),
    )


def search(db, query, limit=20):
    return [row[0] for row in ranked_hits(db, query, limit)]
