from pathlib import Path

import pytest

from accrelith import bootstrap
from accrelith.helper_router import generation
from accrelith.project import Project, baseline_bytes, metadata_block
from accrelith.project_format import ACCRELITH, OPPENCOUNCIL
from accrelith.result_confirmation import reference
from accrelith.store import FreezeError, FreezeStore


@pytest.mark.parametrize("layout", ["root", "namespace"])
def test_new_and_historical_projects_keep_their_own_governor(tmp_path, layout):
    new, old = tmp_path / "new", tmp_path / "old"
    bootstrap.create(new, project_type="research", layout=layout)
    new_project = Project(new)
    old_anchor = old / ("project.md" if layout == "root" else ".oppen-project-steward/registry.md")
    old_anchor.parent.mkdir(parents=True)
    old_anchor.write_text(OPPENCOUNCIL.marker + "\n" + metadata_block({
        "governance_version": 5, "project_type": "research",
    }) + "\n", encoding="utf-8")
    old_project = Project(old)
    old_project.baseline.write_bytes(baseline_bytes(1, old_project.snapshot()))
    old_records = {p: p.read_bytes() for p in old.rglob("*") if p.is_file()}

    for project, owner, prefix in ((new_project, ACCRELITH, "AC-"), (old_project, OPPENCOUNCIL, "OC-")):
        state = bootstrap.inspect(project.root, overview=True)
        assert (state["governor"], state["generation"]) == owner == generation(project.root)
        assert project.metadata["governance_version"] == owner.version
        snapshot = FreezeStore(project.root).snapshot()
        assert (snapshot["governor"], snapshot["governance_version"]) == owner
        assert reference(project.root, "review").startswith(prefix)
    assert new_project.registry.parent == (new if layout == "root" else new / ".accrelith")
    assert "oppencouncil" not in new_project.registry.read_text(encoding="utf-8")
    assert {p: p.read_bytes() for p in old_records} == old_records


@pytest.mark.parametrize("marker,version", [
    ("<!-- accrelith:v5 -->", 5), ("<!-- oppencouncil:v1 -->", 1), (ACCRELITH.marker, 5),
    (OPPENCOUNCIL.marker + "\n" + ACCRELITH.marker, 1),
])
def test_mixed_names_or_versions_cannot_open_as_another_project(tmp_path, marker, version):
    (Path(tmp_path) / "project.md").write_text(
        marker + "\n" + metadata_block({"governance_version": version, "project_type": "research"}),
        encoding="utf-8",
    )
    with pytest.raises(FreezeError):
        Project(tmp_path, recover=False)
