"""Public migration entry points, historical authority and exact transaction recovery."""

import copy
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
import test_analysis_results as analysis

from accrelith import analysis_results as results
from accrelith import audits, bootstrap, migration_v1, project_checks
from accrelith import project_transaction as tx
from accrelith import protocol_editions as protocols
from accrelith.helper_router import main
from accrelith.project import Project, baseline_bytes, json_bytes, metadata_block
from accrelith.project_format import OPPENCOUNCIL
from accrelith.project_registry import Registry, write_table
from accrelith.store import FreezeError

CAPS = {
    "skill": {"governance_formats": {"accrelith": [1]}},
    "council": {"governance_formats": {"accrelith": [1]}},
}


def study(root, *, workflow=None, namespace=False, kind="research", results_area="Results"):
    anchor = root / (".oppen-project-steward/registry.md" if namespace else "project.md")
    anchor.parent.mkdir(parents=True)
    metadata = {"governance_version": 5, "project_type": kind, "type_history": []}
    if workflow:
        metadata["research_workflow"] = workflow
    text = OPPENCOUNCIL.marker + "\n# Study\nHistorical wording: oppencouncil:v5\n" + metadata_block(metadata)
    text = write_table(text, "roles", ("Role", "Path"), [{"Role": "Results", "Path": results_area}])
    anchor.write_bytes(text.replace("\n", "\r\n").encode())
    project = Project(root, recover=False)
    project.baseline.write_bytes(baseline_bytes(7, project.snapshot()))
    return project


def files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("namespace", [False, True])
def test_cli_preview_apply_and_repeat(tmp_path, namespace, capsys):
    project = study(tmp_path / "study", namespace=namespace)
    root = project.root
    args = [
        "migrate-v1",
        str(root),
        "--council-directory",
        str(tmp_path / "site"),
        "--mcp-root",
        str(tmp_path / "unused-mcp"),
    ]
    plan = tmp_path / "v1.json"
    capsys.readouterr()
    before = files(root)
    assert main([*args, "--check", "--plan", str(root / "plan.json")]) == 2
    assert main([*args, "--check", "--plan", str(plan)]) == 0
    assert files(root) == before
    saved = json.loads(plan.read_bytes())
    assert saved["summary"]["from_workflow"] == "registered-files"
    assert saved["summary"]["to_workflow"] == "protocol-results"
    expected = {project.registry_name, project.relative(project.baseline)}
    if not namespace:
        expected.add(".accrelith-state.json")
    assert {f["path"] for f in saved["writes"]} == expected
    assert main([*args, "--apply", "--plan", str(plan)]) == 0
    imported = Project(root)
    assert imported.run_results and imported.baseline_state()[0]["generation"] == 8
    assert imported.registry == project.registry
    assert b"Historical wording: oppencouncil:v5\r\n" in imported.registry_bytes
    assert (main(["mode", str(root)]), bootstrap.inspect(root, overview=True)["governor"]) == (0, "accrelith")
    assert protocols.edition(Registry(root)) is None and results.index(Registry(root))["current"] == {}
    assert not (root / "Results/current.md").exists()
    after = files(root)
    assert main([*args, "--apply", "--plan", str(plan)]) == 0
    assert main([*args, "--check"]) == 0
    assert files(root) == after


def test_four_module_v5_retains_protocol_run_selection_and_pending_work(tmp_path, monkeypatch):
    monkeypatch.setenv("OPPEN_COUNCIL_STANDARDS_DIR", str(tmp_path / "standards"))
    monkeypatch.delenv("CODEX_THREAD_ID", raising=False)
    project = study(tmp_path / "study", workflow="protocol-results", results_area="Findings")
    root = project.root
    for name, content in (("Scripts/analysis.py", "print(1)\n"), ("Data/raw/cohort.csv", "n\n12\n")):
        (root / name).parent.mkdir(parents=True)
        (root / name).write_text(content)
    effective = analysis.confirm(root, analysis.prepare(root))
    analysis.run(root, "primary")
    analysis.adopt(root, results.review(Registry(root), "primary", "main"))
    analysis.prepare(root, edition="2")
    analysis.run(root, "candidate")
    before = files(root)
    original = Registry(root)
    choices = results.index(original)
    for key in ("protocols", "analysis_runs", "result_selections"):
        assert original.metadata[key]
    saved = migration_v1.check(root, CAPS).public()
    assert files(root) == before and saved["summary"]["formal_result_purposes"] == ["main"]
    manuscript = root / effective["path"]
    original_bytes = manuscript.read_bytes()
    manuscript.write_bytes(original_bytes + b"changed")
    with pytest.raises(FreezeError, match="manuscript changed"):
        migration_v1.apply(root, saved, CAPS)
    manuscript.write_bytes(original_bytes)
    migration_v1.apply(root, saved, CAPS)
    new = Registry(root)
    assert protocols.edition(new)[0] == {k: v for k, v in effective.items() if k != "state"}
    assert protocols.review_view(new, "main")["candidate"]["edition"] == "2"
    assert results.index(new) == choices
    assert choices["current"]["main"]["run"] == "primary"
    for key in ("protocols", "analysis_runs", "result_selections"):
        assert new.metadata[key] == original.metadata[key]
    for name, data in before.items():
        if name not in {project.registry_name, project.relative(project.baseline)}:
            assert (root / name).read_bytes() == data
    analysis.confirm(root, protocols.review_view(new, "main")["candidate"])
    assert protocols.edition(Registry(root))[0]["edition"] == "2"


@pytest.mark.parametrize("namespace", [False, True])
def test_migrated_audits_are_verified_at_original_paths(tmp_path, namespace):
    root = study(tmp_path / "study", namespace=namespace).root
    (root / "source.py").write_text("value = 1\n")
    (root / "check.py").write_text("from source import value\nassert value == 1\n")
    audits.contract(root, "source", source="source.py", risk_reason="Changes the result.")
    audits.contract(root, "source", payload={
        "summary": "Synthetic source contract.",
        "checks": ["check.py"],
        "verification": "Synthetic verification fixture.",
        "limits": "Only checks this fixture.",
    })
    stage = tmp_path / "cleaning"
    stage.mkdir()
    (stage / "report.txt").write_text("Original evidence.\n")
    audits.promote(root, "cleaning", stage)
    before = Registry(root)
    entries = [before.metadata["contract_audits"]["source"], before.metadata["audit_runs"]["cleaning"]]
    migration_v1.apply(root, migration_v1.check(root, CAPS).public(), CAPS)
    assert audits.validate(root) == {"errors": []}
    assert audits.promote(root, "cleaning", stage)["changed_paths"] == []
    for entry in entries:
        assert tx.file_digest(root / entry["path"]) == entry["sha256"]
    (root / "check.py").write_text("assert False\n")
    (root / entries[1]["path"]).with_name("report.txt").write_text("Changed.\n")
    assert [item["path"] for item in audits.validate(root)["errors"]] == ["source", "cleaning"]


def test_historical_inventory_preserves_listed_aliases_and_checks_other_outputs(tmp_path):
    root = study(tmp_path / "study", results_area="outputs").root
    area = root / "outputs"
    area.mkdir()
    (area / "old.csv").write_text("n\n1\n")
    try:
        (area / "alias.csv").symlink_to("old.csv")
        (area / "alias-chain.csv").symlink_to("alias.csv")
    except OSError as error:
        if os.name != "nt" or getattr(error, "winerror", None) != 1314:
            raise
        pytest.skip("Windows symlink creation needs developer mode or elevated privileges")
    migration_v1.apply(root, migration_v1.check(root, CAPS).public(), CAPS)
    before = project_checks.validate(root)
    assert len(before["errors"]) == 3
    registry = Registry(root)
    name = "Audit/Migration/historical.json"
    raw = json_bytes({
        "schema_version": 1,
        "migration_id": registry.metadata["workflow_migration"]["operation_id"],
        "files": {"outputs/old.csv": {"sha256": tx.file_digest(area / "old.csv"), "bytes": 4}},
        "aliases": {"outputs/alias.csv": "old.csv", "outputs/alias-chain.csv": "alias.csv"},
    })
    registry.metadata["historical_outputs"] = {"path": name, "sha256": tx.digest(raw)}
    registry.commit(writes={name: raw})
    assert project_checks.validate(root)["state"] == "MANAGED_READY"
    assert project_checks.index(root)["historical_outputs"]["path"] == name
    assert results.choices(Registry(root)) == {}
    (area / "new.csv").write_text("n\n2\n")
    (area / "new-alias.csv").symlink_to("old.csv")
    errors = project_checks.validate(root)["errors"]
    assert {error["path"] for error in errors} == {"outputs/new.csv", "outputs/new-alias.csv"}
    (area / "alias.csv").unlink()
    (area / "alias.csv").symlink_to("new.csv")
    errors = project_checks.validate(root)["errors"]
    assert any("Historical output alias" in error["reason"] for error in errors)
    (root / name).write_bytes(raw + b"\n")
    assert any("inventory changed" in error["reason"] for error in project_checks.validate(root)["errors"])


def test_plan_rejects_wrong_project_changed_inputs_and_old_service(tmp_path):
    p = study(tmp_path / "one")
    other = study(tmp_path / "two")
    saved = migration_v1.check(p.root, CAPS).public()
    with pytest.raises(FreezeError, match="different project"):
        migration_v1.apply(other.root, saved, CAPS)
    tampered = copy.deepcopy(saved)
    tampered["summary"]["from_workflow"] = "anything"
    with pytest.raises(FreezeError, match="checksum"):
        migration_v1.apply(p.root, tampered, CAPS)
    wrong = {**CAPS, "mcp": {"required": True, "governance_versions": [1, 5]}}
    blocked = migration_v1.check(p.root, wrong).public()
    assert any("mcp" in msg for msg in blocked["blockers"])
    with pytest.raises(FreezeError, match="blocked"):
        migration_v1.apply(p.root, blocked, wrong)
    with pytest.raises(FreezeError, match="changed"):
        migration_v1.apply(p.root, saved, wrong)
    registry = Registry(p.root)
    registry.metadata["study_note"] = "later decision"
    registry.commit()
    with pytest.raises(FreezeError, match="changed"):
        migration_v1.apply(p.root, saved, CAPS)
    assert Project(p.root).skill == "oppencouncil"
    for malformed in (None, {"accrelith": True}, {"accrelith": [True]}, {"accrelith": "1"}):
        caps = {**CAPS, "mcp": {"governance_formats": malformed}}
        assert migration_v1.check(p.root, caps).report["blockers"]


@pytest.mark.parametrize(
    "filename", ["Findings/current.md", "Findings/runs/old/table.csv", ".accrelith-state.json"]
)
def test_project_owned_destinations_are_preserved(tmp_path, filename):
    p = study(tmp_path / "study", results_area="Findings")
    saved = migration_v1.check(p.root, CAPS).public()
    path = p.root / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("historical material")
    blocked = migration_v1.check(p.root, CAPS).public()
    assert blocked["blockers"]
    for plan in (saved, blocked):
        with pytest.raises(FreezeError):
            migration_v1.apply(p.root, plan, CAPS)
    assert path.read_text() == "historical material" and Project(p.root).skill == "oppencouncil"


def test_interrupted_switch_recovers_before_dispatch_and_concurrent_replay(tmp_path):
    p = study(tmp_path / "study")
    saved = migration_v1.check(p.root, CAPS).public()
    before = files(p.root)
    crash = """
import json, os, sys
from accrelith import migration_v1
p, plan, caps = sys.argv[1:]
def fault(phase, path):
    if phase == 'written' and path == 'project.md':
        os._exit(91)
migration_v1.apply(p, json.loads(plan), json.loads(caps), fault=fault)
"""
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])}
    crashed = subprocess.run(
        [sys.executable, "-c", crash, str(p.root), json.dumps(saved), json.dumps(CAPS)], env=env, check=False
    )
    assert crashed.returncode == 91
    assert main(["migrate-v1", str(p.root), "--check"]) == 2
    assert tx.pending_stage(p.root) is not None
    assert main(["validate", str(p.root)]) == 0
    assert tx.pending_stage(p.root) is None and Project(p.root).skill == "oppencouncil"
    assert all((p.root / name).read_bytes() == data for name, data in before.items())
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(migration_v1.apply, p.root, saved, CAPS) for _ in range(2)]
        assert sorted(bool(f.result()["changed_paths"]) for f in futures) == [False, True]
    assert Project(p.root).run_results


def test_general_project_is_not_retyped(tmp_path):
    project = study(tmp_path / "general", kind="general")
    before = files(project.root)
    with pytest.raises(FreezeError, match="research"):
        migration_v1.check(project.root, CAPS)
    assert files(project.root) == before
