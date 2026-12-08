"""Resolve current requirements against one real output in its owning project."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from . import evidence_contracts
from .assets import table_blocks
from .helper_router import generation
from .outputs import bound_specification
from .project import read_metadata
from .project_format import FORMATS
from .project_registry import read_table, relative_path
from .project_transaction import pending_stage
from .standards import AVAILABLE, encode, execution, labels
from .store import MAX_JSON, FreezeError, ordinary_file


def context(root, output=None, *, kind=None, methods=(), columns=(), experiment=None):
    root = Path(root).resolve(strict=True)
    if pending_stage(root):
        raise FreezeError("Project recovery required before resolving standards")
    governor, version = generation(root, recover=False)
    if version is None:
        raise FreezeError("Supply the root of a governed project")
    anchor = root / (
        "project.md"
        if (root / "project.md").is_file() and governor != "oppen-project-steward"
        else ".oppen-project-steward/registry.md"
    )
    if governor in FORMATS:
        from .store import governance_registry

        anchor, _ = governance_registry(root)
    text = ordinary_file(anchor, MAX_JSON).decode("utf-8")
    meta = read_metadata(text) if governor in FORMATS else {}
    domain = meta.get("project_type") or ("research" if governor == "stepwise-r-project" else "general")
    result = {
        "project": str(root),
        "domain": domain,
        "methods": labels(list(methods)),
        "output": output,
        "kind": kind,
        "fields": labels(list(columns)),
    }
    experiment_id = evidence_contracts.inherit(root, meta, result, experiment)
    if not output:
        return result
    path = relative_path(root, output)
    binding, output_id, fields = None, None, set(result["fields"])
    for block in ("results", "deliverables"):
        for row in read_table(text, block):
            info = meta.get("output_details", {}).get(row.get("ID"), {})
            if output == row.get("Path"):
                output_id = row.get("ID")
                result.update(kind=row.get("Kind") or kind, producer=row.get("Producer"))
                binding = info.get("specification")
            elif output in info.get("member_specifications", {}):
                binding = info["member_specifications"][output]
                result["producer"] = row.get("Producer")
    if binding:
        definition = bound_specification(root, binding)
        result["specification"] = binding
        tables = [json.loads(block) for block in table_blocks(definition["text"])]
        for table in tables:
            if len(tables) > 1 and table["id"] not in {output_id, path.stem}:
                continue
            for column in table["columns"]:
                fields.update(str(column[k]).casefold() for k in ("id", "label") if column.get(k))
        evidence_contracts.apply(result, definition, binding=binding, role="output", experiment=experiment_id)
        fields.update(result["fields"])
    if path.suffix.casefold() in {".csv", ".tsv"}:
        result["kind"] = result["kind"] or "table"
        if path.exists():
            with path.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.reader(stream, delimiter="\t" if path.suffix.casefold() == ".tsv" else ",")
                fields.update(v.strip().casefold() for v in next(reader, []) if v.strip())
    result["fields"] = sorted(fields)
    return result


def resolve(library, facts, *, confirmed_settings=None):
    # Do not send the complete standards collection to the agent. Test every AND-group in SQL.
    predicates = """
      AND coalesce(json_extract(r.body,'$.when.domain'), :domain) = :domain
      AND coalesce(json_extract(r.body,'$.when.project'), :root) = :root
      AND (json_extract(r.body,'$.when.workspace') IS NULL OR
           within_workspace(:root, json_extract(r.body,'$.when.workspace')))
      AND (NOT EXISTS(SELECT 1 FROM json_each(r.body,'$.when.kinds')) OR EXISTS(
           SELECT 1 FROM json_each(r.body,'$.when.kinds') WHERE value=:kind))
      AND (NOT EXISTS(SELECT 1 FROM json_each(r.body,'$.when.methods')) OR EXISTS(
           SELECT 1 FROM json_each(r.body,'$.when.methods') m JOIN json_each(:methods) t ON m.value=t.value))
      AND NOT EXISTS(SELECT 1 FROM json_each(r.body,'$.when.all_fields') g WHERE NOT EXISTS(
           SELECT 1 FROM json_each(g.value) alias JOIN json_each(:fields) col ON alias.value=col.value))
    """
    matches, storage_conflicts = [], []
    with library.connect(bundled=True) as db:
        db.create_function("within_workspace", 2, lambda root, scope: Path(root).is_relative_to(scope))
        params = {
            "root": facts["project"],
            "domain": facts["domain"],
            "kind": facts["kind"],
            "methods": encode(facts["methods"]),
            "fields": encode(facts["fields"]),
        }
        sql = AVAILABLE + " AND NOT EXISTS (SELECT 1 FROM issues i WHERE i.id=r.id)" + predicates
        for row in db.execute(sql + " ORDER BY r.id", params):
            body = json.loads(row["body"])
            matches.append(
                {
                    "id": row["id"],
                    "source": row["source"],
                    "version": row["version"],
                    "level": evidence_contracts.layer(body["when"]),
                    "execution": execution(row["id"], body),
                    "revision_sha256": row["revision_sha256"],
                    "content_sha256": row["content_sha256"],
                    **{k: v for k, v in body.items() if k != "when"},
                }
            )
        sql = "SELECT DISTINCT r.id,r.reason FROM issues r WHERE 1=1" + predicates
        storage_conflicts = [dict(row) for row in db.execute(sql + " ORDER BY r.id", params)]
    settings = dict(facts.get("confirmed_settings", {}))
    for name, value in (confirmed_settings or {}).items():
        if settings.setdefault(name, value) != value:
            raise FreezeError("Supplied setting differs from the confirmed output specification")
    matches.sort(key=lambda r: (r["level"], r["id"]))
    required, defaults = {}, {}
    default_level = {}
    for rule in matches:
        if rule["strength"] in {"required", "default"} and "setting" in rule:
            s = rule["setting"]
            if rule["strength"] == "required":
                required.setdefault(s["name"], set()).add(s["value"])
            else:
                level = rule["level"]
                if level > default_level.get(s["name"], 0):
                    default_level[s["name"]] = level
                    defaults[s["name"]] = set()
                if level == default_level[s["name"]]:
                    defaults[s["name"]].add(s["value"])
    conflicts, applicable = storage_conflicts, []
    alternatives = {
        name: sorted(values)
        for name, values in defaults.items()
        if len(values) > 1 and name not in required and name not in settings
    }
    for rule in matches:
        if "setting" in rule:
            s = rule["setting"]
            if rule["strength"] == "default" and (
                s["name"] in alternatives
                or (
                    rule["level"] < default_level[s["name"]]
                    and s["name"] not in settings
                    and s["name"] not in required
                )
            ):
                continue
            values = required.get(s["name"], set())
            mismatch = s["name"] in settings and settings[s["name"]] != s["value"]
            if mismatch or values - {s["value"]}:
                if rule["strength"] == "required":
                    conflicts.append(
                        {
                            "id": rule["id"],
                            "setting": s,
                            "confirmed": settings.get(s["name"]),
                            "required_values": sorted(values),
                        }
                    )
                continue
        applicable.append(rule)
    result = {"context": facts, "applicable": applicable, "conflicts": conflicts}
    if facts["domain"] == "research":
        result["hierarchy"] = evidence_contracts.trace(facts, applicable, settings)
    if alternatives:
        result["preference_alternatives"] = alternatives
    return result
