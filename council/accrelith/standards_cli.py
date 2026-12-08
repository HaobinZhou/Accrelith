"""Local standards helper. Ordinary resolution never writes a learning record."""

from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

from .project import unique_object
from .standard_activation import context, resolve
from .standards import Standards
from .store import FreezeError


def parser():
    cli = argparse.ArgumentParser(prog="accrelith-project standards")
    op = cli.add_subparsers(dest="op", required=True)
    search = op.add_parser("search", help="Search bundled and vault standards, or local proposals")
    search.add_argument("query", nargs="?", default="")
    search.add_argument("--proposed", action="store_true")
    op.add_parser("history").add_argument("id")
    op.add_parser("refresh-reviews", help="Refresh native Markdown review pages in the bound vault")
    op.add_parser("organize-vault", help="Group working notes by subject and verify their history")
    ui = op.add_parser("vault-action", help="Obsidian's local standard editor")
    ui.add_argument("--in-vault", required=True, type=Path)
    change = op.add_parser("change", help="Apply a version-checked, idempotent local event")
    change.add_argument("--input", type=Path, required=True)
    bind = op.add_parser("migrate-vault", help="Verify legacy records and bind a local Obsidian vault")
    bind.add_argument("vault", type=Path)
    bind.add_argument(
        "--review-host", action="store_true", help="This machine processes native review checkboxes"
    )
    edit = op.add_parser("preview")
    edit.add_argument("id")
    edit.add_argument("--in-vault", type=Path)
    match = op.add_parser("resolve", help="Show current standards for one project and output")
    match.add_argument("project", type=Path)
    match.add_argument("--output", help="Project-relative output path")
    match.add_argument("--kind")
    match.add_argument("--experiment", help="Registered experiment ID; inferred for experiment paths")
    check = op.add_parser("check", help="Run an applicable pinned check and record it with this output")
    check.add_argument("project", type=Path)
    check.add_argument("--output", required=True, help="Project-relative file in an open analysis run")
    check.add_argument("--standard", help="Select an ID when several executable checks apply")
    contract = op.add_parser(
        "bind-contract", help="Bind a human-confirmed project F to a project or experiment"
    )
    contract.add_argument("project", type=Path)
    contract.add_argument("question")
    contract.add_argument("version", type=int)
    contract.add_argument("sha256")
    contract.add_argument("--experiment")
    contract.add_argument("--previous", help="Current bound hash when replacing an existing binding")
    for name in ("method", "field", "confirmed-setting"):
        match.add_argument("--" + name, action="append", default=[])
    for name in ("run", "export"):
        asset = op.add_parser(name)
        asset.add_argument("--pin", help="Require the exact still-effective resolved revision")
        if name == "run":
            asset.add_argument("--record-run", help="Retain the check receipt in this open Run ID")
            asset.add_argument("--project", type=Path)
            asset.add_argument("--target", help="Run-relative output checked by the tool")
        asset.add_argument("id")
        asset.add_argument("version", type=int)
        asset.add_argument("asset")
        if name == "run":
            asset.add_argument("args", nargs=argparse.REMAINDER)
        else:
            asset.add_argument("destination", type=Path)
    return cli


def recorded_check(lib, project, run_id, target, identifier, version, asset, pin, params):
    from .analysis_results import record_check

    spec, content = lib.asset(identifier, version, asset, pin=pin)
    if spec["type"] != "python":
        raise FreezeError("Only a pinned Python tool can be run")
    tool = {
        "id": identifier,
        "version": version,
        "asset": asset,
        "sha256": spec["sha256"],
        "revision_sha256": pin,
    }
    with tempfile.TemporaryDirectory(prefix="accrelith-asset-") as directory:
        path = Path(directory) / "asset.py"
        path.write_bytes(content)

        def execute():
            result = subprocess.run(
                [sys.executable, "-I", str(path), *params],
                cwd=project,
                capture_output=True,
                text=True,
                errors="replace",
                check=False,
            )
            lib.asset(identifier, version, asset, pin=pin)
            return result

        receipt, location = record_check(project, run_id, target, tool, params, execute)
    return {**tool, "run": run_id, "target": target, "receipt": location, "exit_code": receipt["exit_code"]}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    params = []
    if argv[:1] == ["check"] and "--" in argv:
        separator = argv.index("--")
        argv, params = argv[:separator], argv[separator + 1 :]
    args = parser().parse_args(argv)
    try:
        lib = Standards()
        code = 0
        if args.op == "vault-action":
            from .standard_editor import MAX_REQUEST, action

            raw = sys.stdin.buffer.read(MAX_REQUEST + 1)
            if len(raw) > MAX_REQUEST:
                raise FreezeError("无效的编辑请求")
            result = action(lib, args.in_vault, json.loads(raw, object_pairs_hook=unique_object))
        elif args.op == "organize-vault":
            from .standard_catalog import organize
            from .standard_review import refresh

            if not lib.review_host:
                raise FreezeError("请在负责确认的 Council 主机整理 Vault")
            result = organize(lib)
            refresh(lib)
        elif args.op == "refresh-reviews":
            from .standard_review import refresh

            if not lib.review_host:
                raise FreezeError("Only the designated local review host processes Obsidian checkboxes")
            result = refresh(lib)
        elif args.op == "migrate-vault":
            from .standard_migration import migrate

            result = migrate(lib, args.vault, review_host=args.review_host)
        elif args.op == "preview":
            if args.in_vault and args.in_vault.resolve() != lib.vault.root.parent.resolve():
                raise FreezeError("This Council installation is bound to a different vault")
            result = lib.preview(args.id)
        elif args.op in {"search", "history"}:
            result = (
                lib.list(args.query, proposed=args.proposed, bundled=True)
                if args.op == "search"
                else lib.list(history=args.id)
            )
        elif args.op == "change":
            request = json.loads(args.input.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
            result = lib.change(request, base=args.input.resolve().parent)
        elif args.op == "bind-contract":
            from .evidence_contracts import bind

            result = bind(
                args.project,
                {"question_id": args.question, "version": args.version, "text_sha256": args.sha256},
                experiment=args.experiment,
                previous=args.previous,
            )
        elif args.op == "resolve":
            facts = context(
                args.project,
                args.output,
                kind=args.kind,
                methods=args.method,
                columns=args.field,
                experiment=args.experiment,
            )
            settings = {}
            for setting in args.confirmed_setting:
                k, sep, v = setting.partition("=")
                if not sep or not k or not v or k in settings:
                    raise FreezeError("Use one name=value per confirmed project setting")
                settings[k] = v
            result = resolve(lib, facts, confirmed_settings=settings)
            code = 2 if result["conflicts"] else 0
        elif args.op == "check":
            facts = context(args.project, args.output)
            if "run" not in facts:
                raise FreezeError("Choose an output in an open analysis run for a recorded check")
            resolved = resolve(lib, facts)
            checks = {
                r["id"]: r for r in resolved["applicable"] if r["execution"]["mode"] == "required_check"
            }
            if not checks:
                if resolved["conflicts"]:
                    raise FreezeError(
                        "Use standards resolve to inspect the conflicting requirements for this output"
                    )
                raise FreezeError("No executable Standard is required for this output")
            if args.standard is None and len(checks) != 1:
                raise FreezeError("Select one applicable check with --standard: " + ", ".join(checks))
            rule = checks.get(args.standard) if args.standard is not None else next(iter(checks.values()))
            if rule is None:
                raise FreezeError("This Standard has no required check for this output: " + args.standard)
            result = recorded_check(
                lib,
                args.project,
                facts["run"],
                facts["run_target"],
                rule["id"],
                rule["version"],
                rule["execution"]["asset"],
                rule["revision_sha256"],
                params,
            )
            code = result["exit_code"]
        elif args.op == "run" and any((args.record_run, args.project, args.target)):
            if not all((args.record_run, args.project, args.target, args.pin)):
                raise FreezeError("Recording requires --project, --record-run, --target and --pin")
            params = args.args[1:] if args.args[:1] == ["--"] else args.args
            result = recorded_check(
                lib,
                args.project,
                args.record_run,
                args.target,
                args.id,
                args.version,
                args.asset,
                args.pin,
                params,
            )
            # Preserve the two JSON lines consumed by existing recorded-run clients.
            print(json.dumps({k: result[k] for k in ("id", "version", "asset", "sha256")}), flush=True)
            print(json.dumps({k: result[k] for k in ("receipt", "exit_code")}))
            return result["exit_code"]
        else:
            spec, content = lib.asset(args.id, args.version, args.asset, pin=args.pin)
            result = {"id": args.id, "version": args.version, "asset": args.asset, "sha256": spec["sha256"]}
            if args.op == "run":
                if spec["type"] != "python":
                    raise FreezeError("Only a pinned Python tool can be run; export other assets")
                with tempfile.TemporaryDirectory(prefix="accrelith-asset-") as directory:
                    path = Path(directory) / "asset.py"
                    path.write_bytes(content)
                    params = args.args[1:] if args.args[:1] == ["--"] else args.args
                    print(json.dumps({**result, "recorded": False}), flush=True)
                    command = [sys.executable, "-I", str(path), *params]
                    run = subprocess.run(command, check=False)
                    if args.pin:
                        lib.asset(args.id, args.version, args.asset, pin=args.pin)
                    return run.returncode
            with args.destination.open("xb") as stream:
                stream.write(content)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return code
    except (FreezeError, KeyError, TypeError, ValueError, OSError, sqlite3.Error) as exc:
        print(str(exc), file=sys.stderr)
        return 2
