"""Local-only desktop editing on the designated vault host. Uses its existing Council process."""

from __future__ import annotations

import json
import logging
import os
import socket
import socketserver
import stat
import threading
from pathlib import Path

from .project import unique_object
from .standard_catalog import edit, entry, inventory
from .standards import encode, sha
from .store import FreezeError

MAX_REQUEST = 256 * 1024
LOG = logging.getLogger(__name__)


def action(library, vault, request):
    if not library.configured or Path(vault).resolve() != library.vault.root.parent.resolve():
        raise FreezeError("插件所在的 Vault 与此 Council 绑定的 Vault 不一致")
    if not isinstance(request, dict) or not isinstance(request.get("action"), str):
        raise FreezeError("无效的操作请求")
    if request["action"] in {"projects", "contracts", "contract"}:
        from .evidence_contracts import checked, project_bindings
        from .registry import Registry

        projects = Registry(library.directory.parent)
        if request["action"] == "projects":
            return [{"id": p["id"], "name": p["name"]} for p in projects.read() if p["enabled"]]
        root = Path(projects.project(request["project_id"])["root"])
        bindings = project_bindings(root)
        if request["action"] == "contracts":
            return bindings
        binding = request["binding"]
        if binding not in bindings:
            raise FreezeError("项目内的关联已变化，请重新打开")
        if binding["role"] == "Protocol":
            from .project_registry import Registry as ProjectRegistry
            from .protocol_editions import edition

            ref, text = edition(ProjectRegistry(root), binding["scope"], binding["version"])
            return {
                **ref,
                "title": ref["id"] + " · " + ref["edition"],
                "number": ref["version"],
                "text": text,
            }
        ref = {k: binding[k] for k in ("question_id", "version", "text_sha256")}
        return checked(root, ref)
    if request["action"] == "inventory":
        return inventory(library)
    if request["action"] == "status":
        return entry(library, request["id"])
    if not library.review_host:
        raise FreezeError("请在负责确认的 Council 主机操作")
    from .standard_review import refresh

    result = edit(library, request)
    refresh(library)
    return result


def socket_path(vault):
    path = vault.resolve() / ".obsidian" / ".council-standards.sock"
    if len(os.fsencode(path)) < 100:
        return path
    private = Path("/tmp") / f"council-{os.getuid()}-{sha(os.fsencode(vault.resolve()))[:16]}"
    private.mkdir(mode=0o700, exist_ok=True)
    info = private.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise FreezeError("本地编辑器通信目录权限异常")
    return private / "editor.sock"


def serve(library, stop):
    if not hasattr(socket, "AF_UNIX") or os.name == "nt":
        return
    vault = library.vault.root.parent.resolve()
    path = socket_path(vault)

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(5)
            try:
                raw = self.rfile.readline(MAX_REQUEST + 1)
                if len(raw) > MAX_REQUEST or not raw.endswith(b"\n"):
                    raise ValueError("无效的编辑请求")
                request = json.loads(raw, object_pairs_hook=unique_object)
                response = {"result": action(library, request["vault"], request["request"])}
            except Exception as exc:
                response = {"error": str(exc)}
            try:
                self.wfile.write(encode(response).encode() + b"\n")
            except OSError:
                pass  # The window may have closed.

    if path.exists() or path.is_symlink():
        info = path.lstat()
        if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
            raise FreezeError("本地编辑器通信路径已有其他文件")
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as previous:
            try:
                previous.connect(str(path))
            except ConnectionRefusedError:
                path.unlink()
            else:
                return  # Another instance already serves this vault.
    server = socketserver.ThreadingUnixStreamServer(str(path), Handler)
    os.chmod(path, 0o600)
    server.daemon_threads = True
    server.timeout = 1
    inode = path.stat().st_ino

    def run():
        try:
            while not stop.is_set():
                server.handle_request()
        finally:
            server.server_close()
            if path.exists() and path.lstat().st_ino == inode:
                path.unlink()

    threading.Thread(target=run, name="council-local-vault-editor", daemon=True).start()
