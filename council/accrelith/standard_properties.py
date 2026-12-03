"""Flat, native Obsidian properties. Each field-alias group is a separate list property."""

from __future__ import annotations

import re

import yaml

from .standards import key, normalize
from .store import FreezeError

TYPE = {
    "rule": "规则",
    "preference": "偏好",
    "checklist": "检查表",
    "protocol": "流程",
    "template": "模板",
    "tool": "工具",
}
STRENGTH = {"required": "强制", "default": "默认偏好", "advisory": "建议"}
DOMAIN = {"research": "科研", "general": "一般项目"}
KIND = {"table": "表格", "figure": "图", "text": "文本"}
ASSET = {"type": "类型", "source": "源文件", "sha256": "内容指纹", "usage": "使用方法"}
VALID_ASSET = {"python": "Python 工具", "file": "文件"}
SCOPE = {"project": "指定项目", "workspace": "工作目录", "methods": "研究方法", "kinds": "产物类型"}
BASE_FIELDS = {
    "规范编号",
    "规范类型",
    "执行强度",
    "项目类型",
    "浏览领域",
    "强制核查工具",
    "设置名称",
    "设置值",
    "依据引用",
    *SCOPE.values(),
}
GROUP = re.compile(r"必需字段组 ([1-9][0-9]*)$")
ASSET_FIELD = re.compile(r"工具·([A-Za-z0-9][A-Za-z0-9_.-]{0,79})·(.+)$")
NAVIGATION = re.compile(
    r"\n\n\[\[Standards/规范总览\.base\|规范总览\]\] · \[\[Standards/维护资料/审阅/[^\r\n]+\]\]\s*\Z"
)


class Loader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(k, deep=deep) for k, _ in node.value]
        if not all(isinstance(k, str) for k in keys) or len(keys) != len(set(keys)):
            raise FreezeError("规范属性名重复或无效")
        return super().construct_mapping(node, deep)

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise FreezeError("规范属性使用文字和列表，请展开 YAML 引用")
        return super().compose_node(parent, index)


def header(raw):
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    front, marker, rest = text.removeprefix("---\n").partition("\n---\n")
    if not text.startswith("---\n") or not marker:
        raise FreezeError("笔记需要完整的 Obsidian 属性")
    try:
        props = yaml.load(front, Loader=Loader)
    except (yaml.YAMLError, RecursionError) as exc:
        raise FreezeError("笔记属性格式无效") from exc
    if not isinstance(props, dict):
        raise FreezeError("笔记属性需要键和值")
    return props, rest.lstrip("\n")


def code_for(value, mapping):
    return next((code for code, label in mapping.items() if value == label), value)


def list_value(value, label):
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise FreezeError(label + " 需要是 Obsidian 列表属性")
    return value


def unpack(raw, identifier=None):
    props, text = header(raw)
    if identifier and props.get("规范编号") != identifier:
        raise FreezeError("规范编号与确认记录不符")
    title, sep, requirement = NAVIGATION.sub("", text).partition("\n\n## 工作要求\n")
    if not sep or not title.startswith("# ") or "\n" in title:
        raise FreezeError("笔记需要规范标题和工作要求")
    scope, aliases, assets, extra = {}, {}, {}, {}
    if props.get("项目类型"):
        scope["domain"] = code_for(props["项目类型"], DOMAIN)
    for field, label in SCOPE.items():
        if props.get(label):
            value = props[label]
            if field in {"methods", "kinds"}:
                value = list_value(value, label)
            scope[field] = [code_for(v, KIND) for v in value] if field == "kinds" else value
    for label, value in props.items():
        if match := GROUP.fullmatch(label):
            if value:
                aliases[int(match[1])] = list_value(value, label)
        elif match := ASSET_FIELD.fullmatch(label):
            field = code_for(match[2], ASSET)
            assets.setdefault(key(match[1]), {})[field] = (
                code_for(value, VALID_ASSET) if field == "type" else value
            )
        elif label not in BASE_FIELDS:
            if label.startswith(("必需字段组", "工具·")):
                raise FreezeError("无效的规范属性名 · " + label)
            extra[label] = value
    if aliases:
        scope["all_fields"] = [aliases[k] for k in sorted(aliases)]
    body = {
        "title": title[2:],
        "requirement": requirement.strip(),
        "when": scope,
        "assets": assets,
        "kind": code_for(props.get("规范类型", "规则"), TYPE),
        "strength": code_for(props.get("执行强度"), STRENGTH),
    }
    if props.get("设置名称") or props.get("设置值"):
        body["setting"] = {"name": props.get("设置名称"), "value": props.get("设置值")}
    if "依据引用" in props:
        body["refs"] = list_value(props["依据引用"] or [], "依据引用")
    if props.get("浏览领域"):
        body["category"] = props["浏览领域"]
    if "强制核查工具" in props:
        body["required_check"] = props["强制核查工具"] or None
    return normalize(body), extra


def render(body, identifier):
    """Canonical full-content snapshot stored in maintenance Markdown."""

    props = {
        "规范编号": key(identifier),
        "规范类型": TYPE[body["kind"]],
        "执行强度": STRENGTH[body["strength"]],
    }
    if "category" in body:
        props["浏览领域"] = body["category"]
    if "required_check" in body:
        props["强制核查工具"] = body["required_check"] or ""
    scope = body["when"]
    if "domain" in scope:
        props["项目类型"] = DOMAIN[scope["domain"]]
    for field, label in SCOPE.items():
        if field in scope:
            values = scope[field]
            props[label] = [KIND.get(v, v) for v in values] if field == "kinds" else values
    for n, values in enumerate(scope.get("all_fields", []), 1):
        props[f"必需字段组 {n}"] = values
    if setting := body.get("setting"):
        props.update(设置名称=setting["name"], 设置值=setting["value"])
    if "refs" in body:
        props["依据引用"] = body["refs"]
    for name, spec in body["assets"].items():
        for field, label in ASSET.items():
            props[f"工具·{name}·{label}"] = VALID_ASSET[spec[field]] if field == "type" else spec[field]
    front = yaml.safe_dump(props, allow_unicode=True, sort_keys=False, width=3000)
    return (f"---\n{front}---\n\n# {body['title']}\n\n## 工作要求\n\n{body['requirement']}\n").encode()
