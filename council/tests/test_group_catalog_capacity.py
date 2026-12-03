"""A preserved multi-group history can outgrow one question without erasing history."""
import copy
import json

import pytest

from accrelith import decisions
from accrelith.human_actions import execute
from accrelith.store import MAX_JSON, FreezeError, FreezeStore, atomic_json


def test_large_catalog_read_append_human_approval_and_recovery(tmp_path):
    (tmp_path / "project.md").write_text("<!-- stepwise-r-project:v4 -->\n")
    s = FreezeStore(tmp_path)
    s.add_questions([{"title": "A", "why": "Test"}], request_id="initial")
    g = s.change_group(None, "create", {"title": "Group", "purpose": "Preserve history",
        "member_ids": ["F-000001"], "options": []}, expected_revision=0,
        actor="codex", request_id="create")
    catalog = decisions.catalog(s)
    history = [{"by": "user", "at": "2026-01-01", "title": str(i),
                "purpose": "historical " * 2000, "member_ids": ["F-000001"], "options": []}
               for i in range(60)]
    catalog["groups"][0]["history"] = history
    decisions.commit(s, {"decision-groups.json": catalog})
    assert (s.root / "decision-groups.json").stat().st_size > MAX_JSON
    assert decisions.catalog(s)["groups"][0]["history"] == history
    q = s.read_question("F-000001")
    s.change(q["id"], "definition_draft", "Approved rule", actor="codex",
             expected_revision=q["revision"], request_id="draft")
    g = s.snapshot()["decision_groups"][0]
    execute(s, {"id": g["id"], "operation": "approve", "value": g["approval_token"],
        "request_id": "human-approve", "expected_revision": g["revision"],
        "authorization": {"source": "conversation", "instruction": "Confirm this rule"}})
    after = decisions.catalog(s)
    assert after["groups"][0]["history"] == history
    assert len(after["groups"][0]["confirmations"]) == 1
    assert after["groups"][0]["human_actions"][-1]["instruction"] == "Confirm this rule"
    # A committed interrupted transaction can read/replace the same large catalog.
    journal = {"schema_version": 1, "writes": {"decision-groups.json": after}}
    (s.root / decisions.JOURNAL).write_text(json.dumps(journal))
    decisions.recover_transaction(s)
    assert decisions.catalog(s) == after
    assert not (s.root / decisions.JOURNAL).exists()
    too_large = copy.deepcopy(after)
    too_large["groups"][0]["history"].append({"retained": "x" * (8 * MAX_JSON)})
    with pytest.raises(FreezeError, match="8 MiB"):
        decisions.commit(s, {"decision-groups.json": too_large})
    assert decisions.catalog(s) == after


def test_individual_record_limit_unchanged(tmp_path):
    p = tmp_path / "F-000001.json"
    with pytest.raises(FreezeError, match="1 MiB"):
        atomic_json(p, {"text": "x" * MAX_JSON})
    assert not p.exists()
