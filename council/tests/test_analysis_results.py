import hashlib
import json
import os
import subprocess
import sys
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode

import pytest

from accrelith import analysis_results as results
from accrelith import bootstrap, project_checks
from accrelith import protocol_editions as protocols
from accrelith.project_registry import Registry
from accrelith.standard_activation import context
from accrelith.store import FreezeError


@pytest.fixture
def study(tmp_path, monkeypatch):
    monkeypatch.delenv("CODEX_THREAD_ID", raising=False)
    monkeypatch.setenv("OPPEN_COUNCIL_STANDARDS_DIR", str(tmp_path / "standards"))
    root = tmp_path / "study"
    bootstrap.create(root, project_type="research")
    (root / "Scripts/analysis.py").write_text("print('initial fit')\n")
    (root / "Data/raw/cohort.csv").write_text("n\n12\n")
    return root


def prepare(study, edition="1", scope=None):
    prefix = scope + "/" if scope else ""
    path = prefix + "Protocol/study.md"
    (study / path).parent.mkdir(parents=True, exist_ok=True)
    note = (
        "---\ncouncil_protocol: "
        + ("substudy" if scope else "study")
        + "\nprotocol_edition: '"
        + edition
        + "'\n---\n# Research plan\n\n"
        + '```standards-context\n{"methods":["cox"],"evidence":{"outcome":"version '
        + edition
        + '"}}\n```\n'
    )
    (study / path).write_text(note)
    return protocols.prepare(study, path, scope)


def confirm(study, draft, scope=None):
    return protocols.confirm(
        study,
        explore=scope,
        revision=draft["revision"],
        token=draft["token"],
        instruction="采用眼前这版完整方案",
    )


def run(study, identifier, *, scope=None, status="complete", payload=None, figure=False):
    record = results.start(
        study, run_id=identifier, code=["Scripts/analysis.py"], data=["Data/raw/cohort.csv"], explore=scope
    )
    directory = study / record["directory"]
    (directory / "tables").mkdir()
    (directory / "tables/risk.csv").write_text("risk\n0.3\n")
    (directory / "validation").mkdir()
    (directory / "validation/check.txt").write_text("Checked counts against input\n")
    if figure:
        (directory / "figures").mkdir()
        (directory / "figures/risk.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">'
            '<rect x="0" y="0" width="30" height="100" fill="blue"/></svg>'
        )
    return results.finish(study, identifier, {"status": status, **(payload or {})})


def adopt(study, view):
    c = view["candidate"]
    return results.adopt(
        study,
        c["run"],
        c["purpose"],
        c["files"],
        view["token"],
        webpage=True,
    )


def test_formal_protocol_and_results_are_independently_human_selected(study):
    draft = prepare(study)
    assert protocols.edition(Registry(study)) is None
    effective = confirm(study, draft)
    assert effective["edition"] == "1"
    first = run(study, "first")
    assert first["protocol"]["sha256"] == draft["sha256"]
    view = results.review(Registry(study), "first", "primary")
    assert not (study / "Results/current.md").exists()
    with pytest.raises(FreezeError, match="explicit"):
        results.adopt(study, "first", "primary", [], view["token"])
    prior = adopt(study, view)
    assert prior == adopt(study, view)
    before = (study / "Results/current.md").read_bytes()
    next_draft = prepare(study, "2")
    assert protocols.edition(Registry(study))[0]["edition"] == "1"
    confirm(study, next_draft)
    historical = confirm(study, draft)
    assert historical["state"] == "historical" and historical["edition"] == "1"
    run(study, "updated")
    assert context(study, "Results/runs/first/tables/risk.csv")["evidence"]["outcome"] == "version 1"
    assert context(study, "Results/runs/updated/tables/risk.csv")["evidence"]["outcome"] == "version 2"
    next_view = results.review(Registry(study), "updated", "primary")
    assert (study / "Results/current.md").read_bytes() == before
    results.flag(study, "primary", "first", ["tables/risk.csv"], "源估计的比较组需要复核")
    with pytest.raises(FreezeError):
        adopt(study, next_view)
    adopt(study, results.review(Registry(study), "updated", "primary"))
    assert "updated" in (study / "Results/current.md").read_text(encoding="utf-8")
    assert (study / "Results/runs/first/tables/risk.csv").is_file()
    assert project_checks.validate(study)["errors"] == []


def test_stale_protocol_approval_source_drift_and_exploration(study):
    old = prepare(study)
    updated = prepare(study, "2")
    with pytest.raises(FreezeError):
        confirm(study, old)
    confirm(study, updated)
    scope = "Explore/variation"
    (study / scope).mkdir()
    r = run(study, "explore", scope=scope)
    assert r["protocol"]["edition"] == "2"
    with pytest.raises(FreezeError, match="Exploration"):
        results.review(Registry(study), "explore", "primary")
    sub = confirm(study, prepare(study, "3", scope), scope)
    assert sub["parent"]["sha256"] == updated["sha256"]
    experiment = run(study, "substudy", scope=scope)
    assert context(study, experiment["directory"] + "/tables/risk.csv")["evidence"]["outcome"] == "version 3"
    results.start(study, run_id="dirty", code=["Scripts"], data=["Data/raw/cohort.csv"])
    (study / "Scripts/analysis.py").write_text("print('corrected fit')\n")
    (study / "Results/runs/dirty/estimates.csv").write_text("n\n1\n")
    with pytest.raises(FreezeError, match="changed"):
        results.finish(study, "dirty", {"status": "complete"})
    results.finish(study, "dirty", {"status": "incomplete"})
    snap = study / "Results/runs/dirty/code/Scripts/analysis.py"
    assert "initial" in snap.read_text()
    with pytest.raises(FreezeError):
        results.review(Registry(study), "dirty", "primary")


def test_validation_scope_and_tampered_result(study):
    confirm(study, prepare(study))
    check = {
        "name": "分母",
        "required": True,
        "status": "failed",
        "evidence": "validation/check.txt",
        "targets": ["tables/risk.csv"],
    }
    run(study, "trial", payload={"validation": [check]})
    blocked = results.review(Registry(study), "trial", "primary")
    assert blocked["issues"]
    with pytest.raises(FreezeError):
        adopt(study, blocked)
    (study / "Results/runs/trial/tables/risk.csv").write_text("n\n99")
    with pytest.raises(FreezeError, match="changed"):
        results.review(Registry(study), "trial", "primary")
    assert project_checks.validate(study)["errors"]


def test_check_resolves_the_same_run_scope_as_finish_and_records_actual_outcomes(study, capsys):
    from accrelith import evidence_contracts
    from accrelith.helper_router import main
    from accrelith.standards import Standards

    plan = confirm(study, prepare(study))
    with pytest.raises(FreezeError, match="confirmed Protocol"):
        evidence_contracts.bind(
            study,
            {"question_id": plan["question_id"], "version": plan["version"], "text_sha256": plan["sha256"]},
        )
    assert "evidence_contracts" not in Registry(study).metadata
    library = Standards()
    tool = study / "verify.py"
    tool.write_text(
        "import sys\nfrom pathlib import Path\n"
        "raise SystemExit(int('bad' in Path(sys.argv[1]).read_text()))\n"
    )

    def install_rule(identifier):
        return library.change(
            {
                "id": identifier,
                "action": "adopt",
                "expected": 0,
                "request_id": identifier,
                "authorization": {"source": "conversation", "instruction": "Use this fixture tool"},
                "body": {
                    "title": identifier,
                    "requirement": "Check the fixture figure " + identifier,
                    "when": {"methods": ["trial"], "kinds": ["figure"]},
                    "required_check": "verify",
                    "assets": {
                        "verify": {
                            "type": "python",
                            "usage": "FIGURE",
                            "source": str(tool),
                            "sha256": hashlib.sha256(tool.read_bytes()).hexdigest(),
                        }
                    },
                },
            },
            base=study,
        )

    rule = install_rule("FIGURE")
    record = results.start(
        study, run_id="checked", code=["Scripts/analysis.py"], data=["Data/raw/cohort.csv"], methods=["Trial"]
    )
    path = record["directory"] + "/figures/main.svg"
    (study / path).parent.mkdir()
    (study / path).write_text("<svg>bad</svg>")
    assert main(["standards", "resolve", str(study), "--output", path]) == 0
    resolved = json.loads(capsys.readouterr().out)
    assert resolved["context"]["kind"] == "figure" and resolved["context"]["methods"] == ["cox", "trial"]
    assert [entry["id"] for entry in resolved["applicable"]] == ["FIGURE"]
    cmd = ["standards", "check", str(study), "--output", path]
    assert main([*cmd, "--", path]) == 1
    failed = json.loads(capsys.readouterr().out)
    assert failed["revision_sha256"] == rule["revision_sha256"] and failed["exit_code"] == 1
    install_rule("SECOND")
    assert main([*cmd, "--", path]) == 2 and "--standard" in capsys.readouterr().err
    assert main([*cmd, "--standard", "OTHER", "--", path]) == 2
    capsys.readouterr()
    # Both failures and successful retries stay in the same open run.
    (study / path).write_text("<svg>ok</svg>")
    for name in ("FIGURE", "SECOND"):
        assert main([*cmd, "--standard", name, "--", path]) == 0
        receipt = json.loads(capsys.readouterr().out)
        saved = json.loads((study / record["directory"] / receipt["receipt"]).read_text(encoding="utf-8"))
        assert saved["target"] == "figures/main.svg" and path in saved["inputs"] and saved["exit_code"] == 0
    # An unrelated script edit has no effect on this scoped code capture.
    (study / "Scripts/plot.py").write_text("print('other script')\n")
    assert main(["results", "finish", str(study), "checked", "--status", "complete"]) == 0
    sealed = json.loads(capsys.readouterr().out)
    assert len(sealed["receipts"]) == 3 and not sealed["validation_gaps"]
    assert main([*cmd, "--standard", "FIGURE", "--", path]) == 2
    assert "open analysis run" in capsys.readouterr().err
    assert main(["results", "finish", str(study), "checked", "--status", "complete"]) == 0
    assert json.loads(capsys.readouterr().out) == sealed


def test_required_executable_check_without_manual_checklist(study):
    from accrelith.standards import Standards

    confirm(study, prepare(study))
    library = Standards()
    script = study / "check.py"
    script.write_text(
        "import argparse\nfrom pathlib import Path\n"
        "parser = argparse.ArgumentParser()\nparser.add_argument('table', type=Path)\n"
        "parser.add_argument('--source', type=Path)\nargs = parser.parse_args()\n"
        "invalid = 'bad' in args.table.read_text()\n"
        "if args.source:\n    invalid |= '0.5' not in args.source.read_text()\n"
        "raise SystemExit(int(bool(invalid)))\n"
    )
    sha = hashlib.sha256(script.read_bytes()).hexdigest()
    result = library.change(
        {
            "id": "RISK",
            "action": "adopt",
            "request_id": "install",
            "expected": 0,
            "authorization": {"source": "conversation", "instruction": "核对所有风险表"},
            "body": {
                "title": "风险表",
                "requirement": "运行核对",
                "when": {"all_fields": [["risk"]]},
                "required_check": "check",
                "assets": {
                    "check": {"type": "python", "usage": "TABLE", "source": str(script), "sha256": sha}
                },
            },
        },
        base=study,
    )
    run(study, "unchecked")
    assert results.review(Registry(study), "unchecked", "primary")["issues"]
    record = results.start(study, run_id="checked", data=["Data/raw/cohort.csv"])
    path = record["directory"] + "/risk.csv"
    (study / path).write_text("risk\n0.5\n")
    source_path = record["directory"] + "/source.txt"
    (study / source_path).write_text("Reference estimate 0.5\n")
    args = [
        sys.executable,
        "-m",
        "accrelith.governance",
        "standards",
        "run",
        "--pin",
        result["revision_sha256"],
        "--project",
        str(study),
        "--record-run",
        "checked",
        "--target",
        "risk.csv",
        "RISK",
        "1",
        "check",
        "--",
        path,
        "--source=" + source_path,
    ]
    wrong_file = subprocess.run([*args[:-2], source_path], capture_output=True, text=True)
    assert wrong_file.returncode != 0 and "reviewed target file" in wrong_file.stderr
    subprocess.run(args, check=True)
    record = results.finish(study, "checked", {"status": "complete"})
    assert record["validation"][0]["status"] == "passed"
    assert results.supporting_files(record, ["risk.csv"])[0] >= {"source.txt"}
    assert not results.review(Registry(study), "checked", "primary")["issues"]
    receipt = study / record["directory"] / record["validation"][0]["evidence"]
    assert json.loads(receipt.read_bytes())["sha256"] == sha

    original = script.read_bytes()
    script.write_bytes(b"# Same comparison; regression-tested\n" + original)
    regression = {}
    for name, sample, status in (("valid", "risk\n0.5\n", 0), ("invalid", "bad\n", 1)):
        fixture = study / (name + ".csv")
        fixture.write_text(sample)
        regression[name] = subprocess.run([sys.executable, str(script), str(fixture)]).returncode
        assert regression[name] == status
    regression_path = study / "regression.json"
    regression_path.write_text(json.dumps(regression))
    update = {
        "asset": "check",
        "source": str(script),
        "sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
        "tests": str(regression_path),
        "verification": "Retained numerical cases and comparison direction",
    }
    request = {
        "id": "RISK",
        "action": "maintain-tool",
        "expected": 1,
        "request_id": "tool-update",
        "update": update,
    }
    assert library.change(request, base=study)["version"] == 2
    assert library.asset("RISK", 1, "check")[1] == original
    assert library.list(history="RISK")[-1]["body"]["required_check"] == "check"
    with pytest.raises(FreezeError):
        library.change({**request, "body": {"required_check": None}}, base=study)


def test_multiple_fits_are_resolved_per_selected_output(study):
    confirm(study, prepare(study))
    row = results.start(study, run_id="two-fits", data=["Data/raw/cohort.csv"])
    folder = study / row["directory"]
    for name in ("main.csv", "sensitivity.csv", "claimed.txt", "unbound.txt"):
        (folder / name).write_text("result\n0.3\n")
    results.fit_outputs.pin(study, "two-fits", "a", "main.csv")
    results.fit_outputs.pin(study, "two-fits", "b", "sensitivity.csv")
    results.fit_outputs.render(study, "two-fits", "summary.csv", [("main", "two-fits", "a")])
    results.finish(
        study,
        "two-fits",
        {
            "status": "complete",
            "fits": {"a": "main.csv", "b": "sensitivity.csv"},
            "output_fits": {"claimed.txt": ["a"]},
        },
    )
    registry = Registry(study)
    assert results.review(registry, "two-fits", "summary", ["unbound.txt"])["issues"]
    assert results.review(registry, "two-fits", "summary", ["claimed.txt"])["issues"]
    view = results.review(registry, "two-fits", "summary", ["summary.csv"])
    assert not view["issues"]
    adopt(study, view)
    (folder / "sensitivity.csv").write_text("unrelated change\n")
    assert results.index(Registry(study))["current"]["summary"]["state"] == "adopted"
    (folder / "main.csv").write_text("adopted fit changed\n")
    assert results.index(Registry(study))["current"]["summary"]["state"] == "needs_review"


def test_concurrent_selection_and_release_use_reviewed_bytes(study):
    from accrelith import releases

    confirm(study, prepare(study))
    run(study, "one")
    run(study, "two")
    candidate_a = results.review(Registry(study), "one", "主分析")
    candidate_b = results.review(Registry(study), "two", "主分析")

    def choose(candidate):
        try:
            return adopt(study, candidate)["run"]
        except FreezeError:
            return None

    with ThreadPoolExecutor(max_workers=2) as workers:
        winners = [winner for winner in workers.map(choose, (candidate_a, candidate_b)) if winner]
    assert len(winners) == 1
    (study / "Scripts/analysis.py").write_text("print('later unrelated code')\n")
    run(study, "latest")
    payload = {
        "purpose": "submission",
        "label": "Synthetic",
        "human_request": "固定投稿所用版本",
        "environment": {"languages": {"Python": "test"}, "packages": {}},
    }
    plan = releases.check(study, payload)
    assert plan["manifest"]["outputs"][0]["run"] == winners[0]
    releases.apply(study, plan)
    with zipfile.ZipFile(study / plan["path"]) as archive:
        names = archive.namelist()
        assert f"Results/runs/{winners[0]}/tables/risk.csv" in names
        assert not any("runs/latest/" in name or "Data/raw" in name for name in names)
        assert b"initial fit" in archive.read(f"Results/runs/{winners[0]}/code/Scripts/analysis.py")


@pytest.fixture
def research_site(study):
    from accrelith.registry import Registry as SiteRegistry
    from accrelith.server import create_server

    directory = study.parent / "site"
    identity = SiteRegistry(directory).register(study)["id"]
    server = create_server(directory)
    token = server.auth.enter("synthetic-password", "local", setup=True, confirmation="synthetic-password")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server, identity, server.auth.cookie(token)
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_authenticated_web_review_and_conversation_use_same_selection(study, research_site, monkeypatch):
    from test_site_v5 import request

    server, identity, cookie = research_site
    route = f"/api/projects/{identity}/results"
    draft = prepare(study)
    assert request(server, route + "/protocol")[0] == 401
    state = request(server, route + "/protocol", cookie)[1]
    assert state["effective"] is None and "# Research plan" in state["candidate"]["text"]
    q = f"/api/projects/{identity}/questions/{draft['question_id']}/change"
    status, _, _ = request(
        server,
        q,
        cookie,
        {
            "operation": "definition_approve",
            "value": draft["token"],
            "expected_revision": draft["revision"],
            "request_id": "web-plan",
        },
    )
    assert status == 200
    record = run(study, "first", figure=True)
    path = "figures/risk.svg"
    query = {"run": "first", "path": path, "sha256": record["files"][path]["sha256"]}
    image = route + "/figure?" + urlencode(query)
    assert request(server, image)[0] == 401
    status, content, headers = request(server, image, cookie)
    assert status == 200 and content == (study / record["directory"] / path).read_bytes()
    assert headers["Content-Type"] == "image/svg+xml"
    assert request(server, route + "/figure?" + urlencode({**query, "sha256": "stale"}), cookie)[0] == 400
    probe = request(server, route + "/review?run=first&purpose=primary&output=tables/risk.csv", cookie)[1]
    table = study / record["directory"] / "tables/risk.csv"
    assert probe["comparison"][0]["candidate"]["text"].encode("utf-8") == table.read_bytes()
    assert results.choices(Registry(study)) == {}
    action = {k: probe["candidate"][k] for k in ("run", "purpose", "files")}
    with monkeypatch.context() as local:
        local.setattr(server, "no_auth", True)
        assert request(server, route + "/adopt", cookie, {**action, "token": probe["token"]})[0] == 403
    assert not results.choices(Registry(study))
    status, adopted, _ = request(server, route + "/adopt", cookie, {**action, "token": probe["token"]})
    assert status == 200 and adopted["authority"]["source"] == "webpage"
    results.flag(study, "primary", "first", [], "Check the denominator")
    assert request(server, route, cookie)[1]["current"]["primary"]["state"] == "needs_review"


@pytest.mark.skipif(not os.getenv("OPPENCOUNCIL_PLAYWRIGHT"), reason="Optional isolated browser acceptance")
def test_browser_reads_and_replaces_only_on_confirmation(study, research_site):
    confirm(study, prepare(study))
    run(study, "first", figure=True)
    run(study, "second", figure=True)
    prepare(study, "2")
    server, identity, cookie = research_site
    subprocess.run(
        [
            "node",
            str(Path(__file__).with_name("browser_results.cjs")),
            os.environ["OPPENCOUNCIL_PLAYWRIGHT"],
            f"http://127.0.0.1:{server.server_port}",
            identity,
        ],
        input=cookie.split(";")[0],
        text=True,
        timeout=45,
        check=True,
    )
    assert protocols.edition(Registry(study))[0]["edition"] == "2"
    history = Registry(study).metadata["result_selections"]["主分析"]
    assert [event["run"] for event in history] == ["first", "second"]
