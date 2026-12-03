"""Generate research tables and figures from the bytes owned by named analysis fits."""

import csv
import subprocess
import tempfile
from pathlib import Path, PurePosixPath

from . import project_transaction as tx
from . import protocol_editions as protocols
from .output_rules import IGNORED_AREAS, RESULT_KINDS
from .project_registry import relative_path, within
from .store import FreezeError, require_text


def artifact_path(registry, run, path):
    name = PurePosixPath(path)
    if (
        not name.parts
        or name.is_absolute()
        or name.as_posix() != path
        or ".." in name.parts
        or name.parts[0] in {"code", "validation", "manifest.json", *tx.RESERVED}
        or any(part in IGNORED_AREAS for part in name.parts)
    ):
        raise FreezeError("Choose an ordinary run-relative artifact path outside managed storage")
    return relative_path(registry.root, run["directory"] + "/" + path)


def pin(root, run_id, fit, path):
    from .analysis_results import run_record, save_run

    fit = require_text(fit, "Fit ID")
    with tx.project_lock(root):
        registry = protocols.research(root)
        run = run_record(registry, run_id)
        if run["status"] != "running":
            raise FreezeError("Retain fit estimates in their open estimation run")
        item = tx.FileSource.checked(artifact_path(registry, run, path))
        saved = {"path": path, "sha256": item.sha256}
        fits = run.setdefault("pinned_fits", {})
        if fit in fits:
            if fits[fit] == saved:
                return saved
            raise FreezeError("The retained estimates for this Fit ID have already been pinned")
        if path in run.get("fit_outputs", {}) or any(v["path"] == path for v in fits.values()):
            raise FreezeError("Each new fit needs its own retained source of estimates")
        fits[fit] = saved
        save_run(registry, run, {}, {run["directory"] + "/" + path: item.sha256})
        return saved


def source(registry, target, run_id, fit):
    from .analysis_results import run_record

    origin = target if run_id == target["id"] else run_record(registry, run_id)
    if target["scope"] == "main" and origin["scope"] != "main":
        raise FreezeError("A formal presentation requires a formal estimation run")
    if origin["status"] == "complete":
        path = origin["fits"].get(fit)
        if not path or list(origin["fits"].values()).count(path) != 1:
            raise FreezeError("Choose an identifiable, fit-specific file of retained estimates")
        sha = origin["files"][path]["sha256"]
    elif origin is target and origin["status"] == "running" and fit in origin.get("pinned_fits", {}):
        pinned = origin["pinned_fits"][fit]
        path, sha = pinned["path"], pinned["sha256"]
    else:
        raise FreezeError("Choose a completed estimation run or pin this open run's fit before reading it")
    protocols.pinned(registry, origin["protocol"])
    ref = {
        "run": run_id,
        "fit": fit,
        "file": path,
        "sha256": sha,
        "protocol_sha256": origin["protocol"]["sha256"],
        "protocol_path": origin["protocol"]["path"],
    }
    if run_id != target["id"]:
        ref["manifest_sha256"] = registry.metadata["analysis_runs"][run_id]["sha256"]
    return ref


def sources_for(record, paths):
    bindings = record.get("fit_outputs", {})
    return {path: bindings[path]["sources"] for path in paths if path in bindings}


def dependencies(registry, record, paths):
    """Verified project-relative files underlying the selected, recorder-generated artifacts."""
    reads = {}
    for path in paths:
        binding = record.get("fit_outputs", {}).get(path)
        if not binding:
            continue
        reads[record["directory"] + "/" + path] = binding["sha256"]
        for ref in binding["sources"].values():
            entry = registry.metadata["analysis_runs"][ref["run"]]
            if ref["run"] != record["id"]:
                if entry["sha256"] != ref["manifest_sha256"]:
                    raise FreezeError("The originating fit manifest changed: " + ref["run"])
                reads[entry["path"] + "/manifest.json"] = ref["manifest_sha256"]
            reads[ref["protocol_path"]] = ref["protocol_sha256"]
            reads[entry["path"] + "/" + ref["file"]] = ref["sha256"]
    return reads


def fit_data_inputs(registry, paths):
    """Recognize retained estimates passed through the ordinary data-input interface."""
    from .analysis_results import run_record

    for run_id, entry in registry.metadata.get("analysis_runs", {}).items():
        prefix = entry["path"] + "/"
        local = {p[len(prefix) :] for p in paths if p.startswith(prefix)}
        if local:
            run = run_record(registry, run_id)
            if local.intersection(run.get("fits", {}).values()) or local.intersection(
                run.get("fit_outputs", {})
            ):
                return True
    return False


def merge_fits(run, supplied, files, reads, complete):
    fits = dict(supplied)
    for fit, pin in run.get("pinned_fits", {}).items():
        path = pin["path"]
        if fit in fits and fits[fit] != path:
            raise FreezeError("The declared fit disagrees with its pinned source: " + fit)
        if files.get(path, {}).get("sha256") != pin["sha256"]:
            if not complete:
                continue
            raise FreezeError("The source pinned for this fit has changed: " + fit)
        fits[fit] = path
        reads[run["directory"] + "/" + path] = pin["sha256"]
    return fits


def selection_issue(record, path):
    if "fit_outputs" not in record or path in record["fits"].values() or path in record["fit_outputs"]:
        return None
    if within(path, "diagnostics") or within(path, "validation"):
        return None
    presentation = (
        within(path, "tables")
        or within(path, "figures")
        or path in record["output_fits"]
        or PurePosixPath(path).suffix.lower() in RESULT_KINDS["figure"] | {".csv", ".tsv", ".xlsx"}
    )
    if presentation and (record["fits"] or record.get("uses_retained_fits") or record["fit_outputs"]):
        return "generate this fitted output from its named Run/Fit with results render"
    return None


IDENTITY_COLUMNS = ("council_series", "council_run", "council_fit")


def write_table(output, staged, refs, columns):
    """Project cells from each selected source; generate series identities beside the values."""
    if output.suffix.lower() != ".csv":
        raise FreezeError("Use a renderer for non-CSV presentation formats")
    selected = list(columns)
    with output.open("x", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        for index, (series, item) in enumerate(staged.items()):
            if item.suffix.lower() not in (".csv", ".tsv"):
                raise FreezeError("Use a renderer for non-tabular fit sources")
            with item.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.reader(stream, delimiter="\t" if item.suffix.lower() == ".tsv" else ",")
                header = next(reader, [])
                if not header or any(not key for key in header) or len(set(header)) != len(header):
                    raise FreezeError("Fit tables need a nonempty header with distinct column names")
                if not selected:
                    selected = header
                if (
                    set(selected).intersection(IDENTITY_COLUMNS)
                    or len(set(selected)) != len(selected)
                    or set(selected) - set(header)
                    or (not columns and header != selected)
                ):
                    raise FreezeError("Choose compatible, distinctly named columns from the retained fits")
                if index == 0:
                    writer.writerow([*IDENTITY_COLUMNS, *selected])
                positions = [header.index(column) for column in selected]
                for row in reader:
                    if len(row) != len(header):
                        raise FreezeError("A source row does not match its fit table header")
                    writer.writerow(
                        [series, refs[series]["run"], refs[series]["fit"], *(row[i] for i in positions)]
                    )
    return selected


def render(root, run_id, output, sources, *, columns=(), command=()):
    from .analysis_results import run_record, save_run

    if not sources or (command and columns):
        raise FreezeError("Choose fit sources and either a CSV projection or a rendering command")
    with tempfile.TemporaryDirectory(prefix="accrelith-fit-") as temp:
        workspace = Path(temp)
        with tx.project_lock(root):
            registry = protocols.research(root)
            target = run_record(registry, run_id)
            destination = artifact_path(registry, target, output)
            if target["status"] != "running" or destination.exists():
                raise FreezeError("Choose a new presentation path in an open run")
            refs, staged, reads, staged_code = {}, {}, {}, {}
            for name, owner, fit in sources:
                name = require_text(name, "series", 160)
                if name in refs:
                    raise FreezeError("Each presented series needs one distinct name")
                ref = source(registry, target, owner, fit)
                refs[name] = ref
                origin = registry.metadata["analysis_runs"][owner]["path"]
                key = origin + "/" + ref["file"]
                reads[key] = ref["sha256"]
                reads[ref["protocol_path"]] = ref["protocol_sha256"]
                if owner != run_id:
                    reads[origin + "/manifest.json"] = ref["manifest_sha256"]
                source_path = relative_path(registry.root, key, required=True)
                temp_path = workspace / "fits" / str(len(refs)) / source_path.name
                temp_path.parent.mkdir(parents=True)
                tx.atomic_write(
                    temp_path, tx.FileSource(source_path, ref["sha256"], source_path.stat().st_size)
                )
                staged[name] = temp_path
            parameters = {"{fit:" + name + "}": path for name, path in staged.items()}
            if len(staged) == 1:
                parameters["{fit}"] = next(iter(staged.values()))
            made = workspace / "output" / destination.name
            made.parent.mkdir()
            parameters["{output}"] = made
            if command:
                for key, code in target["code"].items():
                    original = target["directory"] + "/" + code["path"]
                    path = relative_path(registry.root, original, required=True)
                    reads[original] = code["sha256"]
                    temp_path = workspace / "code" / key
                    temp_path.parent.mkdir(parents=True, exist_ok=True)
                    tx.atomic_write(temp_path, tx.FileSource(path, code["sha256"], path.stat().st_size))
                    parameters["{code:" + key + "}"] = temp_path
                    staged_code[temp_path] = code["sha256"]
        binding = {"sources": refs}
        if command:
            resolved = [str(parameters.get(arg, arg)) for arg in command]
            if (
                str(made) not in resolved
                or not set(map(str, staged.values())).issubset(resolved)
                or not any(arg in parameters and arg.startswith("{code:") for arg in command)
            ):
                raise FreezeError("Pass the captured producer, every named fit and {output} to the renderer")
            subprocess.run(resolved, cwd=workspace, check=True)
            binding.update(method="renderer", command=list(command))
        else:
            binding.update(method="csv", columns=write_table(made, staged, refs, columns))
        generated = tx.FileSource.checked(made)
        staged_inputs = {path: refs[name]["sha256"] for name, path in staged.items()}
        if any(tx.file_digest(path) != sha for path, sha in (staged_inputs | staged_code).items()):
            raise FreezeError("The rendering process changed a staged input")
        binding["sha256"] = generated.sha256
        with tx.project_lock(root):
            registry = protocols.research(root)
            target = run_record(registry, run_id)
            if target["status"] != "running" or output in target.get("fit_outputs", {}):
                raise FreezeError("The presentation run or destination changed during generation")
            dest = target["directory"] + "/" + output
            reads[dest] = None
            target.setdefault("fit_outputs", {})[output] = binding
            save_run(registry, target, {dest: generated}, reads)
        return binding
