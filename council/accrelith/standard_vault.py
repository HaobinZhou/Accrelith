"""Markdown drafts, content-addressed snapshots and append-only confirmation records in one vault."""

from __future__ import annotations

import base64
import binascii
import json
import re
from pathlib import Path

from .project import unique_object
from .standards import KEY, encode, execution, key, normalize, sha
from .store import FreezeError, atomic_write, ordinary_file

HISTORY = "已确认版本"
ASSETS = "工具快照"
REQUESTS = "操作回执"
REVIEWS = "审阅"
MAINTENANCE = "维护资料"
RETIRED = "已停用工作稿"
DOMAINS = ("通用科研规范", "方法学规范", "项目专用规范", "展示与写作规范", "通用工作规范")
SHA = re.compile(r"[0-9a-f]{64}")
LIMIT = 2 * 1024 * 1024
SETTINGS = "\n## 适用条件与执行设置\n"
STATES = {"active": "生效", "proposed": "待确认", "retired": "停用", "merged": "已合并"}
NAMED_MARKER = re.compile(r"第 ([1-9][0-9]*) 版 · .+ · 确认记录（([0-9a-f]{12})）\.md\Z")
MARKER = re.compile(r"v([1-9][0-9]*)-([0-9a-f]{64})\.confirm\.md\Z")


def read(path, limit=LIMIT):
    data = ordinary_file(path, limit)
    if data is None:
        raise FreezeError(f"待同步或文件缺失: {path.name}")
    return data


def safe_dir(path):
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise FreezeError(f"Expected an ordinary local directory: {path}")
    return path


def frozen(path, data):
    """Publish complete bytes atomically. The content-addressed name never changes meaning."""
    safe_dir(path.parent).mkdir(parents=True, exist_ok=True)
    seen = ordinary_file(path, max(LIMIT, len(data)))
    if seen is None:
        atomic_write(path, data)
    elif seen != data:
        raise FreezeError(f"Conflicting immutable file: {path.name}")


def block(obj):
    return "```json\n" + json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n```\n"


def json_block(text):
    match = re.fullmatch(r"\s*```json\n(.*)\n```\s*", text, flags=re.DOTALL)
    if not match:
        raise FreezeError("保留末尾的 JSON 设置代码块")
    return json.loads(match[1], object_pairs_hook=unique_object)


def title_part(value):
    result = re.sub(r'[\x00-\x1f/\\:*?"<>|#^\[\]]', " ", value).strip(" .")
    return result[:64].strip() or "工作规范"


def subject_parts(category):
    if not isinstance(category, str):
        raise FreezeError("领域需要使用文字名称")
    parts = category.split("/")
    if (
        not 1 <= len(parts) <= 4
        or any(not part or part.startswith(".") or title_part(part) != part for part in parts)
        or parts[0] in {MAINTENANCE, HISTORY, ASSETS, REQUESTS, REVIEWS}
    ):
        raise FreezeError("分类请填写领域名称，可用斜线分隔子领域")
    return parts


def named(title, identifier):
    suffix = f"（{key(identifier)}）"
    budget = 235 - len(suffix.encode())
    label = title_part(title).encode()[:budget].decode("utf-8", "ignore")
    return label + suffix


def identifier_of(path):
    name = path.stem if path.is_file() else path.name
    match = re.search(r"（([A-Za-z0-9][A-Za-z0-9_.-]{0,79})）$", name)
    if match:
        return match[1]
    if path.is_file() and path.suffix == ".md":
        with path.open("rb") as stream:
            header = (
                stream.read(64 * 1024)
                .decode("utf-8-sig", "ignore")
                .replace("\r\n", "\n")
                .split("\n---\n", 1)[0]
            )
            for line in header.splitlines():
                if line.startswith(("council_id: ", "规范编号: ")):
                    return key(line.split(": ", 1)[1].strip("'\""))
    if path.is_file() and path.suffix == ".md":
        with path.open("rb") as stream:
            stream.seek(max(path.stat().st_size - 256, 0))
            tail = stream.read().decode("utf-8", "ignore")
        if match := re.search(r"%% council-standard ([A-Za-z0-9_.-]+) [0-9a-f]{64} %%\s*\Z", tail):
            return key(match[1])
    return name if KEY.fullmatch(name) else None


def navigation(identifier, title=None):
    if title is None:
        return f"[[Standards/{REVIEWS}/{key(identifier)}|查看生效版本、差异与确认]]\n\n".encode()
    label = named(title, identifier)
    return (
        f"---\ncouncil_id: {identifier}\n---\n\n[[Standards/规范总览.base|规范总览]] · "
        f"[[Standards/{MAINTENANCE}/{REVIEWS}/{label}|查看生效版本、差异与确认]]\n\n"
    ).encode()


def strip_navigation(raw, identifier):
    if raw.startswith(navigation(identifier)):
        return raw[len(navigation(identifier)) :]
    match = re.match(
        rb"---\r?\ncouncil_id: ([A-Za-z0-9_.-]+)\r?\n---\r?\n\r?\n"
        rb"\[\[Standards/[^\r\n]+\r?\n\r?\n",
        raw,
    )
    if match and match[1].decode() == identifier:
        return raw[match.end() :]
    return raw


def note(body):
    settings = {k: v for k, v in body.items() if k not in {"title", "requirement"}}
    return (
        f"# {body['title']}\n\n## 工作要求\n\n{body['requirement']}\n" + SETTINGS + "\n" + block(settings)
    ).encode()


def parse_note(raw):
    if raw.lstrip(b"\xef\xbb\xbf").startswith(b"---"):
        from .standard_properties import unpack

        return unpack(raw)[0]
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    prose, sep, settings = text.rpartition(SETTINGS)
    heading, body_sep, requirement = prose.partition("\n\n## 工作要求\n")
    if not sep or not body_sep or not heading.startswith("# ") or "\n" in heading:
        raise FreezeError("规范笔记需要标题、工作要求和适用条件与执行设置")
    options = json_block(settings)
    if not isinstance(options, dict) or {"title", "requirement"} & options.keys():
        raise FreezeError("规范设置无效")
    return normalize({**options, "title": heading[2:], "requirement": requirement.strip()})


def describe(when):
    parts = []
    for k, label in (
        ("domain", "领域"),
        ("workspace", "目录"),
        ("project", "项目"),
        ("kinds", "产物类型"),
        ("methods", "方法"),
    ):
        if val := when.get(k):
            parts.append(f"{label} · " + (" 或 ".join(val) if isinstance(val, list) else val))
    for group in when.get("all_fields", []):
        parts.append("必须含有其中一项 · " + " / ".join(group))
    return parts or ["所有受管项目"]


class Vault:
    def __init__(self, root):
        self.root = safe_dir(Path(root))

    def technical(self, name):
        current = safe_dir(safe_dir(self.root / MAINTENANCE) / name)
        legacy = safe_dir(self.root / name)
        if current.exists() and legacy.exists():
            raise FreezeError(f"重复的维护目录 · {name}")
        return legacy if legacy.exists() else current

    @property
    def history(self):
        return self.technical(HISTORY)

    def draft_files(self, *, duplicates=None):
        result = {}
        root = self.root
        folders = [
            p
            for p in root.glob("*")
            if p.is_dir()
            and not p.name.startswith(".")
            and p.name not in {HISTORY, ASSETS, REQUESTS, REVIEWS, MAINTENANCE}
        ]
        paths = list(root.glob("*.md"))
        for folder in [*folders, self.technical(RETIRED)]:
            safe_dir(folder)
            paths.extend(folder.rglob("*.md"))
        for path in paths:
            if path.is_symlink() or any(
                p.is_symlink() for p in path.parents if p == root or root in p.parents
            ):
                raise FreezeError("工作稿目录包含符号链接")
            if identifier := identifier_of(path):
                if identifier in result and duplicates is not None:
                    duplicates.add(identifier)
                    continue
                if identifier in result:
                    raise FreezeError(f"{identifier} 有重复工作稿，请核对同步文件")
                result[identifier] = path
        return result

    def placement(self, category, title, identifier, *, level=1):
        from .evidence_contracts import LAYER

        parts = subject_parts(category)
        folder = safe_dir(self.root / LAYER[level])
        for part in parts:
            folder = safe_dir(folder / part)
        return folder / (named(title, identifier) + ".md")

    def category(self, identifier, body):
        if body.get("category"):
            return body["category"]
        when = body.get("when", {})
        if when.get("project"):
            return "项目补充规范/" + title_part(Path(when["project"]).name)
        if when.get("methods"):
            methods = when["methods"]
            return title_part(methods[0].upper()) if len(methods) == 1 else "多方法"
        if identifier == "SCI-001":
            return "通用科研规范/数值一致性"
        if body.get("kind") == "preference" and "table" in when.get("kinds", []):
            return "展示与写作规范/表格格式"
        return "通用科研规范" if when.get("domain") == "research" else "通用工作规范"

    def draft(self, identifier, title=None, *, body=None):
        duplicates = set()
        path = self.draft_files(duplicates=duplicates).get(key(identifier))
        if identifier in duplicates:
            raise FreezeError(f"{identifier} 有重复工作稿，请核对同步文件")
        if path:
            return path
        if title:
            from .evidence_contracts import layer

            return self.placement(
                self.category(identifier, body or {}),
                title,
                identifier,
                level=layer((body or {}).get("when", {})),
            )
        return self.root / (identifier + ".md")

    def working(self, identifier):
        from .standard_human_note import read_note
        from .standard_properties import header, unpack

        raw = read(self.draft(identifier))
        content = strip_navigation(raw, identifier)
        if content.startswith(b"---") or content.startswith(b"\xef\xbb\xbf---"):
            props, text = header(content)
            if "启用" in props or "强度" in props:
                body, extra = read_note(self, identifier, props, text)
            else:
                body, extra = unpack(content, identifier)
        else:
            body, extra = parse_note(content), {}
        return raw, body, extra

    def draft_contents(self, identifier):
        from .standard_properties import render

        raw, body, _ = self.working(identifier)
        content = strip_navigation(raw, identifier)
        if content.startswith((b"---", b"\xef\xbb\xbf---")):
            return render(body, identifier)
        return content

    def shelf(self, identifier, title=None):
        key(identifier)
        found = [p for p in self.history.glob("*") if p.is_dir() and identifier_of(p) == identifier]
        if len(found) > 1:
            raise FreezeError(f"{identifier} 有重复版本目录，请检查同步状态")
        return safe_dir(
            found[0] if found else self.history / (named(title, identifier) if title else identifier)
        )

    def setting_snapshot(self, identifier, digest):
        if not SHA.fullmatch(digest):
            raise FreezeError("执行设置指纹无效")
        return safe_dir(self.technical("待确认设置") / key(identifier)) / f"执行设置（{digest}）.md"

    def snapshot(self, identifier, digest, version=None):
        if not isinstance(digest, str) or not SHA.fullmatch(digest):
            raise FreezeError("Invalid Markdown snapshot digest")
        folder = self.shelf(identifier)
        old = folder / ("正文-" + digest + ".md")
        found = list(folder.glob(f"*规范原文（{digest[:12]}）.md"))
        if len(found) > 1:
            raise FreezeError("Duplicate Markdown snapshot")
        if found:
            return found[0]
        return (
            old
            if old.exists() or version is None
            else folder / f"第 {version} 版 · 规范原文（{digest[:12]}）.md"
        )

    def asset_path(self, digest, label=None):
        if not SHA.fullmatch(digest):
            raise FreezeError("Invalid asset digest")
        directory = self.technical(ASSETS)
        found = list(directory.glob(f"*（{digest[:12]}）.md"))
        if len(found) > 1:
            raise FreezeError("Duplicate asset snapshot")
        old = directory / (digest + ".md")
        if found:
            return found[0]
        return old if old.exists() or not label else directory / f"{title_part(label)}（{digest[:12]}）.md"

    def pin(self, digest, data, label=None):
        if sha(data) != digest:
            raise FreezeError("Asset missing or digest differs")
        frozen(
            self.asset_path(digest, label),
            b"# " + digest.encode() + b"\n\n```base64\n" + base64.b64encode(data) + b"\n```\n",
        )

    def asset(self, digest):
        raw = read(self.asset_path(digest), 6 * 1024 * 1024)
        match = re.fullmatch(rb"# [0-9a-f]{64}\n\n```base64\n([A-Za-z0-9+/=]*)\n```\n", raw)
        try:
            data = base64.b64decode(match[1], validate=True) if match else None
        except binascii.Error:
            data = None
        if data is None or sha(data) != digest:
            raise FreezeError("Pinned asset unavailable or corrupted")
        return data

    def publish(self, event, raw):
        identifier = key(event["id"])
        digest = sha(encode(event).encode())
        self.shelf(identifier, parse_note(raw)["title"]).mkdir(parents=True, exist_ok=True)
        target = self.snapshot(identifier, event["content_sha256"], event["version"])
        if sha(raw) != event["content_sha256"]:
            raise FreezeError("Confirmation and Markdown differ")
        frozen(target, raw)
        folder = self.shelf(identifier)
        old_marker = folder / f"v{event['version']}-{digest}.confirm.md"
        marker = (
            old_marker
            if old_marker.exists()
            else folder
            / f"第 {event['version']} 版 · {STATES[event['state']]} · 确认记录（{digest[:12]}）.md"
        )
        text = (
            f"# {parse_note(raw)['title']} · 第 {event['version']} 版 · {STATES[event['state']]}\n\n"
            f"[打开这版正文](<{target.name}>)\n\n" + block(event)
        )
        if marker.exists():
            previous = read(marker).decode()
            if json_block(previous[previous.index("\n```json\n") :]) != event:
                raise FreezeError("Conflicting confirmation record")
        else:
            frozen(marker, text.encode())
        return digest

    def inspect(self, identifier):
        """Verify the full immutable graph, including branches retained after a human choice."""
        shelf = self.shelf(identifier)
        local, reasons, scopes, seen = [], [], [], set()
        for path in sorted(p for p in shelf.glob("*.md") if ".confirm" in p.name or "确认记录" in p.name):
            try:
                match = MARKER.fullmatch(path.name) or NAMED_MARKER.fullmatch(path.name)
                text = read(path).decode()
                index = text.index("\n```json\n")
                event = json_block(text[index:])
                digest = sha(encode(event).encode())
                if (
                    not match
                    or not digest.startswith(match[2])
                    or event["id"] != identifier
                    or type(event["version"]) is not int
                    or event["version"] != int(match[1])
                    or event["state"] not in ("active", "proposed", "retired", "merged")
                ):
                    raise FreezeError("确认记录指纹或文件名不一致")
                seen.add((identifier, digest))
                scope = event["when"]
                scopes.append(scope)
                raw = read(self.snapshot(identifier, event["content_sha256"]))
                body = parse_note(raw)
                if sha(raw) != event["content_sha256"] or body["when"] != scope:
                    raise FreezeError("确认记录与正文指纹或适用条件不一致")
                local.append({**event, "revision_sha256": digest, "body": body})
            except (OSError, ValueError, KeyError, TypeError, FreezeError) as exc:
                reasons.append(str(exc))
                if not match or not any(d.startswith(match[2]) for _, d in seen):
                    scopes.append({})
        mapping = {row["revision_sha256"]: row for row in local}
        referenced = set()
        for row in local:
            parents = ([row["parent"]] if row["parent"] else []) + row.get("other_parents", [])
            if any(parent not in mapping for parent in parents):
                reasons.append("上游确认版本尚未同步")
                continue
            if row["version"] != 1 + max((mapping[d]["version"] for d in parents), default=0):
                reasons.append("确认记录的上游版本号不一致")
            referenced.update(parents)
        heads = sorted(set(mapping) - referenced)
        return mapping, heads, scopes, reasons, seen

    def records(self):
        """Expose the chosen history. Block incomplete or competing chains per standard."""
        rows, issues, seen = [], [], set()
        if not safe_dir(self.history).exists():
            return rows, issues, seen
        for shelf in sorted(self.history.iterdir()):
            if shelf.name.startswith("."):
                continue
            identifier = identifier_of(shelf)
            if not identifier:
                raise FreezeError("Invalid standard history directory")
            mapping, heads, scopes, reasons, observed = self.inspect(identifier)
            seen.update(observed)
            if len(heads) > 1:
                reasons.append("版本冲突：存在多个已确认分支，请核对并选择版本")
            chain = []
            if len(heads) == 1 and not reasons:
                digest = heads[0]
                while digest:
                    row = mapping[digest]
                    chain.append(row)
                    digest = row["parent"]
                effective = next((r for r in chain if r["state"] != "proposed"), None)
                if effective and effective["state"] == "active":
                    check = execution(identifier, effective["body"]).get("asset")
                    if check:
                        asset = effective["body"]["assets"][check]
                        try:
                            self.asset(asset["sha256"])
                        except (OSError, FreezeError) as exc:
                            reasons.append(str(exc))
            if reasons:
                issues.extend(
                    (identifier, scope, " / ".join(dict.fromkeys(reasons))) for scope in scopes or [{}]
                )
            else:
                rows.extend(reversed(chain))
        return rows, issues, seen

    def receipt(self, request_id):
        directory = self.technical(REQUESTS)
        digest = sha(request_id.encode())
        found = list(directory.glob(f"*（{digest[:12]}）.json"))
        if len(found) > 1 or (found and json.loads(read(found[0]))["request_id"] != request_id):
            raise FreezeError("Duplicate operation receipt")
        return found[0] if found else directory / (digest + ".json")

    def remember(self, request_id, fingerprint, result):
        path = self.receipt(request_id)
        if not path.exists():
            shelf = self.shelf(result["id"])
            label = title_part(shelf.name.split("（")[0])
            path = path.with_name(
                f"{label} · 第 {result['version']} 版操作回执（{sha(request_id.encode())[:12]}）.json"
            )
        frozen(
            path,
            encode({"request_id": request_id, "fingerprint": fingerprint, "receipt": result}).encode(),
        )
        return result
