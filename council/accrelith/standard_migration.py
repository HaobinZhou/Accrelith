"""Bind an existing Obsidian vault; replace a legacy database only after verifying its Markdown export."""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from . import standard_index
from .standard_human_note import write_note
from .standard_vault import Vault, note, parse_note
from .standards import encode, sha
from .store import FreezeError, atomic_write, file_lock, ordinary_file


def migrate(library, destination, *, review_host=False):
    root = Path(destination).expanduser().resolve(strict=True)
    if not (root / ".obsidian").is_dir():
        raise FreezeError("Choose the root of an existing Obsidian vault")
    library.directory.mkdir(parents=True, exist_ok=True)
    config = library.directory / "vault.local.json"
    with file_lock(library.directory / ".vault-write.lock"):
        configured = ordinary_file(config, 32000)
        if configured and Path(json.loads(configured)["vault"]) != root:
            raise FreezeError("This installation is already bound to another vault")
        vault = Vault(root / "Standards")
        vault.root.mkdir(exist_ok=True)
        old, requests, assets = [], [], []
        legacy = False
        if library.path.exists():
            if library.path.is_symlink():
                raise FreezeError("Refusing to migrate a linked registry")
            uri = library.path.absolute().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as db:
                db.row_factory = sqlite3.Row
                db.execute("BEGIN")
                tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                legacy = "requests" in tables
                if legacy:
                    old = [dict(r) for r in db.execute("SELECT * FROM revisions ORDER BY id,version")]
                    requests = [dict(r) for r in db.execute("SELECT * FROM requests")]
                    assets = list(db.execute("SELECT digest,content FROM assets"))
                elif "meta" not in tables:
                    raise FreezeError("Unrecognized registry schema; migration requires review")
        events = {}
        for receipt in requests:
            result = json.loads(receipt["receipt"])
            if result["changed"]:
                events[result["id"], result["version"]] = receipt
        parents, last = {}, {}
        existing, issues, _ = vault.records()
        if issues:
            raise FreezeError("Vault history needs review before import")
        existing = {(r["id"], r["version"]): r for r in existing}
        labels = {}
        for row in old:
            body = json.loads(row["body"])
            prior = existing.get((row["id"], row["version"]))
            if prior and (
                prior["body"] != body
                or prior["state"] != row["state"]
                or prior["created"] != row["created"]
                or prior["authority"] != (json.loads(row["authority"]) if row["authority"] else None)
            ):
                raise FreezeError("Existing vault revision differs from the legacy record")
            for name, spec in body.get("assets", {}).items():
                labels[spec["sha256"]] = f"{body['title']} · {name} 工具"
        for digest, data in assets:
            vault.pin(digest, data, labels.get(digest))
        for row in old:
            identifier, version = row["id"], row["version"]
            body = json.loads(row["body"])
            raw = note(body)
            receipt = events.get((identifier, version))
            event = {
                "id": identifier,
                "version": version,
                "state": row["state"],
                "created": row["created"],
                "authority": json.loads(row["authority"]) if row["authority"] else None,
                "parent": parents.get(identifier),
                "merged_into": json.loads(row["merged_into"]) if row["merged_into"] else None,
                "content_sha256": sha(raw),
                "when": body["when"],
                "request_id": receipt["id"] if receipt else f"legacy-{identifier}-{version}",
                "request_fingerprint": receipt["fingerprint"] if receipt else sha(raw),
            }
            parents[identifier] = vault.publish(event, raw)
            last[identifier] = (row["state"], raw)
        for receipt in requests:
            vault.remember(receipt["id"], receipt["fingerprint"], json.loads(receipt["receipt"]))
        rows, issues, witnesses = vault.records()
        if issues:
            raise FreezeError("Vault history needs review before binding: " + str(issues)[:1000])
        observed = {(r["id"], r["version"]): r for r in rows}
        for row in old:
            current = observed.get((row["id"], row["version"]))
            if (
                not current
                or current["body"] != json.loads(row["body"])
                or current["state"] != row["state"]
                or current["created"] != row["created"]
                or current["authority"] != (json.loads(row["authority"]) if row["authority"] else None)
            ):
                raise FreezeError("Vault verification failed; legacy database kept")
        for digest, data in assets:
            if vault.asset(digest) != data:
                raise FreezeError("Asset verification failed; legacy database kept")
        for identifier, (state, raw) in last.items():
            title = parse_note(raw)["title"]
            draft = vault.draft(identifier, title, body=parse_note(raw))
            if state in {"active", "proposed"} and not draft.exists():
                draft.parent.mkdir(parents=True, exist_ok=True)
                atomic_write(draft, write_note(vault, identifier, parse_note(raw), base_digest=sha(raw)))
        # Readers fail closed during the switch. A retry reuses the immutable files if interrupted.
        values, problems, signature = standard_index.build(rows, issues, witnesses, str(vault.root))
        descriptor, filename = tempfile.mkstemp(dir=library.directory, prefix=".verified-index-")
        os.close(descriptor)
        tmp = Path(filename)
        try:
            with closing(
                standard_index.database(values, problems, witnesses, str(vault.root), signature)
            ) as src:
                with closing(sqlite3.connect(tmp)) as disk:
                    src.backup(disk)
                    if disk.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise FreezeError("Could not verify rebuilt index")
            owner = (
                review_host or legacy or (configured and json.loads(configured).get("publish_reviews", False))
            )
            atomic_write(
                config, (encode({"vault": str(root), "publish_reviews": bool(owner)}) + "\n").encode()
            )
            os.replace(tmp, library.path)
        finally:
            tmp.unlink(missing_ok=True)
        return {
            "vault": str(root),
            "folder": str(vault.root),
            "imported_revisions": len(old),
            "verified_assets": len(assets),
            "indexed_revisions": len(rows),
            "legacy_replaced": legacy,
        }
