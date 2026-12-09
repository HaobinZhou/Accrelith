"""Exercise actual MCP discovery, OAuth grants, shared views and external writes."""

import json

import pytest
from accrelith.project import MARKER, metadata_block
from accrelith.store import FreezeError, FreezeStore
from accrelith.workstore import WorkStore

from oppenproject.catalog import AccessDenied, Catalog
from oppenproject.discussion import directory_for
from oppenproject.freeze import Freezes


@pytest.fixture(params=["root", "namespace"])
def context(settings, request):
    root = settings.projects_file.parent / "projects/示例项目"
    registry = root / ".oppen-project-steward/registry.md"
    if request.param == "root":
        registry.unlink()
        registry = root / "project.md"
    registry.write_text(
        MARKER + "\n" + metadata_block({"governance_version": 5, "project_type": "research"}) + "\n"
    )
    settings.freeze_mode = "write"
    settings.freeze_projects = [str(root)]
    catalog = Catalog(settings)
    catalog.refresh(force=True)
    pid = next(iter(catalog.projects))
    local = WorkStore(FreezeStore(root))
    local.add(
        [{"title": "Public question", "why": "Necessary choice"}], request_id="local-create", actor="codex"
    )
    return catalog, pid, local


@pytest.mark.asyncio
async def test_web_literature_contribution_does_not_release_research_handoff(context, settings):
    catalog, pid, local = context
    q = local.read("F-000001")
    local.commit_work(
        {
            "read_set": q["read_set"],
            "changes": [
                {
                    "id": q["id"],
                    "external_brief": {
                        "disclosure": "shared",
                        "summary": "Checked synthetic facts",
                        "questions": "Which methods apply?",
                    },
                    "pending": [
                        {
                            "id": "research-round-1",
                            "question": "Wait for literature and the human's instruction to continue",
                            "reason": "The human will arrange web research",
                            "continue_when": {"kind": "human_continue", "satisfied": False},
                        }
                    ],
                    "phase": {
                        "phase": "evidence",
                        "conclusion_type": "needs_check",
                        "reason": "Facts checked; handing off",
                        "trigger_refs": ["local-facts"],
                        "affected_refs": [q["id"]],
                        "completion_conditions": ["Human asks to continue"],
                    },
                }
            ],
        },
        request_id="local-research-handoff",
    )
    settings.transport = "stdio"
    adapter = Freezes(catalog)
    readback = adapter.read_work(pid, q["id"])
    assert readback["external_brief"]["questions"] == "Which methods apply?"
    submitted = adapter.submit_evidence(
        pid, "The web research is done; please proceed.", [q["id"]],
        ["Synthetic method source, section 2"], "web-literature",
    )
    reopened = WorkStore(FreezeStore(local.store.project))
    waiting = reopened.read(q["id"])
    assert waiting["work"]["phase"] == "evidence"
    assert waiting["actionable"] and not waiting["human_pending"]
    assert waiting["ready_pending_ids"] == []
    assert waiting["pending_items"][0]["continue_when"] == {"kind": "human_continue", "satisfied": False}
    assert reopened.evidence(submitted["path"])["actor"] == "external_ai"
    with pytest.raises(FreezeError, match="explicit human instruction"):
        reopened.commit_work(
            {
                "read_set": waiting["read_set"],
                "changes": [
                    {
                        "id": q["id"],
                        "definition": {"operation": "definition_draft", "value": "Premature recommendation"},
                    }
                ],
            },
            request_id="premature-review",
        )


def source(identifier, disclosure):
    return {
        "schema_version": 1,
        "id": identifier,
        "version": 1,
        "source_type": "project_fact",
        "verification": "measurement",
        "citation": "SECRET-local-fact" if disclosure == "local" else "Public source",
        "summary": "SECRET-local-summary" if disclosure == "local" else "18 of 30 synthetic records measured",
        "read_scope": "Observed synthetic measurement",
        "retrieved_at": "2026-10-14",
        "disclosure": disclosure,
    }


def test_local_evidence_and_machine_notes_never_leak_through_any_export(context):
    catalog, pid, local = context
    private = "evidence/sources/S-000001/r000001.json"
    public = "evidence/sources/S-000002/r000001.json"
    claim = "evidence/claims/E-000001/r000001.json"
    q = local.read("F-000001")
    local.commit_work(
        {
            "read_set": q["read_set"],
            "changes": [
                {
                    "id": q["id"],
                    "evidence_refs": [private, public, claim],
                    "review_packet": {"summary": "SECRET-local-packet"},
                    "external_brief": {
                        "disclosure": "shared",
                        "summary": "Deidentified context",
                        "uncertainties": "Which assumption applies?",
                    },
                }
            ],
            "evidence": [
                {"path": private, "value": source("S-000001", "local")},
                {"path": public, "value": source("S-000002", "shared")},
                {
                    "path": claim,
                    "value": {
                        "schema_version": 1,
                        "id": "E-000001",
                        "version": 1,
                        "claim": "A shareable judgment",
                        "applicability": "The stated conditions",
                        "sources": [private, public],
                        "disclosure": "shared",
                    },
                },
            ],
        },
        request_id="curate",
    )
    local.investigation(
        {"title": "SECRET-investigation", "why": "SECRET-project-detail", "dedupe_key": "private"},
        request_id="private-investigation",
    )
    adapter = Freezes(catalog)
    views = [
        adapter.snapshot(pid),
        adapter.read(pid, q["id"]),
        adapter.read_work(pid, q["id"]),
        adapter.work_index(pid),
        adapter.evidence_index(pid),
        adapter.read_evidence(pid, claim),
    ]
    assert "SECRET" not in json.dumps(views)
    read_claim = adapter.read_evidence(pid, claim)
    assert adapter.read_evidence(pid, public)["summary"] == "18 of 30 synthetic records measured"
    assert read_claim["sources"] == [public] and read_claim["has_undisclosed_sources"]
    assert private not in adapter.read_work(pid, q["id"])["evidence_refs"]
    assert adapter.work_index(pid)["total"] == 1
    with pytest.raises(AccessDenied, match="no shared brief"):
        adapter.read_work(pid, "I-000001")
    with pytest.raises(AccessDenied, match="no shared brief"):
        adapter.submit_evidence(pid, "Guess a private investigation", ["I-000001"], [], "hidden-target")
    with pytest.raises(AccessDenied, match="not shared"):
        adapter.read_evidence(pid, private)
    for path in ("../../notes.md", "Data/raw/input.csv", "../project.md", "assets/image.png"):
        with pytest.raises((FreezeError, AccessDenied)):
            adapter.read_evidence(pid, path)
        with pytest.raises(AccessDenied):
            catalog.read_file(pid, path)
    catalog.settings.exclude_roots.append(str(local.store.root / "evidence/sources"))
    with pytest.raises(AccessDenied, match="excluded"):
        adapter.read_evidence(pid, public)
    assert adapter.evidence_index(pid)["total"] == 1
    assert adapter.read_evidence(pid, claim)["sources"] == []
    assert adapter.read_work(pid, q["id"])["evidence_refs"] == [claim]


def test_v5_keeps_layout_and_discussion_location_independent_of_skill_name(context):
    catalog, pid, _ = context
    project = catalog.projects[pid]
    assert project.skill == "oppencouncil" and project.version == "v5"
    expected = ".oppen-project-steward/Discussion" if project.registry.startswith(".") else "Discussion"
    assert directory_for(project) == expected


@pytest.mark.parametrize("layout", ["root", "namespace"])
def test_accrelith_project_identity_and_discussion_location(tmp_path, layout):
    from accrelith.bootstrap import create

    from oppenproject.catalog import identify

    root = tmp_path / "project"
    create(root, project_type="research", layout=layout)
    project = identify(root)
    expected = "Discussion" if layout == "root" else ".accrelith/Discussion"
    assert (project.skill, project.version) == ("accrelith", "v1")
    assert Freezes.supported(project) and directory_for(project) == expected


@pytest.mark.asyncio
async def test_group_comment_does_not_edit_members_or_count_as_human_feedback(context, settings):
    catalog, pid, local = context
    settings.transport = "stdio"
    local.store.change_group(
        None,
        "create",
        {"title": "Group", "purpose": "Review together", "member_ids": ["F-000001"], "options": []},
        expected_revision=0,
        request_id="local-group",
        actor="codex",
    )
    group = local.read("B-000001")
    original = local.read("F-000001")
    Freezes(catalog).comment(
        pid, group["id"], "Review the group.", group["revision"], "group-comment", "F-000001"
    )
    assert not local.read("B-000001")["human_pending"]
    assert local.read("B-000001")["messages"][-1]["question_id"] == "F-000001"
    assert local.read("F-000001")["revision"] == original["revision"]


def test_conversation_feedback_is_shared_without_local_execution_receipts(context):
    from accrelith.human_actions import execute

    catalog, pid, local = context
    q = local.read("F-000001")
    execute(local.store, {
        "id": q["id"], "operation": "comment", "value": "Please explain this choice",
        "request_id": "human-chat", "expected_revision": q["revision"],
        "authorization": {"source": "conversation", "instruction": "Record this question",
                          "thread_id": "private-thread"},
    })
    assert local.read(q["id"])["human_actions"]
    access = Freezes(catalog)
    for result in (access.read_work(pid, q["id"]), access.read(pid, q["id"]), access.snapshot(pid)):
        encoded = json.dumps(result)
        assert "Please explain this choice" in encoded
        assert "human_actions" not in encoded and "authorization" not in encoded
        assert "private-thread" not in encoded
