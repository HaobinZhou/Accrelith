import json
import sqlite3
from uuid import uuid4

import pytest
from test_analysis_results import confirm, prepare, run, study  # noqa: F401

from accrelith import analysis_results as results
from accrelith import result_confirmation as confirmation
from accrelith.project_registry import Registry
from accrelith.store import FreezeError


@pytest.fixture
def chat(tmp_path, monkeypatch):
    thread = str(uuid4())
    home = tmp_path / "codex"
    sessions = home / "sessions"
    sessions.mkdir(parents=True)
    log = sessions / ("rollout-example-" + thread + ".jsonl")
    log.write_text(
        json.dumps(
            {"type": "session_meta", "payload": {"id": thread, "source": "vscode", "thread_source": "user"}}
        )
        + "\n"
    )
    with sqlite3.connect(home / "state_5.sqlite") as db:
        db.execute("CREATE TABLE threads (id TEXT PRIMARY KEY, rollout_path TEXT)")
        db.execute("INSERT INTO threads VALUES (?, ?)", (thread, str(log)))
    monkeypatch.setattr(confirmation, "codex_home", lambda: home)
    monkeypatch.setenv("CODEX_THREAD_ID", thread)

    def send(role, text="", *, thread_id=thread, turn=None, trigger="composer"):
        message = str(uuid4())
        item = {
            "type": role,
            "id": message,
            "content": [{"type": "Text" if role == "AgentMessage" else "text", "text": text}],
        }
        if role == "AgentMessage":
            item["phase"] = "final_answer"
        payload = {
            "thread_id": thread_id,
            "turn_id": turn or str(uuid4()),
            "type": "item_completed",
            "item": item,
        }
        if role == "task_started":
            payload = {"type": "task_started", "turn_id": turn, "turn_attribution": {"turn_trigger": trigger}}
        with log.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"type": "event_msg", "payload": payload}) + "\n")
        return message

    return send


def test_normal_chat_replaces_only_after_the_latest_human_reply(study, chat):  # noqa: F811
    confirm(study, prepare(study))
    run(study, "first")
    run(study, "second")
    first = results.review(Registry(study), "first", "主分析", ["tables/risk.csv"])
    chat("AgentMessage", "主分析，Run first，风险 0.3。\n" + first["confirmation_prompt"])
    message = chat("UserMessage", "把这个定为最终结果")
    event = results.adopt(study, "first", "主分析", ["tables/risk.csv"], first["token"])
    assert event["authority"]["message_id"] == message
    assert event["authority"]["instruction"] == "把这个定为最终结果"
    assert event == results.adopt(study, "first", "主分析", ["tables/risk.csv"], first["token"])
    note = (study / "Results/current.md").read_bytes()
    second = results.review(Registry(study), "second", "主分析", ["tables/risk.csv"])
    chat("AgentMessage", second["confirmation_prompt"])
    refusal = "研究者没有授权且明确不同意采纳此候选。"
    chat("UserMessage", refusal)
    chat("CommandExecution", "我确认采纳")
    chat("UserMessage", "我确认采纳", thread_id=str(uuid4()))
    for quote in (refusal, "我确认采纳", None):
        with pytest.raises(FreezeError):
            results.adopt(study, "second", "主分析", ["tables/risk.csv"], second["token"], instruction=quote)
    assert (study / "Results/current.md").read_bytes() == note
    chat("AgentMessage", first["confirmation_prompt"] + "\n" + second["confirmation_prompt"])
    chat("UserMessage", "把这个定为最终结果")
    with pytest.raises(FreezeError):
        results.adopt(study, "second", "主分析", ["tables/risk.csv"], second["token"])
    chat("AgentMessage", second["confirmation_prompt"])
    chat(
        "UserMessage",
        "# Response annotations:\n<response-annotations>同意旧版</response-annotations>"
        "\n\n## My request:\n就用这版作为最终结果，替换 first。",
    )
    chat("AgentMessage", "正在核对。")
    assert results.adopt(study, "second", "主分析", ["tables/risk.csv"], second["token"])["run"] == "second"
    assert results.adopt(study, "second", "主分析", ["tables/risk.csv"], second["token"])["run"] == "second"
    assert len(Registry(study).metadata["result_selections"]["主分析"]) == 2


@pytest.mark.parametrize(
    "words",
    [
        "我会明确说，把这个定为最终结果之类的话",
        "定为最终结果（不是定位）",
        "把这个定位最终结果",
        "如果没有问题就采纳",
        "先别定稿",
        "采用 Run 003 的主分析表",
        "请回复“把这个定为最终结果”",
        "可以作为正式结果吗？",
        "等我看完再定",
        "我同意你的分析，但我不同意采纳",
        "不要把它定为正式结果",
        "confirm this if the fit passes",
        "把这个定为最终结果，然后撤回",
    ],
)
def test_quoted_deferred_mismatched_and_negated_decisions(words):
    assert not confirmation.affirmative(words, decision_view(), True)


def decision_view():
    return {
        "candidate": {"run": "run002", "purpose": "主分析", "files": ["tables/main.csv"]},
        "fits": {"Fit001": "main.csv", "Fit002": "sensitivity.csv"},
        "output_fits": {"tables/main.csv": ["Fit001"]},
        "previous": {"run": "run001"},
    }


@pytest.mark.parametrize(
    "words",
    [
        "把这个定为最终结果",
        "定为最终结果",
        "采用这版",
        "就按这版定稿",
        "可以，就把这版作为正式结果。",
        "这个就当最终结果吧",
        "正式结果就用这个",
        "就以这版为准",
        "好，这个就定了",
        "这就是最终结果",
        "定稿吧",
        "这版作为最终结果使用",
        "确认采纳 Run 002 / Fit 001 的主分析表，替换 Run 001",
        "adopt this result",
    ],
)
def test_natural_decisions_without_a_user_supplied_token(words):
    assert confirmation.affirmative(words, decision_view(), True)


def test_short_answer_only_to_a_focused_question(study, chat):  # noqa: F811
    confirm(study, prepare(study))
    run(study, "first")
    v = results.review(Registry(study), "first", "主分析")
    for question in ("数值看清楚了吗？", "需要继续核查吗？"):
        chat("AgentMessage", v["confirmation_prompt"] + "\n" + question)
        chat("UserMessage", "好的")
        with pytest.raises(FreezeError):
            results.adopt(study, "first", "主分析", [], v["token"])
    chat("AgentMessage", v["confirmation_prompt"])
    chat("UserMessage", "好的")
    assert results.adopt(study, "first", "主分析", [], v["token"])["state"] == "adopted"


@pytest.mark.parametrize("final_words", ["把这个定为最终结果", "定为最终结果"])
def test_only_the_same_pending_candidate_survives_clarification(study, chat, final_words):  # noqa: F811
    confirm(study, prepare(study))
    run(study, "first")
    run(study, "updated")
    first = results.review(Registry(study), "first", "主分析", ["tables/risk.csv"])
    chat("AgentMessage", first["confirmation_prompt"])
    chat("UserMessage", "把这个定为最终结果")
    results.adopt(study, "first", "主分析", ["tables/risk.csv"], first["token"])
    note = (study / "Results/current.md").read_bytes()
    v = results.review(Registry(study), "updated", "主分析", ["tables/risk.csv"])
    for question, reply, decision in [
        ("解释一下这张表的风险差。", "风险差是每千人减 200。", "好的"),
        ("先别定稿。", "明白。", "把这个定为最终结果"),
        ("先不要定稿，请解释这张表。", "两组风险都列在表中。", "把这个定为最终结果"),
        ("为什么今天下雨？", "因为有雨云。", "把这个定为最终结果"),
        ("这张表的风险差是什么意思？", "我们换成另一张表，Fit002。", "把这个定为最终结果"),
        ("这张表的风险差是什么意思？", first["confirmation_prompt"].split("\n\n")[0], "把这个定为最终结果"),
        (
            "这个数是多少？",
            first["confirmation_prompt"] + "\n" + v["confirmation_prompt"],
            "把这个定为最终结果",
        ),
    ]:
        chat("AgentMessage", v["confirmation_prompt"])
        chat("UserMessage", question)
        chat("AgentMessage", reply)
        chat("UserMessage", decision)
        with pytest.raises(FreezeError):
            results.adopt(study, "updated", "主分析", ["tables/risk.csv"], v["token"])
        assert (study / "Results/current.md").read_bytes() == note
    chat("AgentMessage", v["confirmation_prompt"])
    chat("UserMessage", "解释一下这张表的风险差。")
    chat("AgentMessage", "风险差是每千人减 200。")
    chat("UserMessage", "为什么？")
    chat("AgentMessage", "这是两组绝对风险的差。")
    message = chat("UserMessage", final_words)
    event = results.adopt(study, "updated", "主分析", ["tables/risk.csv"], v["token"])
    assert event["authority"]["message_id"] == message and event["run"] == "updated"
    assert event == results.adopt(study, "updated", "主分析", ["tables/risk.csv"], v["token"])
    assert (study / "Results/current.md").read_bytes() != note


def test_partial_approval_does_not_confirm_multiple_files_or_series():
    view = decision_view()
    view["candidate"]["files"].append("figures/risk.svg")
    view["output_fits"]["figures/risk.svg"] = ["Fit002"]
    assert not confirmation.affirmative("采纳 tables/main.csv", view, True)
    assert not confirmation.affirmative("把 Fit001 定为最终结果", view, True)
    assert not confirmation.affirmative("把这张表定为最终结果", view, True)
    assert confirmation.affirmative("把这个定为最终结果", view, True)
    view = decision_view()
    view["fits"] = {"reused-name": "unrelated.csv"}
    view["fit_sources"] = {"tables/main.csv": {"main": {"run": "source", "fit": "source-fit"}}}
    assert not confirmation.affirmative("把 reused-name 定为最终结果", view, True)
    assert confirmation.affirmative("把 source-fit 定为最终结果", view, True)


def test_new_turn_requires_a_new_recorded_human_message(chat):
    chat("AgentMessage", "候选摘要")
    turn = str(uuid4())
    chat("task_started", turn=turn)
    chat("UserMessage", "把这个定为最终结果", turn=turn)
    assert confirmation.host_reply()[1] == "把这个定为最终结果"
    chat("task_started", turn=str(uuid4()))
    with pytest.raises(FreezeError):
        confirmation.host_reply()
    chat("AgentMessage", "候选摘要")
    turn = str(uuid4())
    chat("task_started", turn=turn, trigger="agent")
    chat("UserMessage", "把这个定为最终结果", turn=turn)
    with pytest.raises(FreezeError):
        confirmation.host_reply()


def test_local_project_spelling_is_not_part_of_a_researchers_decision(study, chat, monkeypatch):  # noqa: F811
    confirm(study, prepare(study))
    run(study, "first")
    v = results.review(Registry(study), "first", "主分析")
    monkeypatch.chdir(study)
    chat("AgentMessage", v["confirmation_prompt"])
    chat("UserMessage", "把这个定为最终结果")
    assert results.adopt(".", "first", "主分析", [], v["token"])["state"] == "adopted"
