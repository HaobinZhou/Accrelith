"""Threaded messages on Protocol editions and temporary Obsidian discussion drafts."""

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import yaml

from .project_transaction import atomic_write, safe_destination
from .protocol_review import bound_vault
from .standard_properties import header
from .standard_vault import LIMIT, MAINTENANCE, read, safe_dir
from .store import FreezeError, file_lock, request_fingerprint, require_text

OPTIONAL_ANCHOR_FIELDS = ("quote_start", "quote_ranges", "quote_ambiguous")


@dataclass(frozen=True)
class Comments:
    folder: Path
    identifier: str
    kind: str = "protocol"

    @property
    def anchor_fields(self):
        owner = ("council_protocol", "protocol_edition")
        if self.kind == "discussion":
            owner = ("council_discussion",)
        return (*owner, "content_sha256", "section", "quote")

    def message(self, path):
        props, body = header(read(path))
        if props.get("council_" + self.kind) != self.identifier:
            raise FreezeError(f"Comment belongs to a different {self.kind}: {path.name}")
        created = props.get("created", "")
        if isinstance(created, datetime):
            created = created.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        return {
            "id": path.stem, "reply_to": props.get("reply_to"), "author": props.get("author", "researcher"),
            "created": created, "text": body.strip(),
            **{key: props[key] for key in self.anchor_fields},
            **{key: props[key] for key in OPTIONAL_ANCHOR_FIELDS if key in props},
        }

    def list(self):
        notes = (self.message(path) for path in self.folder.glob("*.md"))
        return sorted(notes, key=lambda item: (item["created"], item["id"]))

    def reply(self, comment_id, text):
        """Caller holds the vault write lock. Reuse the parent anchor even after a draft changes."""
        if not comment_id or "/" in comment_id or "\\" in comment_id:
            raise FreezeError(f"Use the comment ID returned by {self.kind} comments")
        text = require_text(text, "reply", LIMIT)
        # Identical delivery to the same parent is a retry, even from a different Codex session.
        key = request_fingerprint(self.kind + "-reply", [self.identifier, comment_id, text])
        parent = self.message(safe_destination(self.folder, comment_id + ".md"))
        target = safe_destination(self.folder, "reply-" + key + ".md")
        if target.exists():
            previous = self.message(target)
            if (previous["reply_to"], previous["author"], previous["text"]) != (comment_id, "codex", text):
                raise FreezeError("The saved reply has been edited. Read the thread before replying.")
            return previous
        props = {key: parent[key] for key in self.anchor_fields}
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
        return self.message(target)


def comment_folder(library, protocol_id):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,95}", protocol_id):
        raise FreezeError("Invalid Protocol ID")
    folder = bound_vault(library)
    for part in ("Protocols", MAINTENANCE, "评论", protocol_id):
        folder = safe_dir(folder / part)
    return folder


def list_comments(library, protocol_id):
    return Comments(comment_folder(library, protocol_id), protocol_id).list()


def reply(library, protocol_id, comment_id, text):
    with file_lock(library.directory / ".vault-write.lock"):
        return Comments(comment_folder(library, protocol_id), protocol_id).reply(comment_id, text)
