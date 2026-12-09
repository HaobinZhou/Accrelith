"""Explicitly move one OppenCouncil v5 research registry into Accrelith Protocol/Results."""

from __future__ import annotations

import json
import re

from . import analysis_results, migration, protocol_editions
from . import project_transaction as tx
from .definitions import state
from .project import Project, json_bytes, metadata_block, unique_object
from .project_format import ACCRELITH, OPPENCOUNCIL
from .project_registry import Registry, read_table, relative_path, within
from .store import MAX_JSON, FreezeError, FreezeStore, now

OPERATION = "migrate-v1"
WORKFLOW = "protocol-results"


def native_registry(project, receipt):
    text = project.registry_bytes.decode("utf-8")
    start = text.index(OPPENCOUNCIL.section("metadata", "start"))
    close = OPPENCOUNCIL.section("metadata", "end")
    end = text.index(close, start) + len(close)
    metadata = dict(
        project.metadata,
        governor=ACCRELITH.governor,
        governance_version=ACCRELITH.version,
        research_workflow=WORKFLOW,
        workflow_migration=receipt,
    )
    block = metadata_block(metadata)
    if "\r\n" in text[start:end]:
        block = block.replace("\n", "\r\n")
    text = text[:start] + block + text[end:]
    return re.sub(
        r"^" + re.escape(OPPENCOUNCIL.marker) + r"(?=\r?$)",
        ACCRELITH.marker,
        text,
        count=1,
        flags=re.MULTILINE,
    ).encode("utf-8")


def protocol_inputs(registry, planner):
    """Pin native editions to their original decision owners without acquiring a writer lock."""
    owners = registry.metadata.get("protocols", {})
    if not owners:
        return
    store = FreezeStore(registry.root, recover_project=False)
    indexed = store._manifest()["question_ids"]
    planner.read("Freeze/manifest.json")
    for owner in owners.values():
        qid = owner["question_id"]
        if qid not in indexed:
            raise FreezeError("Protocol owner is missing from the Freeze manifest: " + qid)
        planner.read(f"Freeze/questions/{qid}.json")
        definition = state(store._question(qid))
        versions = definition["versions"]
        if definition["draft"]:
            versions = [*versions, definition["draft"]]
        for version in versions:
            if not version["text"]:
                continue
            descriptor = json.loads(version["text"], object_pairs_hook=unique_object)
            protocol_editions.manuscript(registry.root, descriptor, owner)
            planner.reads[descriptor["path"]] = descriptor["sha256"]


def result_destinations(registry, planner, blockers):
    """Check only the names the native recorder must own, including custom Results roles."""
    area = registry.roles()["results"]
    runs, current = area + "/runs", area + "/current.md"
    outputs = registry.outputs()
    for output in outputs:
        if output["path"] == current or within(output["path"], runs):
            blockers.append("A registered output owns a native Results path: " + output["path"])
    directory = relative_path(registry.root, runs, directory=True)
    known = set()
    for identifier, entry in registry.metadata.get("analysis_runs", {}).items():
        record = analysis_results.run_record(registry, identifier)
        known.add(record["directory"])
        planner.reads[record["directory"] + "/manifest.json"] = entry["sha256"]
    if directory.is_dir():
        for child in sorted(directory.iterdir()):
            if child.name == ".DS_Store":
                continue
            path = child.relative_to(registry.root).as_posix()
            if path not in known or child.is_symlink() or not child.is_dir():
                blockers.append("An existing path has no matching native run: " + path)
    current_hash = tx.file_digest(relative_path(registry.root, current))
    planner.reads[current] = current_hash
    if analysis_results.choices(registry):
        if tx.digest(analysis_results.current_note(registry)) != current_hash:
            blockers.append("The result index differs from its recorded human selections: " + current)
    elif current_hash is not None:
        blockers.append("An existing file owns the native result index path: " + current)
    relative_path(registry.root, "Protocol/editions", directory=True)
    return outputs


def check(root, capabilities, *, created_at=None):
    planner = migration.Planner(root)
    if tx.pending_stage(planner.root):
        raise FreezeError("RECOVERY_REQUIRED: run validate before checking migration")
    registry = Registry(planner.root, recover=False)
    project = registry.project
    if project.project_type != "research":
        raise FreezeError("migrate-v1 is for research projects with a Protocol and Results")
    source = project.metadata.get("research_workflow", "registered-files")
    created_at = created_at or now()
    if project.format == ACCRELITH:
        if not project.run_results:
            raise FreezeError("migrate-v1 requires an OppenCouncil v5 research project")
        return planner.finish(
            {}, capabilities, created_at, "research", [], [], {"already_native": True}, operation=OPERATION
        )
    if project.format != OPPENCOUNCIL or source not in {"registered-files", WORKFLOW}:
        raise FreezeError("Expected an OppenCouncil v5 research project with a supported workflow")
    blockers = []
    for name in sorted({"council", "skill"} | set(capabilities)):
        component = capabilities.get(name, {})
        if name not in {"council", "skill"} and not component.get("required", True):
            continue
        formats = component.get("governance_formats")
        versions = formats.get(ACCRELITH.governor) if isinstance(formats, dict) else None
        if (
            component.get("error")
            or not isinstance(versions, list)
            or not any(type(version) is int and version == ACCRELITH.version for version in versions)
        ):
            blockers.append(name + " must support accrelith:v1 for this project")
    if planner.read("Freeze/.decision-transaction.json") is not None:
        blockers.append("Recover the pending Freeze decision with the original governor before migration")
    if "workflow_migration" in project.metadata:
        blockers.append("The source registry already has a workflow_migration record; reconcile it first")
    try:
        protocol_inputs(registry, planner)
        outputs = result_destinations(registry, planner, blockers)
    except (KeyError, TypeError, AttributeError) as error:
        raise FreezeError("Malformed Protocol or Results registration in the source project") from error
    old_baseline = project.relative(project.baseline)
    planner.reads[old_baseline] = tx.file_digest(project.baseline)
    destination = ".accrelith-state.json"
    if not project.namespaced:
        planner.reads[destination] = tx.file_digest(tx.safe_destination(project.root, destination))
        if planner.reads[destination] is not None:
            blockers.append("The new managed baseline path is occupied: " + destination)
    operation_id = tx.digest(
        json_bytes(
            [
                OPERATION,
                str(project.root),
                created_at,
                tx.digest(project.registry_bytes),
                capabilities,
                planner.reads,
                blockers,
            ]
        )
    )
    receipt = {
        "from_governor": project.skill,
        "from_version": project.format.version,
        "from_workflow": source,
        "at": created_at,
        "operation_id": operation_id,
    }
    raw = native_registry(project, receipt)
    if len(raw) > MAX_JSON:
        blockers.append("Converted registry exceeds the supported size: " + project.registry_name)
    writes, _, managed_reads = project.prepare_writes({project.registry_name: raw})
    planner.reads.update(managed_reads)
    if not project.namespaced:
        writes[destination] = writes[old_baseline]
        writes[old_baseline] = None
    summary = {
        **receipt,
        "to_governor": ACCRELITH.governor,
        "to_version": ACCRELITH.version,
        "to_workflow": WORKFLOW,
        "registry": project.registry_name,
        "canonical_registrations": len(read_table(registry.text, "canonical")),
        "registered_outputs": len(outputs),
        "protocol_scopes": sorted(registry.metadata.get("protocols", {})),
        "runs": len(registry.metadata.get("analysis_runs", {})),
        "formal_result_purposes": sorted(registry.metadata.get("result_selections", {})),
    }
    return planner.finish(
        writes, capabilities, created_at, "research", blockers, [], summary, operation=OPERATION
    )


def apply(root, saved_plan, capabilities, *, fault=None):
    migration.validate_saved_plan(root, saved_plan)
    if (
        saved_plan.get("operation") != OPERATION
        or not isinstance(saved_plan.get("summary"), dict)
        or not isinstance(saved_plan.get("created_at"), str)
    ):
        raise FreezeError("Expected a saved migrate-v1 plan")
    with tx.project_lock(root) as root:
        tx.recover_locked(root)
        current = Project(root, recover=False)
        receipt = current.metadata.get("workflow_migration")
        operation_id = receipt.get("operation_id") if isinstance(receipt, dict) else None
        if (
            current.format == ACCRELITH
            and current.run_results
            and operation_id
            and not saved_plan.get("blockers")
            and operation_id == saved_plan["summary"].get("operation_id")
        ):
            current.baseline_state()
            return {"changed_paths": [], "already_native": True, "replayed": True}
        plan = check(root, capabilities, created_at=saved_plan["created_at"])
        if plan.report != saved_plan:
            raise FreezeError("Migration inputs, capabilities or plan changed; run --check again")
        if plan.report["blockers"]:
            raise FreezeError("Migration is blocked: " + "; ".join(plan.report["blockers"]))
        if not plan.writes:
            return {"changed_paths": [], "already_native": True}

        def verify():
            project = Project(root, recover=False)
            project.baseline_state()
            if project.format != ACCRELITH or not project.run_results:
                raise FreezeError("The migrated project did not open as accrelith:v1 protocol-results")

        return tx.apply(
            root,
            plan.writes,
            expected={p: plan.report["read_set"][p] for p in plan.writes},
            read_set=plan.report["read_set"],
            verify=verify,
            fault=fault,
        )
