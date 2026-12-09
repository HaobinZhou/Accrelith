import base64
import json
import os

import pytest

from oppenproject.catalog import AccessDenied
from oppenproject.vault import Vault


def test_notes_attachments_long_search_and_hidden_paths(settings, tmp_path):
    reader = Vault(settings)
    root = reader.root
    outside = tmp_path / "outside.md"
    outside.write_text("private content")
    (root / "private").mkdir()
    (root / "private/test.md").write_text("private content")
    settings.exclude_roots = [str(root / "private")]
    reader = Vault(settings)
    (root / "archive").mkdir()
    data = b"\x01\x02\xff"
    (root / "archive/figure.png").write_bytes(data)
    text = "很长的方案" * 30000 + "end-match"
    (root / "long.md").write_text(text, encoding="utf-8")
    assert reader.search("end-match", ".", 50)["results"][0]["path"] == "long.md"
    assert not reader.search("private content", ".", 50)["results"]
    assert reader.read("long.md", 0, 1)["next_offset"] == 3
    assert reader.read("long.md", 0, 4)["content"] == "很"
    attachment = reader.read("archive/figure.png", 0, 256)
    assert base64.b64decode(attachment["content"]) == data
    for path in ("../outside.md", ".obsidian/settings.json", "private/test.md"):
        with pytest.raises(AccessDenied):
            reader.read(path, 0, 128)
    first = reader.list_files(".", 0, 1)
    assert first["next_offset"] == 1 and len(first["entries"]) == 1


def test_links_and_rebinding(settings, tmp_path):
    vault = Vault(settings)
    external = tmp_path / "outside.md"
    external.write_text("outside")
    try:
        (vault.root / "linked.md").symlink_to(external)
        os.link(external, vault.root / "hard.md")
    except OSError:
        pytest.skip("Local filesystem does not support these link fixtures")
    assert {r["path"] for r in vault.list_files(".", 0, 100)["entries"]} == {"Protocols"}
    for path in ("linked.md", "hard.md"):
        with pytest.raises(AccessDenied):
            vault.read(path, 0, 1024)
    replacement = tmp_path / "New"
    (replacement / ".obsidian").mkdir(parents=True)
    settings.vault_binding.write_text(json.dumps({"vault": str(replacement)}))
    assert Vault(settings).list_files(".", 0, 100)["entries"] == []
