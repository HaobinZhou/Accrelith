import csv
import json
import sys
import zipfile

import pytest
from test_analysis_results import confirm, prepare, study  # noqa: F401

from accrelith import analysis_results as results
from accrelith import fit_outputs as outputs
from accrelith import releases
from accrelith.project_registry import Registry
from accrelith.store import FreezeError


def fitted(study):  # noqa: F811
    confirm(study, prepare(study))
    run = results.start(study, run_id="run002", data=["Data/raw/cohort.csv"])
    folder = study / run["directory"]
    for fit, early in (("Fit001", 200), ("Fit002", 400)):
        path = fit + ".csv"
        (folder / path).write_text(f"early,late,rd\n{early},400,{early - 400}\n")
        outputs.pin(study, "run002", fit, path)
    return folder


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def test_equal_values_keep_the_actual_fit_and_cannot_be_relabelled(study):  # noqa: F811
    folder = fitted(study)
    report = "tables/late.csv"
    binding = outputs.render(study, "run002", report, [("late", "run002", "Fit002")], columns=["late"])
    assert binding["sources"]["late"]["fit"] == "Fit002"
    assert read_csv(folder / report) == [
        {"council_series": "late", "council_run": "run002", "council_fit": "Fit002", "late": "400"}
    ]
    (folder / "tables/self-reported.csv").write_text("reported_fit,late\nFit001,400\n")
    with pytest.raises(FreezeError, match="disagree"):
        results.finish(study, "run002", {"status": "complete", "output_fits": {report: ["Fit001"]}})
    with pytest.raises(FreezeError, match="disagree"):
        results.finish(study, "run002", {"status": "complete", "output_fits": {report: "Fit002"}})
    run = results.finish(study, "run002", {"status": "complete"})
    assert run["output_fits"][report] == ["Fit002"]
    v = results.review(Registry(study), "run002", "对照", [report])
    assert not v["issues"] and v["fit_sources"][report]["late"] == binding["sources"]["late"]
    assert results.review(Registry(study), "run002", "主分析", ["tables/self-reported.csv"])["issues"]


def test_render_series_historical_fits_and_release_exact_sources(study):  # noqa: F811
    old = fitted(study)
    results.finish(study, "run002", {"status": "complete"})
    script = study / "Scripts/present.py"
    script.write_text(
        "import pathlib, sys\n"
        "source, output = map(pathlib.Path, sys.argv[1:])\n"
        "output.write_text(source.read_text())\n"
    )
    run = results.start(study, run_id="presentation", code=["Scripts/present.py"])
    folder = study / run["directory"]
    comparison = "tables/comparison.csv"
    inputs = [("primary", "run002", "Fit001"), ("sensitivity", "run002", "Fit002")]
    cmd = [sys.executable, "{code:Scripts/present.py}", "{fit}", "{output}"]
    outputs.render(study, "presentation", comparison, inputs, columns=["early", "late", "rd"])
    assert [row["council_fit"] for row in read_csv(folder / comparison)] == ["Fit001", "Fit002"]
    with pytest.raises(FreezeError, match="every named fit"):
        outputs.render(study, "presentation", "tables/missing.csv", inputs, command=cmd)
    output = "tables/primary.csv"
    assert (
        results.main(
            [
                "render",
                str(study),
                "presentation",
                "--output",
                output,
                "--fit",
                "run002",
                "Fit001",
                "--",
                *cmd,
            ]
        )
        == 0
    )
    assert (folder / output).read_bytes() == (old / "Fit001.csv").read_bytes()
    assert results.finish(study, "presentation", {"status": "complete"})["fits"] == {}
    v = results.review(Registry(study), "presentation", "主分析", [output])
    assert not v["issues"] and v["fit_sources"][output]["main"]["fit"] == "Fit001"
    results.adopt(study, "presentation", "主分析", [output], v["token"], webpage=True)
    assert results.index(Registry(study))["current"]["主分析"]["fit_sources"] == v["fit_sources"]
    plan = releases.check(
        study,
        {
            "purpose": "submission",
            "label": "Fit sources",
            "human_request": "固定投稿版本",
            "environment": {"languages": {"Python": "test"}, "packages": {}},
        },
    )
    releases.apply(study, plan)
    with zipfile.ZipFile(study / plan["path"]) as archive:
        assert archive.read("Results/runs/run002/Fit001.csv") == (old / "Fit001.csv").read_bytes()
        assert "Results/runs/run002/Fit002.csv" not in archive.namelist()
        assert "Results/runs/run002/code/Scripts/analysis.py" in archive.namelist()
    (old / "Fit002.csv").write_text("unrelated")
    assert results.index(Registry(study))["current"]["主分析"]["state"] == "adopted"
    (old / "Fit001.csv").write_text("changed")
    assert results.index(Registry(study))["current"]["主分析"]["state"] == "needs_review"


def test_pinned_sources_changed_outputs_and_failed_render_are_not_published(study):  # noqa: F811
    folder = fitted(study)
    with pytest.raises(FreezeError, match="already"):
        outputs.pin(study, "run002", "Fit001", "Fit002.csv")
    with pytest.raises(FreezeError, match="source"):
        outputs.pin(study, "run002", "wrong", "Fit002.csv")
    src = [("primary", "run002", "Fit001")]
    with pytest.raises(FreezeError):
        outputs.render(study, "run002", "tables/bad.csv", src, columns=["unknown"])
    assert not (folder / "tables/bad.csv").exists()
    v = json.loads((folder / "manifest.json").read_bytes())
    assert v["fit_outputs"] == {}
    outputs.render(study, "run002", "tables/good.csv", src)
    (folder / "tables/good.csv").write_text("modified")
    with pytest.raises(FreezeError, match="changed"):
        results.finish(study, "run002", {"status": "complete"})
    (folder / "Fit001.csv").unlink()
    failed = results.finish(study, "run002", {"status": "failed"})
    assert "Fit001" not in failed["fits"]
    assert failed["fit_outputs"]["tables/good.csv"]["sources"]["primary"]["fit"] == "Fit001"
    assert failed["files"]["tables/good.csv"]["sha256"] != failed["fit_outputs"]["tables/good.csv"]["sha256"]
    assert results.finish(study, "run002", {"status": "failed"}) == failed
    with pytest.raises(FreezeError, match="complete"):
        results.review(Registry(study), "run002", "主分析", ["tables/good.csv"])


def test_existing_sealed_fit_and_legacy_declaration_can_still_be_reviewed(study):  # noqa: F811
    """An older manifest with only fit declarations remains readable without retroactive attestation."""
    confirm(study, prepare(study))
    m = results.start(study, run_id="old", data=["Data/raw/cohort.csv"])
    registry = Registry(study)
    for key in ("fit_outputs", "uses_retained_fits"):
        m.pop(key)
    results.save_run(registry, m, {}, {})
    folder = study / m["directory"]
    (folder / "source.csv").write_text("risk\n2\n")
    (folder / "tables").mkdir()
    (folder / "tables/table.csv").write_text("risk\n2\n")
    results.finish(
        study,
        "old",
        {
            "status": "complete",
            "fits": {"old-fit": "source.csv"},
            "output_fits": {"tables/table.csv": ["old-fit"]},
        },
    )
    view = results.review(Registry(study), "old", "历史", ["tables/table.csv"])
    assert view["issues"] == [] and view["fit_sources"] == {}
    run = results.start(study, run_id="replot", data=["Results/runs/old/source.csv"])
    folder = study / run["directory"]
    (folder / "figures").mkdir()
    (folder / "figures/raw.svg").write_text("<svg/>")
    (folder / "raw.csv").write_text("reported_fit,risk\nold-fit,2\n")
    outputs.render(study, "replot", "tables/verified.csv", [("main", "old", "old-fit")])
    results.finish(study, "replot", {"status": "complete"})
    assert results.review(Registry(study), "replot", "历史", ["figures/raw.svg"])["issues"]
    assert results.review(Registry(study), "replot", "历史", ["raw.csv"])["issues"]
    assert not results.review(Registry(study), "replot", "历史", ["tables/verified.csv"])["issues"]


def test_output_paths_and_changes_during_generation_preserve_both_records(study, monkeypatch):  # noqa: F811
    folder = fitted(study)
    sources = [("primary", "run002", "Fit001")]
    for name in ("", "/code/replaced.py", "tables//alter.csv", "code/analysis.py", "tables/.git/x.csv"):
        with pytest.raises(FreezeError, match="run-relative"):
            outputs.render(study, "run002", name, sources)
    original_writer = outputs.write_table

    def concurrent_file(output, staged, refs, columns):
        selected = original_writer(output, staged, refs, columns)
        (folder / "contested.csv").write_text("created by another process")
        return selected

    monkeypatch.setattr(outputs, "write_table", concurrent_file)
    with pytest.raises(FreezeError):
        outputs.render(study, "run002", "contested.csv", sources)
    assert (folder / "contested.csv").read_text() == "created by another process"
    assert results.run_record(Registry(study), "run002")["fit_outputs"] == {}


def test_display_run_checks_the_originating_protocol_edition(study):  # noqa: F811
    fitted(study)
    original = results.finish(study, "run002", {"status": "complete"})
    confirm(study, prepare(study, "2"))
    results.start(study, run_id="display")
    report = "tables/main.csv"
    outputs.render(study, "display", report, [("main", "run002", "Fit001")])
    results.finish(study, "display", {"status": "complete"})
    (study / original["protocol"]["path"]).write_text("edited historical edition")
    with pytest.raises(FreezeError, match="originating"):
        results.review(Registry(study), "display", "主分析", [report])
