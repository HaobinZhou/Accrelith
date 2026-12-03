"""Analysis run provenance and explicit, human-owned formal result selections."""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path
from urllib.parse import quote

from . import fit_outputs, result_confirmation
from . import project_transaction as tx
from . import protocol_editions as protocols
from .assets import MAX_IMAGE, validate_image
from .output_rules import IGNORED_AREAS
from .project import json_bytes, unique_object
from .project_registry import relative_path, stable_key, within
from .standards import fields
from .store import FreezeError, now, ordinary_file, require_text


def tree(root, name):
    directory = relative_path(root, name, directory=True, required=True)
    result = []

    def fail(error):
        raise error

    for parent, dirs, files in os.walk(directory, onerror=fail):
        dirs[:] = sorted(d for d in dirs if d not in IGNORED_AREAS)
        for child in dirs + files:
            if (Path(parent) / child).is_symlink():
                raise FreezeError("Run files must have an ordinary project-owned path")
        result.extend((Path(parent) / f).relative_to(root).as_posix() for f in files if f != ".DS_Store")
    return sorted(result)


def checked_file(root, name):
    return tx.FileSource.checked(relative_path(root, name, required=True))


def run_record(registry, run_id):
    entry = registry.metadata.get("analysis_runs", {}).get(stable_key(run_id, "Run ID"))
    if not entry:
        raise FreezeError("Unknown analysis run")
    name = entry["path"] + "/manifest.json"
    raw = tx.read_bytes(relative_path(registry.root, name, required=True))
    if tx.digest(raw) != entry["sha256"]:
        raise FreezeError("Run manifest changed outside the recorder: " + name)
    record = json.loads(raw, object_pairs_hook=unique_object)
    if (record["id"], record["directory"]) != (run_id, entry["path"]):
        raise FreezeError("Run identity does not match its manifest")
    return record


def save_run(registry, record, writes, reads):
    directory = record["directory"]
    raw = json_bytes(record)
    manifest = directory + "/manifest.json"
    entries = registry.metadata.setdefault("analysis_runs", {})
    reads[manifest] = entries.get(record["id"], {}).get("sha256")
    entries[record["id"]] = {"path": directory, "sha256": tx.digest(raw)}
    registry.commit(writes={**writes, manifest: raw}, reads=reads)
    return record


def start(root, *, run_id=None, code=(), data=(), data_refs=(), methods=(), explore=None):
    with tx.project_lock(root):
        registry = protocols.research(root)
        scope = protocols.scope_for(registry, explore)
        plan = protocols.edition(registry, scope)
        if not plan and explore:
            plan = protocols.edition(registry)
        if not plan:
            raise FreezeError("Confirm the Main Protocol before starting a retained analysis")
        area = explore + "/Results" if explore else registry.roles()["results"]
        run_id = stable_key(run_id or uuid.uuid4().hex, "Run ID")
        directory = f"{area}/runs/{run_id}"
        if (
            run_id in registry.metadata.get("analysis_runs", {})
            or relative_path(registry.root, directory, directory=True).exists()
        ):
            raise FreezeError("Run ID or destination already exists. Resume it or use a new run.")
        reads, writes, sources, inputs = {}, {}, {}, {}
        for name in code or [registry.roles()["scripts"]]:
            paths = tree(registry.root, name) if (registry.root / name).is_dir() else [name]
            for source in paths:
                item = checked_file(registry.root, source)
                dest = "code/" + source
                sources[source] = {"path": dest, "sha256": item.sha256}
                writes[directory + "/" + dest] = item
                reads[source] = item.sha256
        if not sources:
            raise FreezeError("Identify the actual analysis or presentation code with --code")
        for name in data:
            item = checked_file(registry.root, name)
            reads[name] = item.sha256
            inputs[name] = {"sha256": item.sha256, "bytes": item.size}
        record = {
            "id": run_id,
            "directory": directory,
            "scope": scope,
            "protocol": plan[0],
            "started_at": now(),
            "status": "running",
            "code": sources,
            "data": inputs,
            "data_refs": [require_text(v, "immutable data reference") for v in data_refs],
            "methods": list(methods),
            "fit_outputs": {},
            "uses_retained_fits": fit_outputs.fit_data_inputs(registry, inputs),
        }
        return save_run(registry, record, writes, reads)


def validation_rows(items, files):
    if not isinstance(items, list):
        raise FreezeError("Validation must contain the checks actually performed")
    rows = []
    for item in items:
        fields(
            item,
            {"name", "status", "evidence", "required", "targets", "standard", "version", "tool_sha256"},
            {"name", "status", "evidence"},
        )
        require_text(item["name"], "check name")
        if item["status"] not in {"passed", "failed", "inconclusive"} or item["evidence"] not in files:
            raise FreezeError("Each check needs its actual status and a retained evidence file")
        if type(item.get("required", False)) is not bool:
            raise FreezeError("Check requirement must be a boolean")
        targets = item.get("targets", [])
        if not isinstance(targets, list) or set(targets) - files.keys():
            raise FreezeError("Check targets must identify outputs from this run")
        rows.append(dict(item))
    return rows


def applicable_checks(registry, record, files, rows):
    from .standard_activation import context, resolve
    from .standards import Standards

    library = Standards()
    required = {}
    for path in files:
        if path.endswith(".check.json"):
            continue
        facts = context(registry.root, record["directory"] + "/" + path)
        resolved = resolve(library, facts)
        issues = [f"Unresolved Standard {c['id']}" for c in resolved["conflicts"]]
        for rule in resolved["applicable"]:
            execution = rule["execution"]
            if execution["mode"] != "required_check":
                continue
            asset = rule["assets"][execution["asset"]]
            matching = [
                r
                for r in rows
                if r.get("receipt")
                and r.get("standard") == rule["id"]
                and (not r.get("targets") or path in r["targets"])
                and r.get("version") == rule["version"]
                and r.get("revision_sha256") == rule["revision_sha256"]
                and r.get("tool_sha256") == asset["sha256"]
            ]
            if not matching or matching[-1]["status"] != "passed":
                issues.append(f"{rule['id']} v{rule['version']} requires a passing check")
        if issues:
            required[path] = issues
    return required


def record_check(root, run_id, target, tool, arguments, executor):
    """Run the pinned tool against the reviewed target and retain its actual exit status."""
    with tx.project_lock(root):
        registry = protocols.research(root)
        record = run_record(registry, run_id)
        if record["status"] != "running":
            raise FreezeError("Validation receipts belong to an open analysis run")
        target_name = record["directory"] + "/" + target
        source = checked_file(registry.root, target_name)
        inputs = {}
        for arg in arguments:
            value = arg.partition("=")[2] if arg.startswith("-") and "=" in arg else arg
            path = Path(value)
            if not path.is_absolute():
                path = registry.root / path
            if path.is_relative_to(registry.root) and path.is_file():
                name = path.relative_to(registry.root).as_posix()
                inputs[name] = checked_file(registry.root, name).sha256
        if target_name not in inputs:
            raise FreezeError("Pass the reviewed target file to the validation tool to bind its receipt")
    result = executor()
    with tx.project_lock(root):
        registry = protocols.research(root)
        record = run_record(registry, run_id)
        if record["status"] != "running":
            raise FreezeError("Run was sealed during validation. Retain this check in a new run.")
        receipt = {
            **tool,
            "run": run_id,
            "target": target,
            "target_sha256": source.sha256,
            "arguments": arguments,
            "inputs": inputs,
            "exit_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "at": now(),
        }
        path = f"validation/{tool['id']}-{uuid.uuid4().hex}.check.json"
        raw = json_bytes(receipt)
        record.setdefault("receipts", []).append({"path": path, "sha256": tx.digest(raw)})
        save_run(
            registry, record, {record["directory"] + "/" + path: raw}, {target_name: source.sha256, **inputs}
        )
        return receipt, path


def finish(root, run_id, payload):
    fields(payload, {"status", "validation", "fits", "output_fits", "note"}, {"status"})
    with tx.project_lock(root):
        registry = protocols.research(root)
        record = run_record(registry, run_id)
        fingerprint = tx.digest(json_bytes(payload))
        if record["status"] != "running":
            if record["finish_sha256"] == fingerprint:
                verify_run(registry, record)
                return record
            raise FreezeError("A sealed run cannot be rewritten. Start another run.")
        if payload["status"] not in {"complete", "incomplete", "failed"}:
            raise FreezeError("Use complete, incomplete or failed for the analysis execution")
        reads, files = {}, {}
        prefix = record["directory"] + "/"
        for name in tree(registry.root, record["directory"]):
            path = name.removeprefix(prefix)
            if path == "manifest.json" or within(path, "code"):
                continue
            source = checked_file(registry.root, name)
            files[path] = {"sha256": source.sha256, "bytes": source.size}
            reads[name] = source.sha256
        for name, code in record["code"].items():
            reads[prefix + code["path"]] = code["sha256"]
            if payload["status"] == "complete":
                reads[name] = code["sha256"]
        if payload["status"] == "complete":
            reads.update({name: data["sha256"] for name, data in record["data"].items()})
            if not files:
                raise FreezeError("A complete run needs a retained output")
        fits, output_fits = payload.get("fits", {}), payload.get("output_fits", {})
        if not isinstance(fits, dict) or not isinstance(output_fits, dict):
            raise FreezeError("Fits and output_fits must be mappings")
        output_fits = dict(output_fits)
        complete = payload["status"] == "complete"
        fits = fit_outputs.merge_fits(record, fits, files, reads, complete)
        for identifier, source in fits.items():
            require_text(identifier, "fit ID")
            if not isinstance(source, str) or source not in files:
                raise FreezeError("Each fit must reference its retained estimates or provenance")
            if source in record.get("fit_outputs", {}):
                raise FreezeError("A presentation reuses its recorded fits and cannot redefine a fit")
        if "fit_outputs" in record and len(set(fits.values())) != len(fits):
            raise FreezeError("Each recorded fit needs a distinguishable source of estimates")
        for path, binding in record.get("fit_outputs", {}).items():
            if files.get(path, {}).get("sha256") != binding["sha256"]:
                if not complete:
                    continue
                raise FreezeError("Generated presentation changed. Render a new version: " + path)
            local_fits = sorted({ref["fit"] for ref in binding["sources"].values() if ref["run"] == run_id})
            if path in output_fits and (
                not isinstance(output_fits[path], list)
                or any(not isinstance(fit, str) for fit in output_fits[path])
                or set(output_fits[path]) != set(local_fits)
            ):
                raise FreezeError("Declared output fits disagree with the actual fit sources: " + path)
            if local_fits and (complete or set(local_fits).issubset(fits)):
                output_fits[path] = local_fits
        if complete:
            reads.update(fit_outputs.dependencies(registry, record, record.get("fit_outputs", {})))
        for path, ids in output_fits.items():
            if (
                path not in files
                or not isinstance(ids, list)
                or not ids
                or any(not isinstance(key, str) or key not in fits for key in ids)
            ):
                raise FreezeError("Output fit bindings must reference this run's files and fits")
        rows = validation_rows(payload.get("validation", []), files)
        for entry in record.get("receipts", []):
            path = entry["path"]
            if files.get(path, {}).get("sha256") != entry["sha256"]:
                raise FreezeError("The validation tool receipt is missing or changed")
            receipt = json.loads(relative_path(registry.root, prefix + path).read_bytes())
            status = "passed" if receipt["exit_code"] == 0 else "failed"
            if receipt["target_sha256"] != files.get(receipt["target"], {}).get("sha256") or any(
                tx.file_digest(relative_path(registry.root, k)) != v for k, v in receipt["inputs"].items()
            ):
                status = "inconclusive"
            rows.append(
                {
                    "name": receipt["id"],
                    "standard": receipt["id"],
                    "version": receipt["version"],
                    "revision_sha256": receipt["revision_sha256"],
                    "tool_sha256": receipt["sha256"],
                    "status": status,
                    "targets": [receipt["target"]],
                    "evidence": path,
                    "run_inputs": sorted(
                        name.removeprefix(prefix)
                        for name in receipt["inputs"]
                        if name.startswith(prefix) and name.removeprefix(prefix) in files
                    ),
                    "receipt": True,
                }
            )
        gaps = applicable_checks(registry, record, files, rows) if payload["status"] == "complete" else {}
        record.update(
            status=payload["status"],
            finished_at=now(),
            files=files,
            fits=fits,
            output_fits=output_fits,
            validation=rows,
            validation_gaps=gaps,
            note=require_text(payload["note"], "run summary") if payload.get("note") is not None else None,
            finish_sha256=fingerprint,
        )
        return save_run(registry, record, {}, reads)


def supporting_files(record, selected):
    selected = set(selected)
    evidence = set()
    for item in record["validation"]:
        if not item.get("targets") or selected.intersection(item["targets"]):
            evidence.add(item["evidence"])
            evidence.update(item.get("run_inputs", ()))
    fits = {fit for path in selected for fit in record["output_fits"].get(path, [])}
    if len(record["fits"]) == 1:
        fits.update(record["fits"])
    return evidence, {record["fits"][fit] for fit in fits}


def verify_run(registry, record, paths=None):
    protocols.pinned(registry, record["protocol"])
    entries = {c["path"]: c for c in record["code"].values()}
    files = record.get("files", {})
    if paths is not None:
        evidence, fits = supporting_files(record, paths)
        paths = set(paths) | evidence | fits
    entries.update(files if paths is None else {p: files[p] for p in paths})
    if paths is None and record["status"] != "running":
        prefix = record["directory"] + "/"
        present = {name.removeprefix(prefix) for name in tree(registry.root, record["directory"])}
        if present != set(entries) | {"manifest.json"}:
            raise FreezeError("File membership changed in the sealed analysis run: " + record["id"])
    for path, item in entries.items():
        name = record["directory"] + "/" + path
        if tx.file_digest(relative_path(registry.root, name)) != item["sha256"]:
            raise FreezeError("Recorded run content changed or is missing: " + name)
    if record["status"] == "complete":
        for name, checksum in fit_outputs.dependencies(registry, record, entries).items():
            if tx.file_digest(relative_path(registry.root, name)) != checksum:
                raise FreezeError("Recorded originating fit changed or is missing: " + name)


def choices(registry):
    return {
        purpose: history[-1] for purpose, history in registry.metadata.get("result_selections", {}).items()
    }


def purpose_name(value):
    label = require_text(value, "Analysis purpose", 160)
    if any(ord(char) < 32 for char in label):
        raise FreezeError("Use a single-line analysis purpose")
    return label


def review(registry, run_id, purpose, paths=()):
    purpose = purpose_name(purpose)
    record = run_record(registry, run_id)
    if record["scope"] != "main" or record["status"] != "complete":
        raise FreezeError("Select a complete formal analysis run. Exploration retains its original scope.")
    files = record["files"]
    selected = sorted(
        set(paths)
        if paths
        else {p for p in files if not within(p, "validation") and not within(p, "diagnostics")}
    )
    if not selected or set(selected) - files.keys():
        raise FreezeError("Select retained outputs from this run")
    verify_run(registry, record, selected)
    issues = [f"{p}: {why}" for p in selected for why in record["validation_gaps"].get(p, [])]
    bindings = fit_outputs.sources_for(record, selected)
    if (
        not record["data"]
        and not record["data_refs"]
        and (
            len(bindings) != len(selected)
            or any(ref["run"] == run_id for refs in bindings.values() for ref in refs.values())
        )
    ):
        issues.append(
            "Identify the actual data version or the retained code/configuration generating the inputs"
        )
    origins = {(ref["run"], ref["file"]) for refs in bindings.values() for ref in refs.values()}
    for owner, source_path in sorted(origins):
        origin = record if owner == run_id else run_record(registry, owner)
        if not origin["data"] and not origin["data_refs"]:
            issues.append(owner + " · the originating fit has no recorded analysis inputs")
        issues.extend(
            f"{owner}/{source_path}: {reason}" for reason in origin["validation_gaps"].get(source_path, ())
        )
        for check in origin["validation"]:
            if (
                check.get("required")
                and check["status"] != "passed"
                and (not check.get("targets") or source_path in check["targets"])
            ):
                issues.append(owner + " · " + check["name"] + " · " + check["status"])
    for item in record["validation"]:
        if (
            item.get("required")
            and item["status"] != "passed"
            and (not item.get("targets") or set(item["targets"]).intersection(selected))
        ):
            issues.append(item["name"] + " · " + item["status"])
    for path in selected:
        origin_issue = fit_outputs.selection_issue(record, path)
        if origin_issue:
            issues.append(path + " · " + origin_issue)
        elif (
            len(record["fits"]) > 1
            and path not in record["output_fits"]
            and path not in record["fits"].values()
            and path not in bindings
        ):
            issues.append(path + " · specify the originating fits")
    previous = choices(registry).get(purpose)
    if (
        previous
        and previous["state"] == "needs_review"
        and previous["run"] == run_id
        and set(previous["affected"]).intersection(selected)
    ):
        issues.append(previous["reason"])
    candidate = {
        "purpose": purpose,
        "run": run_id,
        "files": selected,
        "manifest_sha256": registry.metadata["analysis_runs"][run_id]["sha256"],
    }
    token = tx.digest(json_bytes([candidate, previous]))
    reference = result_confirmation.reference(registry.root, token)
    source_link = quote(str(registry.root / record["directory"] / "manifest.json"), safe="/:")
    review_link = f'[候选运行记录](<{source_link}> "{reference}")'
    return {
        "candidate": candidate,
        "previous": previous,
        "token": token,
        "confirmation_prompt": review_link + "\n\n" + result_confirmation.QUESTION,
        "issues": issues,
        "protocol": record["protocol"],
        "fits": record["fits"],
        "output_fits": record["output_fits"],
        "fit_sources": bindings,
        "validation": record["validation"],
        "note": record.get("note"),
        "directory": record["directory"],
    }


def current_note(registry):
    lines = ["# 当前正式结果", ""]
    for purpose, selected in sorted(choices(registry).items()):
        record = run_record(registry, selected["run"])
        directory = Path(record["directory"]).relative_to(registry.roles()["results"]).as_posix()
        label = "待复核" if selected["state"] == "needs_review" else "已采纳"
        lines.extend(
            [
                f"## {purpose}",
                "",
                f"{label} · Run `{record['id']}` · Protocol {record['protocol']['edition']}",
                "",
            ]
        )
        if selected["state"] == "needs_review":
            lines.extend([selected["reason"], ""])
        for path in selected["files"]:
            link = quote(directory + "/" + path, safe="/")
            label = path.replace("[", r"\[").replace("]", r"\]")
            lines.append(f"- [{label}]({link})")
        lines.extend(["", f"[运行来源和验证]({quote(directory, safe='/')}/manifest.json)", ""])
    return ("\n".join(lines) + "\n").encode()


def append_selection(registry, purpose, event, reads=None):
    name = registry.roles()["results"] + "/current.md"
    expected = tx.digest(current_note(registry)) if choices(registry) else None
    registry.metadata.setdefault("result_selections", {}).setdefault(purpose, []).append(event)
    registry.commit(writes={name: current_note(registry)}, reads={name: expected, **(reads or {})})
    return event


def adopt(root, run_id, purpose, paths, token, *, instruction=None, webpage=False):
    with tx.project_lock(root):
        registry = protocols.research(root)
        view = review(registry, run_id, purpose, paths)
        purpose = view["candidate"]["purpose"]
        previous = view["previous"]
        replay = (
            previous
            and previous["state"] == "adopted"
            and previous["review_token"] == token
            and all(previous[k] == v for k, v in view["candidate"].items())
        )
        if (not replay and token != view["token"]) or view["issues"]:
            raise FreezeError(
                "Review the current candidate and resolve its checks: " + " / ".join(view["issues"])
            )
        if webpage and instruction is not None:
            raise FreezeError("The workbench confirms the displayed selection")
        if replay:
            history = registry.metadata["result_selections"][purpose]
            view["previous"] = history[-2] if len(history) > 1 else None
        authority = (
            {"source": "webpage"}
            if webpage
            else result_confirmation.authority(registry.root, token, view, instruction)
        )
        if replay:
            if previous["authority"] != authority:
                raise FreezeError("This confirmation was already consumed by a different decision")
            return previous
        at = now()
        event = {
            **view["candidate"],
            "state": "adopted",
            "authority": authority,
            "action": "adopt",
            "adopted_at": at,
            "at": at,
            "review_token": token,
        }
        record = run_record(registry, run_id)
        prefix = record["directory"] + "/"
        evidence, fits = supporting_files(record, event["files"])
        reads = {
            prefix + path: record["files"][path]["sha256"] for path in set(event["files"]) | evidence | fits
        }
        reads.update({prefix + code["path"]: code["sha256"] for code in record["code"].values()})
        reads.update(fit_outputs.dependencies(registry, record, event["files"]))
        reads[prefix + "manifest.json"] = view["candidate"]["manifest_sha256"]
        reads[record["protocol"]["path"]] = record["protocol"]["sha256"]
        return append_selection(registry, purpose, event, reads)


def flag(root, purpose, run_id, paths, reason):
    with tx.project_lock(root):
        purpose = purpose_name(purpose)
        registry = protocols.research(root)
        selection = choices(registry).get(purpose)
        if not selection or selection["run"] != run_id or set(paths) - set(selection["files"]):
            raise FreezeError("Identify the affected current selection and files")
        affected = sorted(set(paths or selection["files"]) | set(selection.get("affected", [])))
        reason = require_text(reason, "observed problem")
        if selection.get("affected") == affected and selection.get("reason") == reason:
            return selection
        event = {
            **selection,
            "action": "flag",
            "flagged_by": "codex",
            "state": "needs_review",
            "affected": affected,
            "reason": reason,
            "at": now(),
        }
        return append_selection(registry, purpose, event)


def index(registry):
    entries = []
    for identifier in registry.metadata.get("analysis_runs", {}):
        record = run_record(registry, identifier)
        entries.append({k: record[k] for k in ("id", "status", "scope", "directory", "protocol")})
    current = choices(registry)
    for purpose, selected in current.items():
        record = run_record(registry, selected["run"])
        current[purpose] = {**selected, "fit_sources": fit_outputs.sources_for(record, selected["files"])}
        try:
            verify_run(registry, record, selected["files"])
        except (FreezeError, OSError) as error:
            current[purpose].update(state="needs_review", reason=str(error))
    return {"runs": entries, "current": current}


def read_figure(registry, run_id, path, sha256):
    record = run_record(registry, run_id)
    item = record.get("files", {}).get(path)
    suffix = Path(path).suffix.lower()
    if (
        record["scope"] != "main"
        or record["status"] != "complete"
        or not item
        or item["sha256"] != sha256
        or suffix not in {".png", ".svg"}
    ):
        raise FreezeError("Select a retained PNG or SVG from the reviewed run")
    raw = ordinary_file(
        relative_path(registry.root, record["directory"] + "/" + path, required=True), MAX_IMAGE
    )
    if raw is None or tx.digest(raw) != sha256:
        raise FreezeError("The reviewed figure has changed")
    validate_image(raw, suffix)
    return raw, "image/png" if suffix == ".png" else "image/svg+xml"


def comparison(registry, view):
    """Display bounded excerpts of the selected scientific files and their previously adopted counterparts."""
    record = run_record(registry, view["candidate"]["run"])
    old = view["previous"]
    prior = run_record(registry, old["run"]) if old else None

    def excerpt(run, path):
        if not run or path not in run["files"]:
            return None
        item = run["files"][path]
        result = {"sha256": item["sha256"], "bytes": item["bytes"]}
        suffix = Path(path).suffix.lower()
        if suffix in {".png", ".svg"} and item["bytes"] <= MAX_IMAGE:
            result["figure_run"] = run["id"]
        if suffix in {".csv", ".tsv", ".md", ".txt"}:
            name = run["directory"] + "/" + path
            if tx.file_digest(relative_path(registry.root, name)) != item["sha256"]:
                return {**result, "text": "留存文件与记录不一致"}
            with relative_path(registry.root, name).open("rb") as stream:
                sample = stream.read(2048)
            result.update(
                text=sample.decode("utf-8-sig", errors="replace"), truncated=item["bytes"] > len(sample)
            )
        return result

    selected = view["candidate"]["files"]
    return [
        {
            "path": p,
            "candidate": excerpt(record, p),
            "previous": excerpt(prior, p) if old and p in old["files"] else None,
        }
        for p in selected[:20]
    ]


def main(argv=None):
    cli = argparse.ArgumentParser(prog="accrelith-project results")
    ops = cli.add_subparsers(dest="op", required=True)
    for op in ("start", "finish", "show", "index", "history", "review", "adopt", "flag", "pin-fit", "render"):
        cmd = ops.add_parser(op)
        cmd.add_argument("project", type=Path)
        if op not in {"index", "history", "start"}:
            cmd.add_argument("run")
        if op == "start":
            cmd.add_argument("--id")
            cmd.add_argument("--explore")
            for name in ("code", "data", "data-ref", "method"):
                cmd.add_argument("--" + name, action="append", default=[])
        if op == "finish":
            completion = cmd.add_mutually_exclusive_group(required=True)
            completion.add_argument("--input", type=Path, help="Completion record with fits, checks or notes")
            completion.add_argument("--status", choices=("complete", "incomplete", "failed"))
        if op == "pin-fit":
            cmd.add_argument("fit")
            cmd.add_argument("source")
        if op == "render":
            cmd.add_argument("--output", required=True)
            origin = cmd.add_mutually_exclusive_group(required=True)
            origin.add_argument("--fit", nargs=2, metavar=("RUN", "FIT"))
            origin.add_argument("--series", nargs=3, action="append", metavar=("NAME", "RUN", "FIT"))
            cmd.add_argument("--column", action="append", default=[])
        if op in {"review", "adopt", "flag", "history"}:
            cmd.add_argument("--purpose", required=True)
        if op in {"review", "adopt", "flag"}:
            cmd.add_argument("--output", action="append", default=[])
        if op == "adopt":
            cmd.add_argument("--token", required=True)
            cmd.add_argument(
                "--instruction", help="Optional exact quote of the actual reply in this Codex chat"
            )
        if op == "flag":
            cmd.add_argument("--reason", required=True)
    argv = list(sys.argv[1:] if argv is None else argv)
    command = []
    if argv[:1] == ["render"] and "--" in argv:
        separator = argv.index("--")
        command, argv = argv[separator + 1 :], argv[:separator]
        if not command:
            cli.error("Supply a rendering command after --")
    a = cli.parse_args(argv)
    try:
        if a.op == "start":
            result = start(
                a.project,
                run_id=a.id,
                code=a.code,
                data=a.data,
                data_refs=a.data_ref,
                methods=a.method,
                explore=a.explore,
            )
        elif a.op == "finish":
            payload = (
                json.loads(a.input.read_bytes(), object_pairs_hook=unique_object)
                if a.input
                else {"status": a.status}
            )
            result = finish(a.project, a.run, payload)
        elif a.op == "pin-fit":
            result = fit_outputs.pin(a.project, a.run, a.fit, a.source)
        elif a.op == "render":
            sources = [("main", *a.fit)] if a.fit else a.series
            result = fit_outputs.render(
                a.project, a.run, a.output, sources, columns=a.column, command=command
            )
        elif a.op == "adopt":
            result = adopt(
                a.project,
                a.run,
                a.purpose,
                a.output,
                a.token,
                instruction=a.instruction,
            )
        elif a.op == "flag":
            result = flag(a.project, a.purpose, a.run, a.output, a.reason)
        else:
            with tx.project_lock(a.project):
                registry = protocols.research(a.project)
                if a.op == "review":
                    result = review(registry, a.run, a.purpose, a.output)
                    result["comparison"] = comparison(registry, result)
                elif a.op == "history":
                    result = registry.metadata.get("result_selections", {}).get(purpose_name(a.purpose), [])
                elif a.op == "show":
                    result = run_record(registry, a.run)
                    verify_run(registry, result)
                else:
                    result = index(registry)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (
        FreezeError,
        ValueError,
        OSError,
        KeyError,
        TypeError,
        csv.Error,
        subprocess.CalledProcessError,
    ) as exc:
        print(str(exc), file=sys.stderr)
        return 2
