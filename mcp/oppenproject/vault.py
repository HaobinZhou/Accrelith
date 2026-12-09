"""Read the current contents of Accrelith's bound Obsidian vault."""

import base64
import codecs
import json
import os
import stat
import time
from pathlib import Path, PurePosixPath
from urllib.parse import urlencode

from accrelith.store import FreezeError, ordinary_file

from .catalog import AccessDenied, open_beneath, relative_parts

TEXT = {".md", ".base", ".canvas", ".json", ".txt", ".csv", ".tsv", ".svg", ".yaml", ".yml"}
CHUNK = 256 * 1024


class Vault:
    def __init__(self, settings):
        try:
            raw = ordinary_file(settings.vault_binding, 32 * 1024)
            root = json.loads(raw or b"{}").get("vault")
            if not isinstance(root, str) or not Path(root).is_absolute():
                raise ValueError
            self.root = Path(root)
            with open_beneath(self.root, directory=True) as fd:
                st = os.fstat(fd)
                self.identity = (st.st_dev, st.st_ino)
            with open_beneath(self.root, ".obsidian", directory=True, expected_root=self.identity):
                pass
        except (OSError, ValueError, TypeError, AttributeError, FreezeError) as exc:
            raise ValueError("The bound Obsidian vault is unavailable; check its binding.") from exc
        self.excluded = [settings.state_dir, *(Path(p) for p in settings.exclude_roots)]
        self.path(".")

    def path(self, value):
        parts = relative_parts(value)
        if any(p.startswith(".") for p in parts) or any(
            self.root.joinpath(*parts).is_relative_to(excluded) for excluded in self.excluded
        ):
            raise AccessDenied("This path is outside the visible vault contents.")
        return "/".join(parts) or "."

    def url(self, path):
        return "obsidian://open?" + urlencode({"vault": self.root.name, "file": path})

    def entries(self, folder):
        folder = self.path(folder)
        with open_beneath(self.root, folder, directory=True, expected_root=self.identity) as fd:
            directory = self.root / folder if os.name == "nt" else fd
            with os.scandir(directory) as entries:
                for entry in entries:
                    try:
                        path = self.path(str(PurePosixPath(folder) / entry.name))
                        st = entry.stat(follow_symlinks=False)
                    except (AccessDenied, OSError):
                        continue
                    if getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                        continue
                    if stat.S_ISDIR(st.st_mode):
                        yield {"path": path, "kind": "directory"}
                    elif stat.S_ISREG(st.st_mode) and st.st_nlink == 1:
                        yield {"path": path, "kind": "file", "size": st.st_size}

    def list_files(self, path, offset, limit):
        if offset < 0 or not 1 <= limit <= 500:
            raise ValueError("Use a nonnegative offset and a limit of 1–500.")
        rows = sorted(self.entries(path), key=lambda r: (r["kind"], r["path"]))
        end = offset + limit
        return {
            "vault": self.root.name,
            "entries": rows[offset:end],
            "total": len(rows),
            "next_offset": end if end < len(rows) else None,
        }

    def read(self, path, offset, length):
        path = self.path(path)
        if offset < 0 or not 1 <= length <= CHUNK:
            raise ValueError("Use a nonnegative byte offset and a length of 1–262144.")
        with open_beneath(self.root, path, expected_root=self.identity) as fd:
            st = os.fstat(fd)
            os.lseek(fd, offset, os.SEEK_SET)
            data = os.read(fd, length)
            encoding = "base64"
            if Path(path).suffix.lower() in TEXT:
                decoder = codecs.getincrementaldecoder("utf-8")()
                try:
                    content = decoder.decode(data, final=offset + len(data) >= st.st_size)
                    tail, _ = decoder.getstate()
                    if tail and len(tail) == len(data):
                        # A requested chunk can be shorter than a single UTF-8 character.
                        for _ in range(3):
                            extra = os.read(fd, 1)
                            data += extra
                            content += decoder.decode(extra, final=not extra)
                            if not decoder.getstate()[0]:
                                break
                    else:
                        data = data[: len(data) - len(tail)]
                    encoding = "utf-8"
                except UnicodeDecodeError:
                    pass
            if encoding == "base64":
                content = base64.b64encode(data).decode("ascii")
            after = os.fstat(fd)
            if (st.st_size, st.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError("File changed during read; retry.")
        end = offset + len(data)
        return {
            "id": path,
            "path": path,
            "url": self.url(path),
            "encoding": encoding,
            "content": content,
            "size": st.st_size,
            "offset": offset,
            "next_offset": end if end < st.st_size else None,
        }

    def search(self, query, folder, limit):
        term = query.strip().casefold()
        if not 1 <= len(term) <= 1024 or not 1 <= limit <= 100:
            raise ValueError("Supply a search term of 1–1024 characters and a limit of 1–100.")
        folders = [self.path(folder)]
        hits = []
        deadline = time.monotonic() + 10
        examined = 0
        while folders:
            current = folders.pop()
            for row in sorted(self.entries(current), key=lambda r: r["path"]):
                examined += 1
                if examined > 10000 or time.monotonic() >= deadline:
                    return {"results": hits, "truncated": True}
                path = row["path"]
                if row["kind"] == "directory":
                    folders.append(path)
                    continue
                match = term in path.casefold()
                snippet = ""
                if Path(path).suffix.lower() in TEXT:
                    try:
                        with open_beneath(self.root, path, expected_root=self.identity) as fd:
                            decoder = codecs.getincrementaldecoder("utf-8")("replace")
                            overlap = ""
                            while True:
                                if time.monotonic() >= deadline:
                                    return {"results": hits, "truncated": True}
                                block = os.read(fd, 65536)
                                text = overlap + decoder.decode(block, final=not block)
                                position = text.casefold().find(term)
                                if position >= 0:
                                    snippet = text[max(0, position - 60) : position + 180].strip()
                                    match = True
                                    break
                                if not block:
                                    break
                                overlap = text[-len(term) :]
                    except (AccessDenied, OSError):
                        continue
                if match:
                    hits.append(
                        {
                            "id": path,
                            "title": Path(path).stem,
                            "path": path,
                            "url": self.url(path),
                            "snippet": snippet,
                        }
                    )
                    if len(hits) == limit:
                        return {"results": hits, "truncated": True}
        return {"results": hits, "truncated": False}
