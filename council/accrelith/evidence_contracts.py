"""Bind Level 3 to the project's human-confirmed Freeze definitions and registered experiments."""

from __future__ import annotations

import json
from pathlib import PurePosixPath

from .assets import fenced_blocks
from .definitions import read_definition
from .outputs import fingerprint
from .project import unique_object
from .project_registry import Registry, within
from .standards import fields, labels
from .store import FreezeError, FreezeStore, require_text

LAYER = {1: "一级 · 通用规范", 2: "二级 · 方法学规范", 3: "三级 · 项目证据契约"}
CONTRACT_PAGE = LAYER[3] + "/查看项目证据契约.md"


def layer(when):
    if when.get("project"):
        return 3
    return 2 if when.get("methods") else 1


def experiment_for(meta, output, selected):
    records = meta.get("experiments", {})
    owner = next((r for r in records.values() if output and within(output, r["path"])), None)
    if selected and (selected not in records or (owner and owner["id"] != selected)):
        raise FreezeError("指定实验与项目登记的实验路径不一致")
    return records.get(selected) if selected else owner


def checked(root, binding):
    fields(binding, {"question_id", "version", "text_sha256"}, {"question_id", "version", "text_sha256"})
    definition = read_definition(FreezeStore(root), binding["question_id"], binding["version"])
    if not definition["effective"] or binding["text_sha256"] != definition["text_sha256"]:
        raise FreezeError("项目证据契约的确认版本已改变，请核对并更新项目内的关联")
    return definition


def bind(root, binding, *, experiment=None, previous=None):
    registry = Registry(root)
    if registry.project.project_type != "research":
        raise FreezeError("项目证据契约由 v5 科研项目的已确认口径提供")
    slot = experiment or "project"
    old = registry.metadata.get("evidence_contracts", {}).get(slot)
    if registry.project.run_results and old != binding:
        from .protocol_editions import edition

        if not old or edition(registry):
            raise FreezeError("This project uses the confirmed Protocol for study-specific requirements")
    if experiment:
        record = experiment_for(registry.metadata, None, experiment)
        if record["status"] == "abandoned":
            raise FreezeError("已归档实验保留原有关联")
    entries = registry.metadata.setdefault("evidence_contracts", {})
    filename = f"Freeze/questions/{binding['question_id']}.json"
    # Pin the question read by the transaction, including concurrent definition changes.
    checked(root, binding)
    checksum = fingerprint(root, filename)["sha256"]
    checked(root, binding)
    if old == binding:
        return {"scope": slot, "binding": old, "changed": False}
    if (old and old["text_sha256"] != previous) or (not old and previous):
        raise FreezeError("关联已变化，替换已有项目契约需要原内容指纹")
    entries[slot] = binding
    registry.commit(reads={filename: checksum})
    return {"scope": slot, "binding": binding, "changed": True}


def apply(facts, definition, *, binding, role, experiment, amend_parent=False):
    """Combine only evidence the exact confirmed text assigns to this output and experiment."""
    contracts = facts.setdefault("contracts", [])
    contracts.append({**binding, "role": role, "text": definition["text"]})
    chunks = fenced_blocks(definition["text"], "standards-context")
    local = {}
    for chunk in chunks:
        item = json.loads(chunk, object_pairs_hook=unique_object)
        fields(item, {"output", "experiment", "methods", "fields", "settings", "evidence"})
        if ("output" in item and item["output"] != facts["output"]) or (
            "experiment" in item and item["experiment"] != experiment
        ):
            continue
        for name in ("methods", "fields"):
            facts[name] = sorted(set(facts[name]) | set(labels(item.get(name, []))))
        for source, target in (("settings", "confirmed_settings"), ("evidence", "evidence")):
            values = item.get(source, {})
            if not isinstance(values, dict):
                raise FreezeError("确认契约的设置和证据项需要是名称和值")
            result = facts.setdefault(target, {})
            for name, value in values.items():
                name = require_text(name, "name", 500)
                value = require_text(value, "value", 4000)
                if local.setdefault((target, name), value) != value or (
                    not amend_parent and result.setdefault(name, value) != value
                ):
                    raise FreezeError(f"已确认的项目、实验或产物口径冲突 · {name}")
                result[name] = value


def inherit(root, meta, facts, selected):
    experiment = experiment_for(meta, facts["output"], selected)
    experiment_id = experiment["id"] if experiment else None
    if experiment:
        facts["experiment"] = {k: experiment[k] for k in ("id", "path", "status")}
    if meta.get("research_workflow") == "protocol-results" and meta.get("protocols"):
        from . import protocol_editions
        from .analysis_results import run_record

        registry = Registry(root, recover=False)
        output = facts["output"]
        run_id = next(
            (
                key
                for key, run in meta.get("analysis_runs", {}).items()
                if output and within(output, run["path"])
            ),
            None,
        )
        if run_id:
            record = run_record(registry, run_id)
            target = PurePosixPath(output).relative_to(record["directory"])
            facts.update(run=run_id, run_target=target.as_posix())
            facts["methods"] = sorted(set(facts["methods"]) | set(labels(record.get("methods", []))))
            kind = {"figures": "figure", "tables": "table"}.get(target.parts[0]) if target.parts else None
            if kind:
                if facts["kind"] and facts["kind"] != kind:
                    raise FreezeError("Output kind disagrees with its recorded Run directory")
                facts["kind"] = kind
            ref = record["protocol"]
            plan = (ref, protocol_editions.pinned(registry, ref))
        else:
            scope = next(
                (
                    k
                    for k in meta["protocols"]
                    if k != "main"
                    and ((output and within(output, k)) or (experiment and experiment["path"] == k))
                ),
                "main",
            )
            plan = protocol_editions.edition(registry, scope) or protocol_editions.edition(registry)
        if plan:
            ref, text = plan
            if parent := ref.get("parent"):
                apply(
                    facts,
                    {"text": protocol_editions.pinned(registry, parent)},
                    binding=parent,
                    role="project",
                    experiment=experiment_id,
                )
            apply(
                facts,
                {"text": text},
                binding=ref,
                role="project" if ref["scope"] == "main" else "experiment",
                experiment=experiment_id,
                amend_parent=bool(parent),
            )
            return experiment_id
    bindings = meta.get("evidence_contracts", {})
    for slot, role in (("project", "project"), (experiment_id, "experiment")):
        if slot and (ref := bindings.get(slot)):
            apply(facts, checked(root, ref), binding=ref, role=role, experiment=experiment_id)
    return experiment_id


def trace(facts, rules, settings):
    def ids(level):
        return [r["id"] for r in rules if r["level"] == level]

    return {
        "level_1": {"standards": ids(1)},
        "level_2": {"methods": facts["methods"], "standards": ids(2)},
        "level_3": {
            "bindings": [{k: v for k, v in ref.items() if k != "text"} for ref in facts.get("contracts", [])],
            "experiment": facts.get("experiment"),
            "project_standards": ids(3),
            "settings": settings,
            "evidence": facts.get("evidence", {}),
        },
    }


def project_bindings(root):
    registry = Registry(root, recover=False)
    if registry.project.project_type != "research":
        return []
    result = []
    if registry.metadata.get("protocols"):
        from .protocol_editions import edition

        for scope in registry.metadata["protocols"]:
            plan = edition(registry, scope)
            if plan:
                result.append({"role": "Protocol", "owner": scope, **plan[0]})
    for owner, binding in registry.metadata.get("evidence_contracts", {}).items():
        result.append({"role": "项目契约" if owner == "project" else "实验契约", "owner": owner, **binding})
    for record in registry.outputs():
        if binding := record.get("specification"):
            result.append({"role": "产物规格", "owner": record["path"], **binding})
        for path, binding in record.get("member_specifications", {}).items():
            result.append({"role": "产物规格", "owner": path, **binding})
    return result
