"""One replaceable note per topic. Only quoted passages survive in the conversation."""

import argparse
import json
import re
import sys
import uuid
from pathlib import Path
from urllib.parse import quote, urlencode

from .project_transaction import atomic_write, safe_destination
from .protocol_comments import Comments
from .protocol_review import bound_vault
from .standard_properties import header
from .standard_vault import LIMIT, read, safe_dir, title_part
from .standards import Standards, sha
from .store import FreezeError, file_lock, ordinary_file, require_text

DRAFT = "讨论稿.md"


def draft_path(vault, topic):
    parts = topic.split("/")
    if len(parts) != 2 or any(not p or p != title_part(p) or len(p.encode()) > 240 for p in parts):
        raise FreezeError("Use 'Project/Topic' with two visible Obsidian names of at most 64 characters")
    return safe_destination(vault, f"Discussions/{topic}/{DRAFT}")


def parse_draft(raw):
    props, body = header(raw)
    identifier = props.get("council_discussion")
    if not isinstance(identifier, str) or not re.fullmatch(r"d-[0-9a-f]{32}", identifier):
        raise FreezeError("Expected an Accrelith discussion draft")
    return identifier, body


def summary(vault, path, raw):
    relative = path.relative_to(vault).as_posix()
    query = urlencode({"vault": vault.name, "file": relative}, quote_via=quote)
    return {
        "topic": path.parent.relative_to(vault / "Discussions").as_posix(),
        "vault_file": str(path), "sha256": sha(raw), "obsidian_uri": "obsidian://open?" + query,
    }


def topics(library):
    vault = bound_vault(library)
    root = safe_dir(vault / "Discussions")
    result = []
    for path in sorted(root.glob("*/*/" + DRAFT)):
        note = safe_destination(vault, path.relative_to(vault).as_posix())
        raw = read(note)
        parse_draft(raw)
        result.append(summary(vault, note, raw))
    return result


def save(library, topic, body, *, previous=None):
    vault = bound_vault(library)
    require_text(body, "draft", LIMIT)
    body = body.replace("\r\n", "\n").strip("\n") + "\n"
    with file_lock(library.directory / ".vault-write.lock"):
        path = draft_path(vault, topic)
        old = ordinary_file(path, LIMIT)
        if old is None:
            if previous is not None:
                raise FreezeError("This discussion no longer exists")
            if path.parent.exists():
                raise FreezeError("Choose a new topic. Its folder is already in use.")
            front = f"---\ncouncil_discussion: d-{uuid.uuid4().hex}\n---\n\n"
        else:
            _, existing = parse_draft(old)
            if existing == body:
                return summary(vault, path, old)
            if previous != sha(old):
                raise FreezeError("Read the discussion before updating it. Current SHA-256 " + sha(old))
            # Preserve any extra Obsidian properties the researcher added.
            front = old.decode("utf-8-sig").replace("\r\n", "\n").removesuffix(existing)
        raw = (front + body).encode()
        if len(raw) > LIMIT:
            raise FreezeError("The discussion draft exceeds the maximum note size")
        if old is None:
            path.parent.mkdir(parents=True)
        atomic_write(path, raw)
        return summary(vault, path, raw)


def inspect_topic(library, topic, *, comments_only=False):
    vault = bound_vault(library)
    path = draft_path(vault, topic)
    raw = read(path)
    identifier, body = parse_draft(raw)
    notes = Comments(safe_dir(path.parent / "评论"), identifier, "discussion").list()
    if comments_only:
        return notes
    return {**summary(vault, path, raw), "body": body, "comments": notes}


def reply(library, topic, comment_id, text):
    with file_lock(library.directory / ".vault-write.lock"):
        path = draft_path(bound_vault(library), topic)
        identifier, _ = parse_draft(read(path))
        return Comments(safe_dir(path.parent / "评论"), identifier, "discussion").reply(comment_id, text)


def main(argv=None):
    cli = argparse.ArgumentParser(prog="accrelith-project discussion", description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("list", help="Find active discussions and their Obsidian links")
    for action in ("start", "read", "update", "comments", "reply"):
        cmd = commands.add_parser(action)
        cmd.add_argument("topic", help="Project/Topic in the bound vault")
        if action in ("start", "update"):
            cmd.add_argument("--input", type=Path, help="Markdown body only (default: stdin)")
        if action == "update":
            cmd.add_argument("--previous", required=True, help="SHA-256 returned by discussion read")
        if action == "reply":
            cmd.add_argument("comment_id")
            cmd.add_argument("--text", help="Reply body (default: stdin)")
    args = cli.parse_args(argv)
    try:
        library = Standards()
        if args.action == "list":
            result = topics(library)
        elif args.action in ("start", "update"):
            body = read(args.input).decode("utf-8-sig") if args.input else sys.stdin.read()
            result = save(library, args.topic, body, previous=getattr(args, "previous", None))
        elif args.action == "reply":
            text = args.text if args.text is not None else sys.stdin.read()
            result = reply(library, args.topic, args.comment_id, text)
        else:
            result = inspect_topic(library, args.topic, comments_only=args.action == "comments")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (FreezeError, OSError, ValueError, KeyError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 2
