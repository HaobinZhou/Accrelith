"""Publish a project-authored research Protocol for review in its bound Council vault."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote, urlencode

from .project import unique_object
from .project_transaction import atomic_write, safe_destination
from .standard_activation import context
from .standard_properties import header
from .standard_vault import LIMIT, MAINTENANCE, SHA, frozen, safe_dir, title_part
from .standards import Standards, sha
from .store import FreezeError, file_lock, ordinary_file, require_text


def note_identity(data):
    props, body = header(data)
    identifier = require_text(props.get("council_protocol"), "council_protocol", 96)
    edition = require_text(props.get("protocol_edition"), "protocol_edition", 160)
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", identifier) or not body.strip():
        raise FreezeError("Use a stable lowercase protocol ID and include the research text")
    return identifier, edition


def link_editions(archive, old_hash, new_hash):
    """Record the predecessor before publishing. Readers follow only their displayed head."""
    path = archive.parent / "版本关系.json"
    raw = ordinary_file(path, LIMIT)
    parents = json.loads(raw, object_pairs_hook=unique_object) if raw is not None else {}
    if not isinstance(parents, dict) or not all(
        SHA.fullmatch(child) and (parent is None or isinstance(parent, str) and SHA.fullmatch(parent))
        for child, parent in parents.items()
    ):
        raise FreezeError("Invalid Protocol edition history")
    if new_hash in parents and parents[new_hash] != old_hash:
        raise FreezeError("A previous publication already used this edition. Choose a new review edition.")
    seen = {new_hash}
    ancestor = old_hash
    while ancestor:
        if ancestor in seen:
            raise FreezeError("Circular Protocol edition history")
        seen.add(ancestor)
        ancestor = parents.get(ancestor)
    if old_hash not in parents and not any(p != archive for p in archive.parent.glob("*.md")):
        parents[old_hash] = None
    parents[new_hash] = old_hash
    content = (json.dumps(parents, sort_keys=True, indent=2) + "\n").encode()
    if content != raw:
        atomic_write(path, content)


def bound_vault(library):
    vault = safe_dir(library.vault.root.parent)
    if not library.configured or not (vault / ".obsidian").is_dir():
        raise FreezeError("The bound Council Obsidian vault is unavailable")
    return vault


def publish(project, source, *, project_title=None, previous=None, library=None):
    project = Path(project).resolve(strict=True)
    if context(project, kind="protocol")["domain"] != "research":
        raise FreezeError("Expected a governed research project")
    source = safe_destination(project, source)
    raw = ordinary_file(source, LIMIT)
    if source.suffix != ".md" or raw is None:
        raise FreezeError("Supply the existing project-relative Protocol Markdown")
    identifier, edition = note_identity(raw)
    label = project.name if project_title is None else project_title
    if label != title_part(label) or label.startswith(".") or label == MAINTENANCE:
        raise FreezeError("Use a readable single folder name for the project")
    if source.stem.startswith(".") or re.search(r'[\x00-\x1f\\:*?"<>|#^\[\]]', source.stem):
        raise FreezeError("Use a visible, Obsidian-compatible Protocol filename")

    lib = library if library is not None else Standards()
    vault = bound_vault(lib)
    base = safe_dir(vault / "Protocols")
    target = safe_destination(vault, f"Protocols/{label}/{source.name}")
    with file_lock(lib.directory / ".vault-write.lock"):
        for candidate in base.glob("*/*.md"):
            if candidate == target or candidate.parent.name == MAINTENANCE:
                continue
            checked = safe_destination(vault, candidate.relative_to(vault).as_posix())
            content = ordinary_file(checked, LIMIT)
            if content is None:
                continue
            try:
                existing, _ = note_identity(content)
            except FreezeError:
                continue
            if existing == identifier:
                raise FreezeError(f"Protocol ID already belongs to {candidate.relative_to(vault)}")
        old = ordinary_file(target, LIMIT)
        if old != raw:
            if old is not None:
                old_id, old_edition = note_identity(old)
                if old_id != identifier or old_edition == edition:
                    raise FreezeError("Use the same protocol ID and a new review edition for revised text")
                old_hash = sha(old)
                if previous != old_hash:
                    raise FreezeError(
                        f"Review the current edition before replacing it. Current SHA-256 {old_hash}"
                    )
                history_path = f"Protocols/{MAINTENANCE}/历史版本/{identifier}/{old_hash}.md"
                archive = safe_destination(vault, history_path)
                frozen(archive, old)
                link_editions(archive, old_hash, sha(raw))
            elif previous:
                raise FreezeError("The expected previous publication is missing")
            target.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(target, raw)
    relative = target.relative_to(vault).as_posix()
    query = urlencode({"vault": vault.name, "file": relative}, quote_via=quote)
    return {
        "source": str(source), "vault_file": str(target), "edition": edition, "sha256": sha(raw),
        "obsidian_uri": "obsidian://open?" + query,
    }


def main(argv=None):
    from . import protocol_comments as comments
    from . import protocol_editions as editions

    cli = argparse.ArgumentParser(prog="accrelith-project protocol")
    operations = cli.add_subparsers(dest="operation", required=True)
    command = operations.add_parser("comments", help="Read Protocol comments and reply targets")
    command.add_argument("protocol_id")
    command = operations.add_parser("reply", help="Post a Codex reply under an exact Obsidian comment")
    command.add_argument("protocol_id")
    command.add_argument("comment_id", help="ID of the specific message being answered")
    command.add_argument("--text", help="Reply body (default: read from stdin)")
    command = operations.add_parser("publish")
    command.add_argument("project", type=Path)
    command.add_argument("source", help="Project-relative path of the review manuscript")
    command.add_argument("--project-title", help="Reader-facing project folder in Obsidian")
    command.add_argument("--previous", help="Exact SHA-256 of an earlier edition being replaced")
    for action in ("prepare", "confirm", "current"):
        command = operations.add_parser(action)
        command.add_argument("project", type=Path)
        command.add_argument("--explore", help="Project-relative exploration directory")
        if action == "prepare":
            command.add_argument("source", help="Project-relative working Protocol Markdown")
        if action == "confirm":
            command.add_argument("--revision", type=int, required=True)
            command.add_argument(
                "--token", required=True, help="Exact token returned for the reviewed edition"
            )
            command.add_argument(
                "--instruction", required=True, help="Actual human confirmation in conversation"
            )
    args = cli.parse_args(argv)
    try:
        if args.operation == "comments":
            result = comments.list_comments(Standards(), args.protocol_id)
        elif args.operation == "reply":
            text = args.text if args.text is not None else sys.stdin.read()
            result = comments.reply(Standards(), args.protocol_id, args.comment_id, text)
        elif args.operation == "publish":
            result = publish(
                args.project, args.source, project_title=args.project_title, previous=args.previous
            )
        elif args.operation == "prepare":
            result = editions.prepare(args.project, args.source, args.explore)
        elif args.operation == "confirm":
            result = editions.confirm(
                args.project,
                explore=args.explore,
                revision=args.revision,
                token=args.token,
                instruction=args.instruction,
            )
        else:
            registry = editions.research(args.project)
            effective = editions.edition(registry, args.explore or "main")
            result = effective[0] if effective else None
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (FreezeError, OSError, ValueError, KeyError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 2
