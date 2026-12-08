"""Exercise the local learning contract, including behavioral failure modes of the pilot asset."""

import csv
import importlib.util
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from accrelith import standard_activation as activation
from accrelith.bootstrap import create
from accrelith.helper_router import main
from accrelith.standards import Standards, sha
from accrelith.store import FreezeError

EXAMPLE = Path(__file__).resolve().parents[2] / "examples/risk-difference"


def body(**changes):
    return {
        "title": "Test requirement",
        "requirement": "Use the agreed unit",
        "when": {},
        "strength": "required",
        **changes,
    }


def event(action="adopt", identifier="TEST-1", version=0, **kwargs):
    request = {
        "id": identifier,
        "expected": version,
        "action": action,
        "request_id": f"{identifier}/{action}/{version}",
        **kwargs,
    }
    if action == "propose" and not kwargs.get("body", {}).get("when", {}).get("project"):
        request["proposal_review"] = {"gap": "Units are unspecified", "impact": "Future exports use one unit"}
    if action != "propose":
        request["authorization"] = {"source": "conversation", "instruction": "Use the agreed unit in future."}
    return request


@pytest.mark.parametrize("scope", [{}, {"methods": ["ccw"]}])
def test_parent_version_check_stays_local_without_global_gap_and_impact(tmp_path, scope):
    lib = Standards(tmp_path / "standards")
    request = event("propose", body=body(requirement="Verify this study against parent v9", when=scope))
    evidence = request.pop("proposal_review")
    with pytest.raises(FreezeError, match="proposal_review"):
        lib.change(request, base=tmp_path)
    assert lib.list(proposed=True) == []
    request["body"]["when"] = {"project": str(tmp_path)}
    lib.change(request, base=tmp_path)
    assert lib.preview("TEST-1")["proposal_review"] is None
    global_request = event("propose", "TEST-2", body=body(when=scope))
    lib.change(global_request, base=tmp_path)
    assert lib.preview("TEST-2")["proposal_review"] == evidence


def test_routine_reads_never_create_storage(tmp_path):
    library = Standards(tmp_path / "absent")
    project = tmp_path / "project"
    create(project, project_type="research")
    facts = activation.context(project, "Results/planned.csv")
    assert activation.resolve(library, facts)["applicable"] == []
    assert library.list() == [] and not library.directory.exists()


def test_public_authoring_lookup_without_a_vault_and_local_precedence(tmp_path, monkeypatch, capsys):
    directory = tmp_path / "library"
    monkeypatch.setenv("ACCRELITH_STANDARDS_DIR", str(directory))
    lib = Standards()
    identifier = "STANDARD-WRITING"
    project = tmp_path / "project"
    create(project, project_type="general")

    def cli(*args):
        assert main(["standards", *args]) == 0
        return json.loads(capsys.readouterr().out)

    released, = cli("search", identifier.lower())
    assert released["source"] == "bundled" and released["version"] == 1
    matched, = cli("resolve", str(project), "--kind", "standard")["applicable"]
    assert matched["requirement"] == released["body"]["requirement"]
    assert matched["revision_sha256"] == released["revision_sha256"]
    assert cli("resolve", str(project), "--kind", "table")["applicable"] == []
    assert cli("search", "--proposed", identifier) == [] and cli("history", identifier) == []
    assert not directory.exists()

    local = body(when={"kinds": ["standard"]}, requirement="A local writing convention.")
    lib.change(event("propose", identifier, body=local), base=tmp_path)
    assert cli("search", identifier) == [released]
    lib.change(event("adopt", identifier, version=1), base=tmp_path)
    override, = cli("search", identifier)
    assert override["source"] == "vault" and override["body"]["requirement"] == local["requirement"]
    assert cli("resolve", str(project), "--kind", "standard")["applicable"][0]["source"] == "vault"

    draft = lib.vault.draft(identifier)
    moved = draft.rename(tmp_path / "temporarily-missing.md")
    assert cli("search", identifier) == []
    result = activation.resolve(lib, activation.context(project, kind="standard"))
    assert not result["applicable"] and result["conflicts"][0]["id"] == identifier
    moved.rename(draft)
    lib.change(event("retire", identifier, version=2), base=tmp_path)
    assert cli("search", identifier) == []
    assert cli("resolve", str(project), "--kind", "standard")["applicable"] == []


def test_authority_proposals_dedup_and_evolution(tmp_path):
    lib = Standards(tmp_path / "standards")
    write = lambda request: lib.change(request, base=tmp_path)  # noqa: E731
    proposed = event("propose", body=body())
    assert write(proposed)["state"] == "proposed" and lib.list() == []
    assert write(event("propose", "TEST-2", body=body()))["id"] == "TEST-1"
    unauthorized = event(version=1)
    del unauthorized["authorization"]
    with pytest.raises(FreezeError, match="human instruction"):
        write(unauthorized)
    accepted = event(version=1)
    receipt = write(accepted)
    assert write(accepted) == receipt
    assert write(event("adopt", "DUP", body=body()))["changed"] is False
    assert write(event("propose", version=2, body=body()))["changed"] is False
    assert lib.list(proposed=True) == []
    with pytest.raises(FreezeError, match="Request ID"):
        write({**accepted, "body": body(requirement="other")})
    update = event("propose", version=2, body=body(requirement="Use the updated unit"))
    update["request_id"] = "new-suggestion"
    assert write(update)["version"] == 3
    assert lib.list()[0]["version"] == 2
    assert write(event(version=3))["version"] == 4
    with pytest.raises(FreezeError, match="Revision changed"):
        write(event("retire", version=1))
    assert write(event("retire", version=4))["state"] == "retired" and lib.list() == []
    assert [r["state"] for r in lib.list(history="TEST-1")] == [
        "proposed",
        "active",
        "proposed",
        "active",
        "retired",
    ]


@pytest.mark.parametrize("edited", [False, True])
def test_revised_proposal_refreshes_only_an_unedited_review_draft(tmp_path, edited):
    lib = Standards(tmp_path)
    lib.change(event("propose", body=body()), base=tmp_path)
    path = lib.vault.draft("TEST-1")
    if edited:
        draft = path.read_text(encoding="utf-8").replace("启用: true", "启用: false")
        path.write_text(draft, encoding="utf-8")
    new = body(requirement="List the time windows separately")
    lib.change(event("propose", version=1, body=new), base=tmp_path)
    review = lib.preview("TEST-1")
    assert review["draft"]["requirement"] == (body() if edited else new)["requirement"]
    assert review["enabled"] == (not edited)
    assert lib.list() == [] and lib.list(proposed=True)[0]["body"]["requirement"] == new["requirement"]


def test_compare_and_swap_and_exact_merge_destination(tmp_path):
    lib = Standards(tmp_path)
    lib.change(event(body=body()), base=tmp_path)

    def change(ix):
        try:
            return lib.change(
                event(version=1, request_id=f"edit-{ix}", body=body(title=str(ix))), base=tmp_path
            )
        except FreezeError:
            return None

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sum(v is not None for v in executor.map(change, range(2))) == 1
    lib.change(event(identifier="KEEP", body=body(title="Combined")), base=tmp_path)
    with pytest.raises(FreezeError, match="destination"):
        lib.change(event("merge", version=2, into="KEEP", into_version=2), base=tmp_path)
    lib.change(event("merge", version=2, into="KEEP", into_version=1), base=tmp_path)
    assert [r["id"] for r in lib.list()] == ["KEEP"]
    assert lib.list(history="TEST-1")[-1]["merged_into"] == {"id": "KEEP", "version": 1}


def test_asset_pin_survives_source_edits_and_retires(tmp_path, monkeypatch, capfd):
    monkeypatch.setenv("OPPEN_COUNCIL_STANDARDS_DIR", str(tmp_path / "lib"))
    lib = Standards()
    src = tmp_path / "tool.py"
    data = b"print('original tool')\n"
    src.write_bytes(data)
    item = body(assets={"check": {"source": src.name, "sha256": sha(data), "type": "python", "usage": "run"}})
    lib.change(event("propose", body=item), base=tmp_path)
    with pytest.raises(FreezeError, match="human-adopted"):
        lib.asset("TEST-1", 1, "check")
    lib.change(event(version=1), base=tmp_path)
    src.write_text("raise SystemExit(88)")
    assert main(["standards", "run", "TEST-1", "2", "check"]) == 0
    assert "original tool" in capfd.readouterr().out
    lib.change(event("retire", version=2), base=tmp_path)
    dst = tmp_path / "pinned.py"
    assert main(["standards", "export", "TEST-1", "2", "check", str(dst)]) == 0
    assert dst.read_bytes() == data and lib.list() == []
    assert main(["standards", "export", "TEST-1", "2", "check", str(dst)]) != 0
    lib.vault.asset_path(sha(data)).write_bytes(b"changed")
    with pytest.raises(FreezeError, match="corrupted"):
        lib.asset("TEST-1", 2, "check")


def test_scope_field_aliases_and_conflicts(tmp_path):
    lib = Standards(tmp_path / "library")
    root = tmp_path / "projects" / "study"
    root.parent.mkdir()
    create(root, project_type="research")
    (root / "Results/main.csv").write_text("group,Alpha,Beta\nall,0.4,0.3\n")
    when = {
        "domain": "research",
        "methods": ["CCW"],
        "workspace": str(root.parent),
        "project": str(root),
        "kinds": ["table"],
        "all_fields": [["A", "Alpha"], ["Beta"]],
    }
    setting = {"name": "units", "value": "probability"}
    lib.change(event(body=body(when=when, setting=setting)), base=tmp_path)
    lib.change(
        event(identifier="PREF", body=body(strength="default", setting={**setting, "value": "percent"})),
        base=tmp_path,
    )
    facts = activation.context(root, "Results/main.csv", methods=["ccw"])
    hit = activation.resolve(lib, facts)
    assert [i["id"] for i in hit["applicable"]] == ["TEST-1"] and not hit["conflicts"]
    for k, v in (
        ("domain", "general"),
        ("methods", ["tte"]),
        ("kind", "figure"),
        ("fields", ["beta"]),
        ("project", str(tmp_path / "other")),
    ):
        assert "TEST-1" not in [i["id"] for i in activation.resolve(lib, {**facts, k: v})["applicable"]]
    hit = activation.resolve(lib, facts, confirmed_settings={"units": "percent"})
    assert [i["id"] for i in hit["conflicts"]] == ["TEST-1"]
    lib.change(
        event(identifier="OTHER", body=body(when=when, setting={**setting, "value": "percent"})),
        base=tmp_path,
    )
    assert {i["id"] for i in activation.resolve(lib, facts)["conflicts"]} == {"OTHER", "TEST-1"}


def test_legacy_can_read_without_migration(tmp_path):
    (tmp_path / "project.md").write_text("<!-- stepwise-r-project:v4 -->\n")
    assert activation.context(tmp_path, "results.csv")["domain"] == "research"
    assert list(tmp_path.iterdir()) == [tmp_path / "project.md"]


def pilot(tmp_path, row, *args, source=("s", "x", "0.20158", "0.16682")):
    src, table = tmp_path / "fits.csv", tmp_path / "table.csv"
    with src.open("w", newline="") as out:
        csv.writer(out).writerows(
            [("stratum", "fit", "reference_risk", "target_risk"), source, ("s", "y", "0.19500", "0.16024")]
        )
    with table.open("w", newline="") as out:
        csv.writer(out).writerows(
            [
                (
                    "stratum",
                    "standardized_reference_risk",
                    "standardized_target_risk",
                    "risk_difference",
                    "reference_fit",
                    "target_fit",
                    "difference_fit",
                ),
                row,
            ]
        )
    run = subprocess.run(
        [sys.executable, str(EXAMPLE / "check.py"), str(table), "--source", str(src), *args],
        text=True,
        capture_output=True,
    )
    return run.returncode, json.loads(run.stdout)


def test_pilot_numeric_identity_does_not_excuse_mixed_fits(tmp_path):
    row = ["s", "0.20158", "0.16682", "-0.03476", "x", "x", "y"]
    code, audit = pilot(tmp_path, row)
    assert code == 1 and audit["errors"][0]["row"] == "s" and len(audit["errors"][0]["issues"]) == 1
    row[-1] = "x"
    assert pilot(tmp_path, row) == (0, {"checked": 1, "errors": []})
    row[3] = "-0.033"
    assert "difference differs" in pilot(tmp_path, row)[1]["errors"][0]["issues"][0]


def test_pilot_units_direction_rounding_and_unverifiable(tmp_path):
    row = ["s", "20.2", "16.7", "34.8", "x", "x", "x"]
    options = (
        "--direction",
        "reference-target",
        "--risk-unit",
        "percent",
        "--difference-unit",
        "per1000",
        "--risk-decimals",
        "1",
        "--difference-decimals",
        "1",
    )
    assert pilot(tmp_path, row, *options)[0] == 0
    row[1] = "NaN"
    assert pilot(tmp_path, row, *options)[0] == 2
    row[1], row[-1] = "20.2", ""
    assert "incomplete evidence" in pilot(tmp_path, row, *options)[1]["unverifiable"]
    standard = json.loads((EXAMPLE / "standard.json").read_text(encoding="utf-8"))
    assert standard["assets"]["check"]["sha256"] == sha((EXAMPLE / "check.py").read_bytes())


def test_formal_facts_survive_a_layout_change_and_overrides_cannot_displace_them(tmp_path):
    fixture_root = Path(__file__).resolve().parents[2] / "tests/evals"
    spec = importlib.util.spec_from_file_location(
        "presentation_fixture", fixture_root / "standards_fixture.py"
    )
    fixture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture)
    root = tmp_path / "one"
    fixture.seed(root, fixture.STUDIES["willow"])
    facts = activation.context(root, "Results/main.csv")
    assert facts["specification"]["version"] == 1 and "group" in facts["fields"]
    (root / "Results/main.csv").write_text("指标,干预组,对照组\n项目,60.0%,40.0%\n", encoding="utf-8")
    assert "group" in activation.context(root, "Results/main.csv")["fields"]
    with pytest.raises(FreezeError, match="differs from the confirmed"):
        activation.resolve(
            Standards(tmp_path / "unused"),
            {**facts, "confirmed_settings": {"unit": "count"}},
            confirmed_settings={"unit": "percent"},
        )


def test_disagreeing_defaults_are_choices_not_binding_conflicts(tmp_path):
    lib = Standards(tmp_path / "lib")
    for key, val in [("A", "wide"), ("B", "long")]:
        lib.change(
            event(identifier=key, body=body(strength="default", setting={"name": "layout", "value": val})),
            base=tmp_path,
        )
    facts = {"project": str(tmp_path), "kind": "table", "methods": [], "fields": [], "domain": "research"}
    result = activation.resolve(lib, facts)
    assert result["conflicts"] == result["applicable"] == []
    assert result["preference_alternatives"] == {"layout": ["long", "wide"]}
