"""Check the user-facing vault and the three research governance levels through project entry points."""

import json

import pytest
from test_bootstrap_v5 import create_registered_research

from accrelith import evidence_contracts as contracts
from accrelith import explore
from accrelith import standard_activation as activation
from accrelith.standard_catalog import edit, entry, organize
from accrelith.standard_properties import header
from accrelith.standard_review import approved, refresh, render
from accrelith.standard_vault import note
from accrelith.standards import Standards
from accrelith.store import FreezeError, FreezeStore
from accrelith.workstore import WorkStore


def adopt(lib, identifier, **updates):
    body = {
        "title": "规范 " + identifier,
        "requirement": "检查 " + identifier,
        "when": {"domain": "research"},
        "strength": "required",
        **updates,
    }
    return lib.change(
        {
            "id": identifier,
            "action": "adopt",
            "expected": 0,
            "request_id": identifier,
            "body": body,
            "authorization": {"source": "conversation", "instruction": "Apply this synthetic rule"},
        },
        base=lib.directory,
    )


def test_native_properties_and_version_boundary(tmp_path):
    lib = Standards(tmp_path / "index")
    first = adopt(
        lib, "ONE", when={"domain": "research", "methods": ["TTE"], "all_fields": [["A", "α"], ["B"]]}
    )
    path = lib.vault.draft("ONE")
    assert (
        "二级 · 方法学规范" in path.parts
        and set(header(path.read_bytes())[0]) == {"启用", "强度", "领域"}
        and "```json" not in path.read_text(encoding="utf-8")
    )
    text = path.read_text(encoding="utf-8").replace("强度: 强制", "强度: 建议")
    path.write_text(text.replace("启用: true", "tags: [医学]\n启用: true"), encoding="utf-8")
    old = lib.preview("ONE")
    assert (
        old["modified"]
        and old["draft"]["strength"] == "advisory"
        and lib.list()[0]["body"]["strength"] == "required"
    )
    revised = path.read_text(encoding="utf-8").replace("强度: 建议", "强度: 默认偏好")
    path.write_text(revised, encoding="utf-8")
    with pytest.raises(FreezeError, match="改变"):
        lib.confirm("ONE", old["token"])
    s = entry(lib, "ONE")
    edit(
        lib,
        {
            "action": "save-draft",
            "id": "ONE",
            "token": s["token"],
            "body": {**s["body"], "title": "有意义的标题"},
        },
    )
    path = lib.vault.draft("ONE")
    assert path.stem.startswith("有意义的标题") and header(path.read_bytes())[0]["tags"] == ["医学"]
    assert lib.list()[0]["version"] == 1 and first["revision_sha256"] == lib.list()[0]["revision_sha256"]
    review = entry(lib, "ONE")
    refresh(lib)
    rendered = lib.vault.root.parent / review["review_path"]
    rendered.write_bytes(approved(render(review)))
    assert len(refresh(lib)["confirmations"]) == 1 and lib.list()[0]["version"] == 2
    lib.path.unlink()
    assert lib.list()[0]["body"]["strength"] == "default"
    path.unlink()
    missing = entry(lib, "ONE")
    assert missing["state"] == "工作稿缺失" and not lib.list()
    edit(lib, {"action": "restore", "id": "ONE", "token": missing["token"]})
    assert lib.list()[0]["version"] == 2
    lib.vault.draft("ONE").unlink()
    status = entry(lib, "ONE")
    edit(lib, {"action": "retire", "id": "ONE", "token": status["token"]})
    assert not lib.list() and lib.list(history="ONE")[-1]["state"] == "retired"


def test_legacy_working_layout_keeps_confirmed_fingerprint(tmp_path):
    lib = Standards(tmp_path / "index")
    original = adopt(lib, "S", requirement="Keep the exact rule")
    working = lib.vault.draft("S")
    body = entry(lib, "S")["body"]
    old = lib.vault.root / "S.md"
    working.rename(old)
    old.write_bytes(note(body))
    organize(lib)
    assert (
        not lib.preview("S")["modified"] and lib.list()[0]["revision_sha256"] == original["revision_sha256"]
    )
    assert organize(lib)["verified_revisions"] == 1


def confirm(work, identifier, text, request):
    previous = work.read(identifier)
    work.commit_work(
        {
            "read_set": previous["read_set"],
            "changes": [
                {
                    "id": identifier,
                    "problem_type": "project_fact",
                    "definition": {"operation": "definition_draft", "value": text},
                    "phase": {
                        "phase": "human_review",
                        "conclusion_type": "single_recommendation",
                        "reason": "Synthetic contract",
                        "trigger_refs": ["fixture"],
                        "affected_refs": [identifier],
                        "completion_conditions": ["Human confirmation"],
                    },
                }
            ],
        },
        request_id=request + "-draft",
    )
    candidate = work.read(identifier)
    work.commit_work(
        {
            "read_set": candidate["read_set"],
            "changes": [
                {
                    "id": identifier,
                    "definition": {
                        "operation": "definition_approve",
                        "value": candidate["candidate"]["approval_token"],
                    },
                }
            ],
        },
        request_id=request + "-approve",
        actor="user",
    )
    current = work.read(identifier)["current"]
    return {"question_id": identifier, "version": current["number"], "text_sha256": current["text_sha256"]}


def block(item):
    return "\n```standards-context\n" + json.dumps(item, ensure_ascii=False) + "\n```\n"


def exercise_levels(root, lib):
    create_registered_research(root)
    experiments = []
    for slug in ("paired", "survival"):
        plan = explore.check(root, "create", {"slug": slug, "question": "Synthetic method comparison"})
        explore.apply(root, plan.report)
        experiments.append(plan.report["experiment"])
    a, b = experiments
    work = WorkStore(FreezeStore(root))
    work.add(
        [
            {"title": "项目证据契约", "why": "Synthetic scope"},
            {"title": "第二实验的补充口径", "why": "Synthetic experiment"},
        ],
        request_id="fixtures",
        actor="codex",
    )
    project = confirm(
        work,
        "F-000001",
        "两个实验均报告观察结局。"
        + block(
            {
                "settings": {"display": "count"},
                "evidence": {"结局": "观察结局", "比较组": "A 与 B", "随访": "12 周"},
            }
        )
        + block({"experiment": a["id"], "methods": ["TTE", "CCW"]}),
        "project",
    )
    experiment = confirm(
        work,
        "F-000002",
        "第二实验使用 Cox。" + block({"methods": ["Cox"], "evidence": {"效应量": "HR"}}),
        "experiment",
    )
    contracts.bind(root, project)
    contracts.bind(root, experiment, experiment=b["id"])
    assert not contracts.bind(root, project)["changed"]
    adopt(lib, "GLOBAL")
    for method in ("tte", "ccw", "cox"):
        adopt(lib, method.upper(), when={"domain": "research", "methods": [method]})
    adopt(lib, "PREF", strength="default", setting={"name": "display", "value": "percent"})
    outputs = []
    for exp in experiments:
        facts = activation.context(root, exp["path"] + "/planned.csv")
        result = activation.resolve(lib, facts)
        outputs.append(result)
    assert [r["hierarchy"]["level_1"]["standards"] for r in outputs] == [["GLOBAL"], ["GLOBAL"]]
    assert [r["hierarchy"]["level_2"]["standards"] for r in outputs] == [["CCW", "TTE"], ["COX"]]
    assert [[ref["question_id"] for ref in r["hierarchy"]["level_3"]["bindings"]] for r in outputs] == [
        ["F-000001"],
        ["F-000001", "F-000002"],
    ]
    assert outputs[1]["hierarchy"]["level_3"]["evidence"] == {
        "结局": "观察结局",
        "比较组": "A 与 B",
        "随访": "12 周",
        "效应量": "HR",
    }
    assert all(not r["conflicts"] and "PREF" not in [i["id"] for i in r["applicable"]] for r in outputs)
    return work, experiments, project, outputs


def test_three_levels_compose_per_experiment_and_hold_stale_contracts(tmp_path):
    root = tmp_path / "project"
    lib = Standards(tmp_path / "index")
    work, (a, b), project, _ = exercise_levels(root, lib)
    with pytest.raises(FreezeError, match="实验路径"):
        activation.context(root, a["path"] + "/planned.csv", experiment=b["id"])
    adopt(lib, "CONFLICT", when={"methods": ["cox"]}, setting={"name": "display", "value": "percent"})
    assert (
        activation.resolve(lib, activation.context(root, experiment=b["id"]))["conflicts"][0]["id"]
        == "CONFLICT"
    )
    assert not activation.resolve(lib, activation.context(root, experiment=a["id"]))["conflicts"]
    revised = confirm(work, "F-000001", "经确认的修订项目契约", "revision")
    with pytest.raises(FreezeError, match="确认版本已改变"):
        activation.context(root, experiment=b["id"])
    with pytest.raises(FreezeError, match="原内容指纹"):
        contracts.bind(root, revised)
    contracts.bind(root, revised, previous=project["text_sha256"])
    assert activation.context(root, experiment=a["id"])["contracts"][0]["version"] == 2


def test_branch_missing_content_and_duplicate_draft_only_block_affected_rule(tmp_path):
    lib = Standards(tmp_path / "index")
    adopt(lib, "SAFE")
    adopt(lib, "TEST", when={"methods": ["tte"]})
    draft = lib.vault.draft("TEST")
    duplicate = draft.with_name("复制的规范（TEST）.md")
    duplicate.write_bytes(draft.read_bytes())
    assert [r["id"] for r in lib.list()] == ["SAFE"]
    assert "重复工作稿" in entry(lib, "TEST")["problem"]
    assert entry(lib, "SAFE")["effective_version"] == 1
    duplicate.unlink()
    initial = lib.list(history="TEST")[0]
    source = lib.vault.snapshot("TEST", initial["content_sha256"])
    raw = source.read_bytes()
    source.unlink()
    lib.path.unlink(missing_ok=True)
    assert [r["id"] for r in lib.list()] == ["SAFE"]
    source.write_bytes(raw)
    for request in ("from-first-device", "from-second-device"):
        event = {k: v for k, v in initial.items() if k not in {"body", "revision_sha256"}}
        event.update(version=2, parent=initial["revision_sha256"], request_id=request)
        lib.vault.publish(event, raw)
    assert "多个已确认分支" in entry(lib, "TEST")["problem"] and [r["id"] for r in lib.list()] == ["SAFE"]


def test_bad_unconfirmed_property_preserves_effective_and_interrupted_adoption_recovers(tmp_path):
    lib = Standards(tmp_path / "index")
    request = {
        "id": "ONE",
        "action": "adopt",
        "expected": 0,
        "request_id": "checked",
        "body": {"title": "恢复", "requirement": "实际要求", "strength": "required", "when": {}},
        "authorization": {"source": "conversation", "instruction": "Synthetic adoption"},
    }
    first = lib.change(request, base=tmp_path)
    draft = lib.vault.draft("ONE")
    revised = draft.read_text(encoding="utf-8").replace("强度: 强制", "强度: 拼写错误")
    draft.write_text(revised, encoding="utf-8")
    status = entry(lib, "ONE")
    assert (
        status["state"] == "工作稿待修正"
        and status["effective_version"] == 1
        and lib.list()[0]["version"] == 1
    )
    draft.unlink()
    assert lib.change(request, base=tmp_path) == first and not draft.exists()
    lib.vault.receipt("checked").unlink()
    assert lib.change(request, base=tmp_path) == first and draft.exists()


def test_human_toggle_subject_and_text_only_requirements(tmp_path):
    lib = Standards(tmp_path / "lib")
    body = {"title": "展示规则", "requirement": "每项一行"}
    request = {
        "id": "TEXT",
        "action": "adopt",
        "expected": 0,
        "request_id": "ordinary",
        "body": body,
        "authorization": {"source": "conversation", "instruction": "每项一行"},
    }
    lib.change(request, base=tmp_path)
    facts = {"project": str(tmp_path), "domain": "research", "kind": "table", "fields": [], "methods": []}
    assert activation.resolve(lib, facts)["applicable"][0]["execution"] == {"mode": "text"}
    s = entry(lib, "TEXT")
    controls = {
        "enabled": False,
        "strength": "required",
        "requirement": "完整句子",
        "category": "展示与写作规范/文字",
    }
    edit(lib, {"action": "save-human", "id": "TEXT", "token": s["token"], "controls": controls})
    assert lib.list()[0]["body"]["requirement"] == "每项一行"
    staged = entry(lib, "TEXT")
    assert staged["state"] == "待确认停用"
    lib.confirm("TEXT", staged["review"]["token"])
    assert not lib.list()
    retired = entry(lib, "TEXT")
    edit(
        lib,
        {
            "action": "save-human",
            "id": "TEXT",
            "token": retired["token"],
            "controls": {**controls, "enabled": True},
        },
    )
    assert not lib.list()
    lib.confirm("TEXT", entry(lib, "TEXT")["review"]["token"])
    effective = activation.resolve(lib, facts)["applicable"][0]
    assert effective["strength"] == "required" and effective["execution"] == {"mode": "text"}
    assert (
        effective["requirement"] == "完整句子"
        and "展示与写作规范/文字/" in lib.vault.draft("TEXT").as_posix()
    )
    assert set(header(lib.vault.draft("TEXT").read_bytes())[0]) == {"启用", "强度", "领域"}


def test_only_explicit_checks_are_required(tmp_path):
    from accrelith.standards import sha

    lib = Standards(tmp_path / "lib")
    lib.directory.mkdir()
    program = b"print('checked')\n"
    (lib.directory / "check.py").write_bytes(program)
    assets = {
        "check": {"type": "python", "source": "check.py", "usage": "Check values", "sha256": sha(program)}
    }
    adopt(lib, "STRICT", assets=assets, required_check="check")
    adopt(lib, "OPTIONAL", assets=assets)
    adopt(lib, "WORDS", strength="required")
    facts = {"project": str(tmp_path), "domain": "research", "kind": "table", "fields": [], "methods": []}
    modes = {r["id"]: r["execution"] for r in activation.resolve(lib, facts)["applicable"]}
    assert modes == {
        "STRICT": {"mode": "required_check", "asset": "check"},
        "OPTIONAL": {"mode": "text"},
        "WORDS": {"mode": "text"},
    }
    lib.vault.asset_path(sha(program)).unlink()
    result = activation.resolve(lib, facts)
    assert [r["id"] for r in result["conflicts"]] == ["STRICT"]
    assert [r["id"] for r in result["applicable"]] == ["OPTIONAL", "WORDS"]


def test_changing_human_wording_keeps_the_original_confirmed_numerical_check(tmp_path):
    from pathlib import Path

    fixture = Path(__file__).resolve().parents[2] / "examples/risk-difference"
    lib = Standards(tmp_path / "index")
    definition = json.loads((fixture / "standard.json").read_text(encoding="utf-8"))
    del definition["required_check"]
    definition["assets"]["check"]["source"] = str(fixture / "check.py")
    adopt(lib, "SCI-001", **definition)
    s = entry(lib, "SCI-001")
    edit(
        lib,
        {
            "action": "save-human",
            "id": "SCI-001",
            "token": s["token"],
            "controls": {
                "enabled": True,
                "requirement": "核对配对风险和风险差。",
                "strength": "required",
                "category": s["category"],
            },
        },
    )
    review = entry(lib, "SCI-001")
    assert review["execution"] == {"mode": "required_check", "asset": "check"}
    lib.confirm("SCI-001", review["review"]["token"])
    assert lib.list()[0]["body"]["required_check"] == "check"
