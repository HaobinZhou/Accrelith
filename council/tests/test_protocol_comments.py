from concurrent.futures import ThreadPoolExecutor

import pytest

from accrelith.protocol_comments import comment_folder, list_comments, reply
from accrelith.standards import Standards
from accrelith.store import FreezeError


def test_reply_targets_and_retries_with_simultaneous_writers(tmp_path):
    vault = tmp_path / "vault"
    (vault / ".obsidian").mkdir(parents=True)
    library = Standards(directory=tmp_path, vault=vault)
    folder = comment_folder(library, "study")
    folder.mkdir(parents=True)
    legacy = (
        "---\ncouncil_protocol: study\nprotocol_edition: v1\ncontent_sha256: " + "a" * 64 +
        "\ncreated: 2026-12-08T04:00:00.001Z\nsection: 整篇方案\nquote: ''\n---\n\n相同的评论。\n"
    ).encode()
    for name in ("one", "two"):
        (folder / f"{name}.md").write_bytes(legacy)
    with ThreadPoolExecutor(max_workers=4) as pool:
        delivered = list(pool.map(lambda text: reply(library, "study", "two", text), ["A", "B", "A", "A"]))
    first, second, *again = delivered
    assert first != second and again == [first, first]
    assert first["reply_to"] == second["reply_to"] == "two"
    follow_up = reply(library, "study", first["id"], "第一行\n\n第二行")
    assert follow_up["reply_to"] == first["id"] and follow_up["protocol_edition"] == "v1"
    notes = list_comments(library, "study")
    roots = [note for note in notes if note["reply_to"] is None]
    assert len(notes) == 5 and [note["id"] for note in roots] == ["one", "two"]
    assert all(note["author"] == "researcher" for note in roots)
    assert (folder / "two.md").read_bytes() == legacy
    for parent, text in [("missing", "A"), ("../study/two", "A"), ("two", " ")]:
        with pytest.raises(FreezeError):
            reply(library, "study", parent, text)
    assert list_comments(library, "study") == notes
