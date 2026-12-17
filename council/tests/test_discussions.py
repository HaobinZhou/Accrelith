import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
import yaml

from accrelith import discussions
from accrelith.helper_router import main
from accrelith.protocol_comments import list_comments
from accrelith.standard_properties import header
from accrelith.standards import Standards
from accrelith.store import FreezeError

TOPIC = "测试项目/讨论观察窗口"


@pytest.fixture
def library(tmp_path):
    vault = tmp_path / "My Vault"
    (vault / ".obsidian").mkdir(parents=True)
    return Standards(directory=tmp_path, vault=vault)


def test_rolling_draft_comments_and_followups(library):
    first = discussions.save(library, TOPIC, "## 比较\n选甲还是乙？")
    assert "%20" in first["obsidian_uri"] and "Discussions" in first["obsidian_uri"]
    assert discussions.save(library, TOPIC, "## 比较\n选甲还是乙？") == first
    note = Path(first["vault_file"])
    props, _ = header(note.read_bytes())
    folder = note.parent / "评论"
    folder.mkdir()
    comment = {
        **props, "content_sha256": first["sha256"], "author": "researcher",
        "created": "2026-12-17T08:00:00.000Z", "section": "比较", "quote": "甲还是乙",
        "quote_start": 3, "quote_ambiguous": True,
    }

    def human(name, metadata, text):
        yaml_text = yaml.safe_dump(metadata, allow_unicode=True)
        (folder / f"{name}.md").write_text(f"---\n{yaml_text}---\n\n{text}\n", encoding="utf-8")

    human("question", comment, "能解释一下乙吗？")
    before = discussions.inspect_topic(library, TOPIC)
    assert before["comments"][0]["quote"] == "甲还是乙"
    assert before["body"] == "## 比较\n选甲还是乙？\n"
    second = discussions.save(library, TOPIC, "## 比较\n只讨论甲。", previous=first["sha256"])
    assert second["obsidian_uri"] == first["obsidian_uri"] and second["sha256"] != first["sha256"]
    assert discussions.save(library, TOPIC, "## 比较\n只讨论甲。", previous=first["sha256"]) == second
    assert discussions.topics(library) == [second]
    assert discussions.inspect_topic(library, TOPIC)["comments"] == before["comments"]

    def respond(_):
        return discussions.reply(library, TOPIC, "question", "乙需要额外记录。")

    with ThreadPoolExecutor(max_workers=3) as pool:
        answer, again, retry = pool.map(respond, range(3))
    assert answer == again == retry
    assert answer["reply_to"] == "question" and answer["content_sha256"] == first["sha256"]
    assert answer["quote_ambiguous"] and answer["quote_start"] == 3
    assert "protocol_edition" not in answer and "council_protocol" not in answer
    human("followup", {**comment, "reply_to": answer["id"]}, "需要几次记录？")
    last = discussions.reply(library, TOPIC, "followup", "两次。")
    assert last["reply_to"] == "followup"
    assert len(discussions.inspect_topic(library, TOPIC, comments_only=True)) == 4
    assert list_comments(library, props["council_discussion"]) == []
    assert {p.name for p in note.parent.iterdir()} == {"讨论稿.md", "评论"}
    assert {p.name for p in library.vault.root.parent.iterdir()} == {".obsidian", "Discussions"}
    assert hashlib.sha256(note.read_bytes()).hexdigest() == second["sha256"]


def test_concurrent_edit_moved_draft_and_unrelated_files(library):
    one = discussions.save(library, TOPIC, "original")
    path = Path(one["vault_file"])
    edited = path.read_bytes().replace(b"---\n\noriginal", b"tag: local\n---\n\nmanual")
    path.write_bytes(edited)
    for previous in (one["sha256"], None):
        with pytest.raises(FreezeError, match="SHA-256"):
            discussions.save(library, TOPIC, "overwrite", previous=previous)
        assert path.read_bytes() == edited
    latest = discussions.inspect_topic(library, TOPIC)
    discussions.save(library, TOPIC, "reviewed", previous=latest["sha256"])
    assert header(path.read_bytes())[0]["tag"] == "local"
    path.rename(path.with_name("other.md"))
    with pytest.raises(FreezeError, match="no longer exists"):
        discussions.save(library, TOPIC, "overwrite", previous=latest["sha256"])
    with pytest.raises(FreezeError, match="already in use"):
        discussions.save(library, TOPIC, "overwrite")
    assert not path.exists()


def test_scope_and_validation(library, tmp_path):
    for name in ("../other", "A/..", "A//B", "A/.hidden", "A/B/C", "project", r"A/B\C", "/x", "a/a#b"):
        with pytest.raises(FreezeError):
            discussions.save(library, name, "body")
    for body in ("  ", "\x00", "文" * 800000):
        with pytest.raises(FreezeError):
            discussions.save(library, TOPIC, body)
    note = Path(discussions.save(library, TOPIC, "body")["vault_file"])
    folder = note.parent / "评论"
    folder.mkdir()
    (folder / "wrong.md").write_bytes(b"---\ncouncil_discussion: different\n---\n\nwrong\n")
    for parent in ("wrong", "../讨论稿", "missing"):
        with pytest.raises(FreezeError):
            discussions.reply(library, TOPIC, parent, "unsafe")
    if os.name != "nt":
        (note.parents[2] / "redirect").symlink_to(tmp_path)
        with pytest.raises(FreezeError, match="links"):
            discussions.save(library, "redirect/other", "unsafe")
        assert not (tmp_path / "other").exists()


def test_cli_with_unregistered_project(library, tmp_path, monkeypatch, capsys):
    vault = str(library.vault.root.parent)
    (tmp_path / "vault.local.json").write_text(json.dumps({"vault": vault}), encoding="utf-8")
    monkeypatch.setenv("ACCRELITH_STANDARDS_DIR", str(tmp_path))
    source = tmp_path / "source.md"
    source.write_text("## First\n" + "content\n" * 8000, encoding="utf-8")

    def invoke(*args):
        assert main(["discussion", *args]) == 0
        return json.loads(capsys.readouterr().out)

    first = invoke("start", TOPIC, "--input", str(source))
    assert invoke("list") == [first]
    assert invoke("comments", TOPIC) == []
    assert invoke("read", TOPIC)["body"] == source.read_text(encoding="utf-8")
    source.write_text("next", encoding="utf-8")
    invoke("update", TOPIC, "--input", str(source), "--previous", first["sha256"])
    assert invoke("read", TOPIC)["body"] == "next\n"
    assert main(["discussion", "reply", TOPIC, "missing", "--text", "ignored"]) == 2
