import hashlib
import json
from pathlib import Path

import pytest

from accrelith.protocol_review import publish
from accrelith.standards import Standards
from accrelith.store import FreezeError


def test_legacy_project_publishes_and_preserves_each_reviewed_version(tmp_path):
    project = tmp_path / "study"
    (project / "Protocol").mkdir(parents=True)
    marker = "<!-- stepwise-r-project:v4 -->\n"
    (project / "project.md").write_text(marker)
    vault = tmp_path / "Council"
    (vault / ".obsidian").mkdir(parents=True)
    storage = tmp_path / "standards"
    storage.mkdir()
    library = Standards(directory=storage, vault=vault)
    name = "Protocol/研究设计.md"
    source = project / name
    first = "---\ncouncil_protocol: study-main\nprotocol_edition: 第一稿\n---\n\n# 研究设计\n\n首稿。\n"
    source.write_text(first, encoding="utf-8")

    def deliver(previous=None):
        return publish(project, name, project_title="研究 项目", previous=previous, library=library)

    published = deliver()
    visible = vault / "Protocols/研究 项目/研究设计.md"
    assert Path(published["vault_file"]) == visible
    assert "%20" in published["obsidian_uri"]
    assert visible.read_bytes() == source.read_bytes()
    assert published["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert deliver() == published
    source.write_text(first + "New wording.", encoding="utf-8")
    with pytest.raises(FreezeError, match="new review edition"):
        deliver(previous=published["sha256"])
    source.write_text(first.replace("第一稿", "第二稿").replace("首稿。", "修订稿。"), encoding="utf-8")
    with pytest.raises(FreezeError, match="Current SHA-256"):
        deliver(previous="0" * 64)
    next_version = deliver(previous=published["sha256"])
    assert next_version["sha256"] != published["sha256"]
    assert visible.read_bytes() == source.read_bytes()
    history = vault / "Protocols/维护资料/历史版本/study-main"
    assert (history / (published["sha256"] + ".md")).read_text(encoding="utf-8") == first
    assert json.loads((history / "版本关系.json").read_text(encoding="utf-8")) == {
        published["sha256"]: None, next_version["sha256"]: published["sha256"]
    }
    source.write_text(first.replace("第一稿", "第三稿"), encoding="utf-8")
    third = deliver(previous=next_version["sha256"])
    parents = json.loads((history / "版本关系.json").read_text(encoding="utf-8"))
    assert parents[third["sha256"]] == next_version["sha256"]
    source.write_text(first, encoding="utf-8")
    with pytest.raises(FreezeError, match="already used"):
        deliver(previous=third["sha256"])
    assert (project / "project.md").read_text(encoding="utf-8") == marker
    assert not (project / "Freeze").exists()
    with pytest.raises(FreezeError, match="already belongs"):
        publish(project, name, project_title="另一项目", library=library)
    with pytest.raises(FreezeError):
        publish(project, "../outside.md", library=library)
