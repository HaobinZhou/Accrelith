"""The four human controls. Technical settings are inherited from verified Markdown in maintenance."""

from __future__ import annotations

import re

import yaml

from .standard_properties import NAVIGATION, STRENGTH, code_for, header
from .standards import execution, key, normalize, sha
from .store import FreezeError

REFERENCE = re.compile(r"\n%% council-standard ([A-Za-z0-9_.-]+) ([0-9a-f]{64}) %%\s*\Z")
HUMAN_BODY = {"title", "requirement", "strength", "category"}
HUMAN_PROPS = {"启用", "强度", "领域"}


def technical(body):
    return {k: v for k, v in body.items() if k not in HUMAN_BODY}


def enabled(raw, fallback=True):
    if not raw.startswith((b"---", b"\xef\xbb\xbf---")):
        return fallback
    props, _ = header(raw)
    value = props.get("启用", fallback)
    if type(value) is not bool:
        raise FreezeError("启用属性需要是勾选框")
    return value


def read_note(vault, identifier, props, text):
    from .standard_vault import parse_note, read

    marker = REFERENCE.search(text)
    if marker:
        if marker[1] != identifier:
            raise FreezeError("工作稿的规范编号已改变")
        digest = marker[2]
        path = vault.snapshot(identifier, digest)
        if not path.is_file():
            path = vault.setting_snapshot(identifier, digest)
        full = read(path)
        if sha(full) != digest:
            raise FreezeError("维护资料的内容指纹已改变，当前工作稿需要核对")
        base = parse_note(full)
        text = text[: marker.start()]
    else:
        mapping, heads, _, problems, _ = vault.inspect(identifier)
        if problems or len(heads) > 1:
            raise FreezeError("无法确定工作稿对应的已确认版本")
        base = mapping[heads[0]]["body"] if heads else {}
    title, sep, requirement = NAVIGATION.sub("", text).strip().partition("\n\n## 工作要求\n")
    if not sep or not title.startswith("# ") or "\n" in title:
        raise FreezeError("工作稿需要标题和工作要求")
    strength = code_for(props.get("强度", "默认偏好"), STRENGTH)
    body = normalize({**base, "title": title[2:], "requirement": requirement.strip(), "strength": strength})
    category = props.get("领域") or vault.category(identifier, body)
    vault.placement(category, body["title"], identifier)
    if category != vault.category(identifier, {k: v for k, v in body.items() if k != "category"}):
        body["category"] = category
    else:
        body.pop("category", None)
    # A human wording edit preserves a checker explicitly mandated by a legacy confirmation.
    if body != base and "required_check" not in body:
        inherited = execution(identifier, base)
        if inherited["mode"] == "required_check":
            body["required_check"] = inherited["asset"]
    return body, {k: v for k, v in props.items() if k not in HUMAN_PROPS}


def write_note(vault, identifier, body, *, active=True, category=None, base_digest=None, extra=None):
    from .standard_properties import render
    from .standard_vault import MAINTENANCE, REVIEWS, frozen, named, parse_note

    if base_digest is None:
        mapping, heads, _, errors, _ = vault.inspect(identifier)
        if errors or len(heads) > 1:
            raise FreezeError("请先核对已确认的版本历史")
        for row in sorted(mapping.values(), key=lambda r: r["version"], reverse=True):
            if technical(row["body"]) == technical(body):
                base_digest = row["content_sha256"]
                break
    if base_digest is None:
        full = render(body, identifier)
        base_digest = sha(full)
        frozen(vault.setting_snapshot(identifier, base_digest), full)
    else:
        filename = vault.snapshot(identifier, base_digest)
        if not filename.exists():
            filename = vault.setting_snapshot(identifier, base_digest)
        raw = filename.read_bytes()
        if sha(raw) != base_digest or technical(parse_note(raw)) != technical(body):
            raise FreezeError("工作稿引用的执行设置与确认原文不一致")
    props = {
        "启用": active,
        "强度": STRENGTH[body["strength"]],
        "领域": category or vault.category(identifier, body),
    }
    props.update({k: v for k, v in (extra or {}).items() if k not in HUMAN_PROPS})
    front = yaml.safe_dump(props, allow_unicode=True, sort_keys=False, width=3000)
    review = named(body["title"], identifier)
    return (
        f"---\n{front}---\n\n# {body['title']}\n\n## 工作要求\n\n{body['requirement']}\n\n"
        f"[[Standards/规范总览.base|规范总览]] · [[Standards/{MAINTENANCE}/{REVIEWS}/{review}|审阅与确认]]\n"
        f"\n%% council-standard {key(identifier)} {base_digest} %%\n"
    ).encode()
