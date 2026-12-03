"""Connect whole, reviewable manuscripts to the existing formal definition history."""

from __future__ import annotations

import json

from . import project_transaction as tx
from .definitions import approval_token, read_definition
from .human_actions import execute
from .project import json_bytes, unique_object
from .project_registry import Registry, relative_path, within
from .protocol_review import note_identity
from .standard_vault import LIMIT
from .store import FreezeError, FreezeStore, ordinary_file
from .workstore import WorkStore


def research(root):
    registry = Registry(root)
    if not registry.project.run_results:
        raise FreezeError(
            "This project uses its original governor. Protocol review publication is still available."
        )
    return registry


def scope_for(registry, explore):
    if explore is None:
        return "main"
    area = registry.roles()["explore"]
    relative_path(registry.root, explore, directory=True, required=True)
    if explore == area or not within(explore, area) or within(explore, area + "/_archive"):
        raise FreezeError("Use the project-relative directory of an active exploration")
    if any(
        item["path"] == explore and item["status"] == "abandoned"
        for item in registry.metadata.get("experiments", {}).values()
    ):
        raise FreezeError("Archived explorations retain their historical runs and Protocol")
    return explore


def manuscript(root, descriptor, owner):
    """Resolve only the exact manuscript identified by the confirmed definition."""
    expected = f"Protocol/editions/{owner['id']}/{descriptor['sha256']}.md"
    if descriptor["id"] != owner["id"] or descriptor["path"] != expected:
        raise FreezeError("Protocol edition does not belong to this study plan")
    raw = ordinary_file(relative_path(root, expected, required=True), LIMIT)
    if tx.digest(raw) != descriptor["sha256"] or note_identity(raw) != (owner["id"], descriptor["edition"]):
        raise FreezeError("Protocol manuscript changed since it was reviewed")
    return raw.decode("utf-8")


def edition(registry, scope="main", version=None):
    owner = registry.metadata.get("protocols", {}).get(scope)
    if not owner:
        return None
    store = FreezeStore(registry.root)
    if version is None and not store.read_question(owner["question_id"])["definition"]["current_version"]:
        return None
    record = read_definition(store, owner["question_id"], version)
    descriptor = json.loads(record["text"], object_pairs_hook=unique_object)
    text = manuscript(registry.root, descriptor, owner)
    ref = {**descriptor, "scope": scope, "question_id": owner["question_id"], "version": record["number"]}
    return ref, text


def pinned(registry, ref):
    result = edition(registry, ref["scope"], ref["version"])
    if result is None or result[0] != ref:
        raise FreezeError("The referenced formal Protocol edition cannot be verified")
    return result[1]


def review_view(registry, scope):
    owner = registry.metadata.get("protocols", {}).get(scope)
    if not owner:
        raise FreezeError("This project has no Protocol in the selected scope")
    effective = edition(registry, scope)
    question = FreezeStore(registry.root).read_question(owner["question_id"])
    draft = question["definition"]["draft"]
    candidate = None
    if draft and question["work"]["phase"] == "human_review":
        ref = json.loads(draft["text"], object_pairs_hook=unique_object)
        candidate = {
            **ref,
            "text": manuscript(registry.root, ref, owner),
            "question_id": owner["question_id"],
            "revision": question["revision"],
            "token": approval_token(draft),
        }
    return {
        "effective": {**effective[0], "text": effective[1]} if effective else None,
        "candidate": candidate,
    }


def prepare(root, source, explore=None):
    with tx.project_lock(root):
        registry = research(root)
        scope = scope_for(registry, explore)
        path = relative_path(registry.root, source, required=True)
        if path.suffix.lower() != ".md" or within(source, "Protocol/editions"):
            raise FreezeError("Supply the project-authored working Protocol Markdown")
        if (explore and not within(source, explore)) or (
            not explore and within(source, registry.roles()["explore"])
        ):
            raise FreezeError("The working Protocol must belong to the selected research scope")
        raw = ordinary_file(path, LIMIT)
        identifier, label = note_identity(raw)
        checksum = tx.digest(raw)
        snapshot = f"Protocol/editions/{identifier}/{checksum}.md"
        descriptor = {"id": identifier, "edition": label, "sha256": checksum, "path": snapshot}
        if explore:
            main = edition(registry)
            if not main:
                raise FreezeError("Confirm the parent Main Protocol before preparing an exploration edition")
            descriptor["parent"] = main[0]
        owners = registry.metadata.setdefault("protocols", {})
        owner = owners.get(scope)
        if (
            owner
            and owner["id"] != identifier
            or any(key != scope and item["id"] == identifier for key, item in owners.items())
        ):
            raise FreezeError("The Protocol ID and its research scope must remain stable")
        store = FreezeStore(registry.root)
        work = WorkStore(store)
        if not owner:
            item = {
                "title": "Protocol · " + identifier,
                "why": "确认本研究采用的完整方案版本",
                "group": "Protocol",
                "problem_type": "protocol",
            }
            request_id = "protocol-owner-" + tx.digest(scope.encode())
            qid = work.add([item], request_id=request_id, actor="codex")["ids"][0]
            owners[scope] = {"id": identifier, "question_id": qid}
        else:
            qid = owner["question_id"]
        question = store.read_question(qid)
        wording = json_bytes(descriptor).decode().strip()
        for past in question["definition"]["versions"]:
            prior = json.loads(past["text"])
            if prior["edition"] == label and past["text"] != wording:
                raise FreezeError("Choose a new edition for changed Protocol content or parentage")
        on_disk = tx.file_digest(relative_path(registry.root, snapshot))
        if on_disk is not None and on_disk != checksum:
            raise FreezeError("The archived Protocol edition has changed")
        if not owner or on_disk is None:
            registry.commit(
                writes={snapshot: raw} if on_disk is None else {}, reads={source: checksum, snapshot: on_disk}
            )
        current = question["definition"]["versions"]
        draft = question["definition"]["draft"]
        if current and current[-1]["text"] == wording:
            return {
                "state": "effective",
                "other_candidate_pending": bool(draft),
                **edition(registry, scope)[0],
            }
        if not draft or draft["text"] != wording or question["work"]["phase"] != "human_review":
            revision = question["revision"]
            work.commit_work(
                {
                    "read_set": {qid: revision},
                    "changes": [
                        {
                            "id": qid,
                            "definition": {"operation": "definition_draft", "value": wording},
                            "phase": {
                                "phase": "human_review",
                                "reason": "研究方案版本已备妥",
                                "trigger_refs": [source],
                                "affected_refs": [snapshot],
                                "conclusion_type": "single_recommendation",
                                "completion_conditions": ["人类确认本版方案"],
                            },
                        }
                    ],
                },
                actor="codex",
                request_id=f"protocol-draft-{qid}-{revision}-{checksum}",
            )
            question = store.read_question(qid)
        return {
            "state": "review",
            **descriptor,
            "question_id": qid,
            "revision": question["revision"],
            "token": approval_token(question["definition"]["draft"]),
        }


def confirm(root, *, explore, revision, token, instruction):
    with tx.project_lock(root):
        registry = research(root)
        scope = scope_for(registry, explore)
        owner = registry.metadata.get("protocols", {}).get(scope)
        if not owner:
            raise FreezeError("Prepare this Protocol edition for review first")
        qid = owner["question_id"]
        request_id = f"protocol-approve-{qid}-{revision}-{token}"
        result = execute(
            FreezeStore(root),
            {
                "id": qid,
                "operation": "definition_approve",
                "value": token,
                "expected_revision": revision,
                "request_id": request_id,
                "authorization": {"source": "conversation", "instruction": instruction},
            },
        )
        question = result["result"]
        receipt = next(item for item in question["human_actions"] if item["request_id"] == request_id)
        version = receipt["version"]
        return {
            "state": "effective" if version == question["definition"]["current_version"] else "historical",
            **edition(registry, scope, version)[0],
        }
