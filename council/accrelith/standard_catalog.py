"""Vault inventory and reviewed actions used by the Obsidian table and editor."""

from __future__ import annotations

import errno
import json

from .evidence_contracts import CONTRACT_PAGE, LAYER, layer
from .standard_human_note import enabled, write_note
from .standard_properties import header
from .standard_vault import (
    ASSETS,
    HISTORY,
    LIMIT,
    MAINTENANCE,
    MARKER,
    REQUESTS,
    RETIRED,
    REVIEWS,
    STATES,
    describe,
    named,
    parse_note,
    strip_navigation,
    title_part,
)
from .standards import MISSING_DRAFT, encode, execution, fields, key, normalize, sha
from .store import FreezeError, atomic_write, file_lock, ordinary_file


def relative(vault, path):
    return path.relative_to(vault.root.parent).as_posix()


def entry(library, identifier, catalog=None):
    identifier = key(identifier)
    chains, issues = catalog if catalog is not None else library.chains()
    chain = chains.get(identifier, [])
    latest = chain[-1] if chain else None
    current = next((r for r in reversed(chain) if r["state"] != "proposed"), None)
    path = library.vault.draft_files(duplicates=set()).get(
        identifier, library.vault.root / (identifier + ".md")
    )
    data = ordinary_file(path, LIMIT)
    problem = issues.get(identifier, "")
    draft = None
    review = None
    if data is not None and not problem:
        try:
            review = library.preview(identifier, catalog=(chains, issues))
            draft = review["draft"]
        except (FreezeError, ValueError, UnicodeError) as exc:
            problem = str(exc)
    body = draft or (current or latest or {}).get("body", {})
    if not body and data:
        try:
            body = parse_note(strip_navigation(data, identifier))
        except (ValueError, FreezeError):
            pass
    title = body.get("title") or library.vault.shelf(identifier).name.split("（")[0]
    if not chain and data is None and not problem:
        raise FreezeError("找不到这条规范")
    if problem and identifier not in issues:
        state = "工作稿待修正"
    elif problem:
        state = (
            "工作稿缺失"
            if problem == MISSING_DRAFT
            else "版本冲突"
            if "多个已确认分支" in problem
            else "待核对"
        )
    elif current and review and current["state"] == "active" and not review["enabled"]:
        state = "待确认停用"
    elif current and review and current["state"] == "retired" and review["enabled"]:
        state = "待确认启用"
    elif current and current["state"] in {"retired", "merged"}:
        state = "已停用" if current["state"] == "retired" else "已合并"
    elif not current:
        state = "待确认"
    elif review and review["modified"]:
        state = "有未确认修改"
    else:
        state = "生效"
    snapshot = library.vault.snapshot(identifier, current["content_sha256"]) if current else None
    token = sha(
        encode(
            [identifier, latest and latest["revision_sha256"], sha(data) if data else None, problem]
        ).encode()
    )
    category = path.parent.relative_to(library.vault.root).as_posix() if data else "."
    if category.startswith(f"{MAINTENANCE}/{RETIRED}/"):
        category = category.removeprefix(f"{MAINTENANCE}/{RETIRED}/")
    elif category == "." or category.startswith(MAINTENANCE + "/"):
        category = library.vault.category(identifier, body)
    if problem == MISSING_DRAFT:
        previous = library.vault.technical(REVIEWS) / (named(title, identifier) + ".md")
        previous_bytes = ordinary_file(previous, LIMIT)
        if previous_bytes and previous_bytes.startswith(b"---"):
            try:
                props, _ = header(previous_bytes)
                remembered = props.get("领域")
                if props.get("council_id") == identifier and isinstance(remembered, str):
                    library.vault.placement(remembered, title, identifier)
                    category = remembered
            except (ValueError, OSError):
                pass
    first, sep, sub = category.partition("/")
    if first in LAYER.values() and sep:
        category = sub
    confirmed_scope = current["body"]["when"] if current else body.get("when", {})
    return {
        "level": layer(confirmed_scope),
        "level_name": LAYER[layer(confirmed_scope)],
        "category": category,
        "id": identifier,
        "title": title,
        "state": state,
        "problem": problem,
        "effective_version": current["version"]
        if current and current["state"] == "active" and identifier not in issues
        else None,
        "token": token,
        "version": current["version"] if current else None,
        "current": current,
        "body": body,
        "execution": execution(identifier, body),
        "scope": describe(body.get("when", {})),
        "review": review,
        "draft_path": relative(library.vault, path) if data is not None else None,
        "snapshot": relative(library.vault, snapshot) if snapshot else None,
        "review_path": relative(
            library.vault, library.vault.technical(REVIEWS) / (named(title, identifier) + ".md")
        ),
    }


def inventory(library):
    catalog = library.chains()
    identifiers = set(catalog[0]) | set(catalog[1]) | set(library.vault.draft_files(duplicates=set()))
    return [entry(library, identifier, catalog) for identifier in sorted(identifiers)]


def prune_empty(folder, stop):
    """Remove now-empty subject folders, preserving the tier and all other notes."""
    if (
        not folder.is_relative_to(stop)
        or ".." in folder.relative_to(stop).parts
        or not folder.resolve().is_relative_to(stop.resolve())
    ):
        return
    while folder != stop and folder.is_dir() and not folder.is_symlink():
        try:
            folder.rmdir()
        except OSError as error:
            if error.errno in {errno.ENOTEMPTY, errno.EEXIST, errno.ENOENT}:
                break
            raise
        folder = folder.parent


def move(source, dest, *, vault=None):
    if source != dest:
        if dest.exists():
            raise FreezeError(f"目标文件已经存在，请核对 · {dest.name}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        source.rename(dest)
        if vault and source.is_relative_to(vault.root):
            first = source.relative_to(vault.root).parts[0]
            if first in LAYER.values():
                prune_empty(source.parent, vault.root / first)


def edit(library, request):
    identifier = key(request["id"])
    action = request["action"]
    if action == "confirm":
        return library.confirm(identifier, request["token"], via="在 Obsidian 插件中审阅差异并确认此版本")
    with library.writing():
        status = entry(library, identifier)
        if status["token"] != request["token"]:
            raise FreezeError("工作稿或生效版已经变化，请重新打开审阅")
        current, problem = status["current"], status["problem"]
        if problem and not (problem == MISSING_DRAFT and action in {"restore", "retire"}):
            raise FreezeError(problem)
        vault = library.vault
        if action in {"save-human", "save-draft"}:
            if status["state"] == "已合并":
                raise FreezeError("此规范已合并，请编辑目标规范")
            if action == "save-human":
                controls = request["controls"]
                fields(
                    controls,
                    {"enabled", "requirement", "strength", "category"},
                    {"enabled", "requirement", "strength", "category"},
                )
                active = controls["enabled"]
                if type(active) is not bool:
                    raise FreezeError("启用必须是勾选框")
                category = controls["category"]
                body = normalize(
                    {
                        **status["body"],
                        "requirement": controls["requirement"],
                        "strength": controls["strength"],
                    }
                )
            else:
                body = normalize(request["body"])
                category = request.get("category", status["category"])
                active = status["review"]["enabled"] if status["review"] else False
            vault.placement(category, body["title"], identifier, level=layer(body["when"]))
            if category != vault.category(identifier, {k: v for k, v in body.items() if k != "category"}):
                body["category"] = category
            else:
                body.pop("category", None)
            prior = status["review"]
            if (
                prior
                and body == prior["draft"]
                and active == prior["enabled"]
                and category == status["category"]
            ):
                return {"changed": False, "draft_path": status["draft_path"]}
            path = (
                vault.draft(identifier)
                if status["draft_path"]
                else vault.technical(RETIRED) / category / (named(body["title"], identifier) + ".md")
            )
            extra = vault.working(identifier)[2] if path.exists() else {}
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(
                path, write_note(vault, identifier, body, category=category, active=active, extra=extra)
            )
            # Titles changed by Codex follow the managed friendly filename.
            if path.stem == named(status["title"], identifier) and body["title"] != status["title"]:
                target = path.with_name(named(body["title"], identifier) + ".md")
                move(path, target)
                path = target
            return {"changed": True, "draft_path": relative(vault, path)}
        if not current:
            raise FreezeError("此操作需要已有的确认版本")
        raw = vault.snapshot(identifier, current["content_sha256"]).read_bytes()
        body = current["body"]
        if action == "restore":
            if status["draft_path"] or current["state"] != "active":
                raise FreezeError("只可恢复缺失的生效规范工作稿")
            path = vault.placement(status["category"], body["title"], identifier, level=layer(body["when"]))
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(
                path,
                write_note(
                    vault,
                    identifier,
                    body,
                    category=status["category"],
                    base_digest=current["content_sha256"],
                ),
            )
            return {"id": identifier, "version": current["version"], "draft_path": relative(vault, path)}
        if action != "retire" or current["state"] != "active":
            raise FreezeError("只可停用目前生效的规范")
        chain = library._chain(identifier, allow_missing_draft=True)
        authority = {
            "source": "obsidian",
            "instruction": "在 Obsidian 明确确认停用这条规范",
            "review_token": request["token"],
        }
        result = library._save(
            identifier,
            chain,
            "retired",
            body,
            raw,
            authority,
            "obsidian-retire-" + request["token"],
            request["token"],
        )
        if status["draft_path"]:
            path = vault.draft(identifier)
            _, working_body, extra = vault.working(identifier)
            atomic_write(path, write_note(vault, identifier, working_body, active=False, extra=extra))
            move(path, vault.technical(RETIRED) / status["category"] / path.name, vault=vault)
        return result


def organize(library):
    """Organize legacy files, preserving decisions, snapshots and unconfirmed requirements."""
    vault = library.vault
    with file_lock(library.directory / ".native-review.lock"), library.writing():
        rows, problems, seen = library._catalog()
        if problems:
            raise FreezeError("请先核对版本历史后整理文件名")
        latest = {r["id"]: r for r in rows}
        for folder in (HISTORY, ASSETS, REQUESTS, REVIEWS):
            legacy = vault.root / folder
            if legacy.is_dir():
                move(legacy, vault.root / MAINTENANCE / folder)
        for identifier, row in latest.items():
            name = named(row["body"]["title"], identifier)
            old_shelf = vault.shelf(identifier)
            if old_shelf.name == identifier:
                move(old_shelf, old_shelf.with_name(name))
            path = vault.draft(identifier)
            if path.is_file():
                raw = vault.draft_contents(identifier)
                title = parse_note(raw)["title"]
                category = path.parent.relative_to(vault.root).as_posix()
                if category == ".":
                    category = vault.category(identifier, parse_note(raw))
                first = category.split("/")[0]
                target = (
                    vault.placement(category, title, identifier, level=layer(parse_note(raw)["when"]))
                    if first not in {MAINTENANCE, *LAYER.values()}
                    else path
                )
                stored, draft_body, extra = vault.working(identifier)
                active = enabled(stored, row["state"] not in {"retired", "merged"})
                wrapped = write_note(vault, identifier, draft_body, active=active, extra=extra)
                if path.read_bytes() != wrapped:
                    atomic_write(path, wrapped)
                move(path, target)
            review = vault.technical(REVIEWS) / (identifier + ".md")
            if review.is_file():
                move(review, review.with_name(name + ".md"))
        for row in rows:
            identifier, version, digest = row["id"], row["version"], row["content_sha256"]
            path = vault.snapshot(identifier, digest)
            if path.name.startswith("正文-"):
                move(path, path.with_name(f"第 {version} 版 · 规范原文（{digest[:12]}）.md"))
            shelf = vault.shelf(identifier)
            revision = row["revision_sha256"]
            marker = shelf / f"v{version}-{revision}.confirm.md"
            if marker.is_file() and MARKER.fullmatch(marker.name):
                new = shelf / f"第 {version} 版 · {STATES[row['state']]} · 确认记录（{revision[:12]}）.md"
                move(marker, new)
                content = new.read_text(encoding="utf-8").split("\n```json\n", 1)[1]
                target = vault.snapshot(identifier, digest).name
                atomic_write(
                    new,
                    (
                        f"# {row['body']['title']} · 第 {version} 版 · {STATES[row['state']]}\n\n"
                        f"[打开这版正文](<{target}>)\n\n```json\n" + content
                    ).encode(),
                )
            for name, spec in row["body"]["assets"].items():
                digest = spec["sha256"]
                path = vault.asset_path(digest)
                if path.name == digest + ".md":
                    label = title_part(
                        row["body"]["title"] + (" · 一致性核查工具" if name == "check" else " · " + name)
                    )
                    move(path, path.with_name(f"{label}（{digest[:12]}）.md"))
        for path in vault.technical(REQUESTS).glob("*.json"):
            if len(path.stem) == 64:
                record = json.loads(path.read_bytes())
                receipt = record["receipt"]
                if receipt["id"] in latest:
                    label = title_part(latest[receipt["id"]]["body"]["title"])
                    move(
                        path,
                        path.with_name(
                            f"{label} · 第 {receipt['version']} 版操作回执（{path.stem[:12]}）.json"
                        ),
                    )
        actual, errors, witnesses = library._catalog()
        if (
            errors
            or seen != witnesses
            or sorted(rows, key=lambda r: (r["id"], r["version"]))
            != sorted(actual, key=lambda r: (r["id"], r["version"]))
        ):
            raise FreezeError("整理后历史确认校验失败")
        from .standard_review import BASE_NAME, upgrade_base

        upgrade_base(vault.root / BASE_NAME)
        for name in LAYER.values():
            (vault.root / name).mkdir(exist_ok=True)
        page = vault.root / CONTRACT_PAGE
        old = (
            "# 项目证据契约\n\n在笔记工具栏点「查看项目证据契约」，选择项目、实验或产物，"
            "查看其已确认的口径原文和版本。\n"
        )
        if not page.exists() or page.read_text(encoding="utf-8") == old:
            atomic_write(
                page,
                (
                    "---\ncouncil_view: true\n层级: 三级 · 项目证据契约\n领域: 项目与实验\n---\n\n" + old
                ).encode(),
            )
        for row in rows:
            category = vault.category(row["id"], row["body"])
            prune_empty(vault.root / category, vault.root)
            tier = vault.root / LAYER[layer(row["body"]["when"])]
            prune_empty(tier / category, tier)
    return {"standards": len(latest), "verified_revisions": len(rows), "folder": str(vault.root)}
