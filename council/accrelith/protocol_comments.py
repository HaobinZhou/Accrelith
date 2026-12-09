"""Discussion messages in the bound Obsidian vault, one Markdown file per turn."""

import re
from datetime import datetime, timezone

import yaml

from .project_transaction import atomic_write, safe_destination
from .protocol_review import bound_vault
from .standard_properties import header
from .standard_vault import LIMIT, MAINTENANCE, read, safe_dir
from .store import FreezeError, file_lock, request_fingerprint, require_text

ANCHOR_FIELDS = ("council_protocol", "protocol_edition", "content_sha256", "section", "quote")
OPTIONAL_ANCHOR_FIELDS = ("quote_start", "quote_ranges")


def comment_folder(library, protocol_id):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,95}", protocol_id):
        raise FreezeError("Invalid Protocol ID")
    folder = bound_vault(library)
    for part in ("Protocols", MAINTENANCE, "评论", protocol_id):
        folder = safe_dir(folder / part)
    return folder


def message(path, protocol_id):
    props, body = header(read(path))
    if props.get("council_protocol") != protocol_id:
        raise FreezeError(f"Comment belongs to a different Protocol: {path.name}")
    created = props.get("created", "")
    if isinstance(created, datetime):
        created = created.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return {
        "id": path.stem, "reply_to": props.get("reply_to"), "author": props.get("author", "researcher"),
        "created": created, "text": body.strip(),
        **{key: props[key] for key in ANCHOR_FIELDS},
        **{key: props[key] for key in OPTIONAL_ANCHOR_FIELDS if key in props},
    }


def list_comments(library, protocol_id):
    folder = comment_folder(library, protocol_id)
    notes = (message(path, protocol_id) for path in folder.glob("*.md"))
    return sorted(notes, key=lambda item: (item["created"], item["id"]))


def reply(library, protocol_id, comment_id, text):
    folder = comment_folder(library, protocol_id)
    if not comment_id or "/" in comment_id or "\\" in comment_id:
        raise FreezeError("Use the comment ID returned by protocol comments")
    text = require_text(text, "reply", LIMIT)
    # Identical delivery to the same parent is a retry, even from a different Codex session.
    identifier = "reply-" + request_fingerprint("protocol-reply", [protocol_id, comment_id, text])
    with file_lock(library.directory / ".vault-write.lock"):
        parent = message(safe_destination(folder, comment_id + ".md"), protocol_id)
        target = safe_destination(folder, identifier + ".md")
        if target.exists():
            previous = message(target, protocol_id)
            if (previous["reply_to"], previous["author"], previous["text"]) != (comment_id, "codex", text):
                raise FreezeError("The saved reply has been edited. Read the thread before replying.")
            return previous
        props = {key: parent[key] for key in ANCHOR_FIELDS}
        props.update({key: parent[key] for key in OPTIONAL_ANCHOR_FIELDS if key in parent})
        props.update(
            author="codex", reply_to=comment_id,
            created=datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        )
        front = yaml.safe_dump(props, allow_unicode=True, sort_keys=False)
        raw = f"---\n{front}---\n\n{text}\n".encode()
        if len(raw) > LIMIT:
            raise FreezeError("The reply exceeds the maximum comment size")
        atomic_write(target, raw)
        return message(target, protocol_id)
