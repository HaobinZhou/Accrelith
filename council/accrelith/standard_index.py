"""Disposable SQLite search index. Receipts, confirmed Markdown and executable bytes live in the vault."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from .standards import CURRENT, encode, sha
from .store import FreezeError

SCHEMA = """
CREATE TABLE revisions (id TEXT, version INTEGER, state TEXT, body TEXT,
    content_sha256 TEXT, revision_sha256 TEXT, PRIMARY KEY (id,version));
CREATE TABLE issues (id TEXT, body TEXT, reason TEXT);
CREATE TABLE witnesses (id TEXT, digest TEXT, PRIMARY KEY(id,digest));
CREATE TABLE meta (source TEXT, signature TEXT);
"""


def include_bundled(db):
    """Expose the published rule for task lookup, without adding a vault revision or cache entry."""
    from .standard_properties import unpack

    path = Path(__file__).with_name("public_standards") / "STANDARD-WRITING.md"
    raw = path.read_text(encoding="utf-8").encode("utf-8")
    body, metadata = unpack(raw, path.stem)
    version = metadata["发布版本"]
    digest = sha(raw)
    db.execute("CREATE TEMP TABLE bundled AS SELECT * FROM revisions WHERE 0")
    db.execute(
        "INSERT INTO bundled VALUES (?, ?, 'active', ?, ?, ?)",
        (path.stem, version, encode(body), digest, sha(encode([path.stem, version, digest]).encode())),
    )
    db.execute(f"""
        CREATE TEMP VIEW available_standards AS
        SELECT local.*, 'vault' AS source FROM ({CURRENT}) local
        UNION ALL
        SELECT b.*, 'bundled' AS source FROM bundled b
        WHERE NOT EXISTS (SELECT 1 FROM revisions v WHERE v.id=b.id AND v.state!='proposed')
    """)


def open_cache(path):
    if path.is_symlink():
        raise FreezeError("Standards index must be a regular local file")
    if not path.is_file():
        return None
    db = sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)
    try:
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='requests'").fetchone():
            raise FreezeError("Existing authoritative SQLite registry requires standards migrate-vault")
        db.execute("SELECT source, signature FROM meta").fetchone()
    except BaseException:
        db.close()
        raise
    db.row_factory = sqlite3.Row
    return db


def build(rows, issues, witnesses, source):
    values = [
        (r["id"], r["version"], r["state"], encode(r["body"]), r["content_sha256"], r["revision_sha256"])
        for r in rows
    ]
    values.sort(key=lambda r: (r[0], r[1]))
    problems = sorted({(identifier, encode({"when": scope}), reason) for identifier, scope, reason in issues})
    signature = sha(encode([source, values, problems, sorted(witnesses)]).encode())
    return values, problems, signature


def database(values, problems, witnesses, source, signature):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    with db:
        db.executemany("INSERT INTO revisions VALUES (?,?,?,?,?,?)", values)
        db.executemany("INSERT INTO issues VALUES (?,?,?)", problems)
        db.executemany("INSERT INTO witnesses VALUES (?,?)", sorted(witnesses))
        db.execute("INSERT INTO meta VALUES (?,?)", (source, signature))
    return db


def indexed(path: Path, source: str, rows, issues, witnesses):
    try:
        cache = open_cache(path)
    except sqlite3.DatabaseError:
        cache = None
    if cache is not None:
        previous = cache.execute("SELECT source, signature FROM meta").fetchone()
        if previous and previous["source"] == source:
            remembered = {tuple(r) for r in cache.execute("SELECT id,digest FROM witnesses")}
            # A missing confirmed marker on this device can signal a partial sync, never a rollback.
            for identifier in sorted({x[0] for x in remembered - witnesses}):
                issues.append((identifier, {}, "Previously observed confirmation missing; wait for sync"))
            witnesses = witnesses | remembered
        values, problems, signature = build(rows, issues, witnesses, source)
        if (
            previous
            and previous["source"] == source
            and previous["signature"] == signature
            and [tuple(r) for r in cache.execute("SELECT * FROM revisions ORDER BY id,version")] == values
            and [tuple(r) for r in cache.execute("SELECT * FROM issues ORDER BY id,body,reason")] == problems
        ):
            return cache
        cache.close()
    else:
        values, problems, signature = build(rows, issues, witnesses, source)
    db = database(values, problems, witnesses, source, signature)
    if values or problems or witnesses:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(path, timeout=2)) as disk:
                db.backup(disk)
        except (OSError, sqlite3.Error):
            # Another project can match the verified vault using in-memory SQLite.
            pass
    return db
