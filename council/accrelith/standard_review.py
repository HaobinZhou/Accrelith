"""Obsidian review notes and a native Bases table derived from verified Markdown."""

from __future__ import annotations

import json
import logging
import re
import threading

from .evidence_contracts import CONTRACT_PAGE, LAYER, layer
from .standard_catalog import entry, inventory
from .standard_vault import LIMIT, REVIEWS, identifier_of
from .standards import Standards
from .store import FreezeError, atomic_write, file_lock, ordinary_file

CHECKBOX = "- [ ] 确认眼前这一版"
FIELDS = {"title": "标题", "requirement": "文字描述", "strength": "强度", "category": "领域"}
LEVEL = {"required": "强制", "default": "默认偏好", "advisory": "建议"}
LOG = logging.getLogger(__name__)


def literal(value):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2)
    longest = max((len(m[0]) for m in re.finditer(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}text\n{text}\n{fence}"


BASE_NAME = "规范总览.base"
BASE = """filters:
  and:
    - 'file.inFolder("Standards/维护资料/审阅")'
    - 'council_view == true'
properties:
  file.name:
    displayName: 规范名称
views:
  - type: table
    name: 使用中
    filters:
      and:
        - '状态 != "已停用"'
        - '状态 != "已合并"'
    order: [file.name, 领域, 状态, 生效版本, 强度, 适用范围, 工作稿, 确认原文]
  - type: table
    name: 已停用
    filters:
      or:
        - '状态 == "已停用"'
        - '状态 == "已合并"'
    order: [file.name, 领域, 状态, 最近确认版本, 确认原文]
  - type: table
    name: 全部规范
    order: [file.name, 领域, 状态, 生效版本, 最近确认版本, 强度, 适用范围, 工作稿]
"""


def upgrade_base(path):
    """Extend the human's existing views once, preserving their sorting, filters and column choices."""
    import yaml

    data = yaml.safe_load(path.read_text(encoding="utf-8") if path.exists() else BASE)
    changed = not path.exists()
    views = data["views"]
    page = f"Standards/{CONTRACT_PAGE}"
    folder = 'file.inFolder("Standards/维护资料/审阅")'
    global_conditions = data.get("filters", {}).get("and", [])
    if folder in global_conditions:
        global_conditions[global_conditions.index(folder)] = {"or": [folder, f'file.path == "{page}"']}
        changed = True
    for view in views:
        name = view.get("name")
        if name == "三级 · 项目补充规范":
            view["name"] = LAYER[3]
            changed = True
        if name in {"使用中", "已停用", "全部规范"} and "层级" not in view.get("order", []):
            view.setdefault("order", []).insert(1, "层级")
            changed = True
        if name in {"使用中", "全部规范", "已停用", *LAYER.values()} and "适用范围" in view.get("order", []):
            view["order"].remove("适用范围")
            changed = True
        if name in {"使用中", "全部规范"}:
            filters = view.setdefault("filters", {})
            exclude = f'file.path != "{page}"'
            if exclude not in filters.get("and", []):
                view["filters"] = {"and": [*([filters] if filters else []), exclude]}
                changed = True
    for name in LAYER.values():
        if not any(v.get("name") == name for v in views):
            views.append(
                {
                    "type": "table",
                    "name": name,
                    "filters": {"and": [f'层级 == "{name}"', '状态 != "已停用"', '状态 != "已合并"']},
                    "order": ["file.name", "领域", "状态", "生效版本", "工作稿"],
                }
            )
            changed = True
    if changed:
        atomic_write(path, yaml.safe_dump(data, allow_unicode=True, sort_keys=False).encode())


def wikilink(path, label=None):
    return "[[" + path.removesuffix(".md") + ("|" + label if label else "") + "]]"


def field_text(field, value):
    if value is None:
        return "未设置"
    if field == "strength":
        return LEVEL[value]
    return value


def render(status):
    current, review = status["current"], status["review"]
    body, state = status["body"], status["state"]
    effective = current["body"] if current else body
    props = {
        "council_view": True,
        "council_id": status["id"],
        "层级": status["level_name"],
        "领域": status["category"],
        "状态": state,
        "生效版本": status["effective_version"],
        "最近确认版本": status["version"],
        "强度": LEVEL.get(effective.get("strength")),
    }
    links = [wikilink("Standards/" + BASE_NAME, "规范总览")]
    for slot, label in (("draft_path", "工作稿"), ("snapshot", "确认原文")):
        if path := status.get(slot):
            props[label] = wikilink(path)
            links.append(wikilink(path, label))
    header = (
        "---\n"
        + "".join(f"{k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in props.items() if v is not None)
        + "---"
    )
    version = f" · 最近确认 v{current['version']}" if current else ""
    lines = [header, "# " + status["title"], "**" + state + version + "**", " · ".join(links)]
    if status["problem"]:
        lines += [status["problem"]]
        if state == "工作稿缺失":
            lines += [
                "在插件中选择「恢复工作稿」可恢复上次确认的原文。选择「停用规范」可结束这条规范的使用。"
            ]
    if "requirement" in body:
        lines += ["## 工作要求", literal(body["requirement"])]
    if review and review["modified"] and state in {"有未确认修改", "待确认", "待确认停用", "待确认启用"}:
        draft_level = layer(review["draft"]["when"])
        if min(status["level"], draft_level) < 3:
            lines += ["## 全局规范变更", LAYER[draft_level] + " · " + "；".join(review["scope"])]
            if evidence := review.get("proposal_review"):
                lines += ["现行规范的缺口", literal(evidence["gap"])]
                lines += ["对其他项目的影响", literal(evidence["impact"])]
        if current:
            if review["enabled"] != (current["state"] == "active"):
                lines += ["### 启用", "此次工作稿 · " + ("启用" if review["enabled"] else "停用")]
            for field, label in FIELDS.items():
                old, new = current["body"].get(field), review["draft"].get(field)
                if old != new:
                    lines += [
                        "### " + label,
                        "上次确认",
                        literal(field_text(field, old)),
                        "此次工作稿",
                        literal(field_text(field, new)),
                    ]
        lines += [
            "## 确认",
            f"{CHECKBOX}（v{review['next_version']}）  \n<!-- council-review {review['token']} -->",
        ]
    elif current:
        lines.append(f"已确认内容指纹 · `{current['content_sha256']}`")
    return ("\n\n".join(lines) + "\n").encode()


def approved(markdown):
    # Only the native task marker on the exact, fully rendered reviewed note is actionable.
    prefix, sep, tail = markdown.rpartition(("\n" + CHECKBOX + "（v").encode())
    return prefix + sep.replace(b"- [ ]", b"- [x]") + tail if sep else None


def refresh(library):
    directory = library.vault.technical(REVIEWS)
    updated, confirmations = [], []
    library.directory.mkdir(parents=True, exist_ok=True)
    with file_lock(library.directory / ".native-review.lock"):
        directory.mkdir(parents=True, exist_ok=True)
        view = library.vault.root / BASE_NAME
        if not view.exists():
            upgrade_base(view)
        expected_paths = set()
        for status in inventory(library):
            identifier = status["id"]
            out = library.vault.root.parent / status["review_path"]
            expected_paths.add(out)
            old = ordinary_file(out, LIMIT)
            expected = render(status)
            candidate = old.replace(b"\r\n", b"\n") if old else None
            if candidate and candidate == approved(expected) and status["review"]:
                try:
                    confirmations.append(library.confirm(identifier, status["review"]["token"]))
                except FreezeError:
                    pass  # Concurrent sync or publication invalidated the rendered approval.
                expected = render(entry(library, identifier))
            if old != expected and ordinary_file(out, LIMIT) == old:
                atomic_write(out, expected)
                updated.append(identifier)
        # Prune only generated obsolete names (for example when a person changes the title).
        for path in directory.glob("*.md"):
            if path not in expected_paths and identifier_of(path):
                raw = ordinary_file(path, LIMIT)
                if raw and raw.startswith(b"---\ncouncil_view: true\n"):
                    path.unlink()
    return {"updated": updated, "confirmations": confirmations}


def watch(directory):
    """Run inside the existing local Council service only for its configured vault."""
    stop = threading.Event()
    library = Standards(directory / "Standards")
    if not library.configured or not library.review_host:
        return stop
    from .standard_editor import serve

    try:
        serve(library, stop)
    except (OSError, ValueError, FreezeError) as error:
        LOG.warning("Could not start local vault editor: %s", error)
    root = library.vault.root

    def worker():
        previous = None
        while not stop.is_set():
            try:
                # Signatures include drafts, the native review checkbox and arriving sync files.
                files = [p for p in root.rglob("*.md") if p.is_file()]
                signature = sorted(
                    (str(p), s.st_mtime_ns, s.st_size, s.st_ino) for p in files for s in [p.stat()]
                )
                if signature != previous:
                    refresh(library)
                    previous = signature
            except (OSError, ValueError, FreezeError) as error:
                LOG.warning("Could not refresh Council vault reviews: %s", error)
            stop.wait(2)

    threading.Thread(target=worker, name="council-vault-review", daemon=True).start()
    return stop
