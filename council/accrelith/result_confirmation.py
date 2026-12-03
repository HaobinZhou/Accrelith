"""Verify a result decision against the user's reply to a visible review in local Codex history."""

import json
import os
import re
import sqlite3
import unicodedata
from pathlib import Path
from uuid import UUID

from . import project_transaction as tx
from .registry import project_identity
from .store import FreezeError, governance_registry

REFERENCE = re.compile(r"\b(?:AC|OC)-[a-f0-9]{24}\b")
QUESTION = "把这份候选定为最终结果吗？"


def clarification(words, proposal):
    """Only an informational follow-up can carry an earlier proposal into the next turn."""
    words = unicodedata.normalize("NFKC", words).casefold().strip()
    shift = (
        r"另[一外]|第[二三两]\s*[份张组个]|换(?:个|成|一)|先[别不]|暂[缓停不]|撤[回销]|重新|重跑|改成|修改"
        r"|不(?:要|采纳|同意)|instead|another|different|withdraw|redo|hold off|not yet|do not|don't"
    )
    if not words or re.search(shift, words):
        return False
    question = re.search(
        r"解释|说明一下|怎么理解|什么意思|意味着|为什么|为何|如何理解|怎么看|怎么(?:算|得出)|是多少"
        r"|(?:这|那|刚才|上面|该).{0,60}(?:吗|呢|\?)"
        r"|\b(?:explain|clarify|why|how (?:is|was|did)|what (?:does|is|was))\b|(?:[?？]|[呢吗][。.]?)$",
        words,
    )
    if not question:
        return False
    if re.fullmatch(
        r"(?:(?:这(?:个)?(?:是)?|那)?(?:为什么|为何|怎么理解|解释一下|什么意思)|why|please explain"
        r"|what does (?:this|that) mean)[呢吗 ?？。.!]*",
        words,
    ):
        return True
    if re.search(
        r"(?:[这那该此]|刚才的?|上面的?)(?:一?[张份个次组项版套幅里些]|个)?(?:表|图|数|结果|候选|估计|分析|差|值|单位|验证)"
        r"|[这那](?:个)?(?:是|指)(?:什么|哪)|[这那](?:个)?(?:怎么理解|意味着什么)"
        r"|\b(?:this|that|these|those) (?:result|table|figure|estimate|number|difference|interval)",
        words,
    ):
        return True
    # Use the actual visible review vocabulary for study-specific terminology.
    summary = proposal.split("[候选运行记录]", 1)[0].casefold()
    common = {"what", "does", "this", "that", "the", "can", "you", "how", "was", "why", "explain", "please"}
    terms = re.findall(r"(?=([\u3400-\u9fff]{3}))|(\b[a-z][\w-]{2,}\b)", words)
    return any((a or b) not in common and (a or b) in summary for a, b in terms)


def reference(root, token):
    root = Path(root).resolve(strict=True)
    _, governor = governance_registry(root)
    prefix = "AC-" if governor == "accrelith" else "OC-"
    return prefix + tx.digest((project_identity(root) + "/" + token).encode())[:24]


def codex_home():
    # Use the owner's installed host, never a project-provided transcript, database or fixture.
    if os.name == "posix":
        import pwd

        return Path(pwd.getpwuid(os.getuid()).pw_dir) / ".codex"
    return Path.home() / ".codex"


def host_reply():
    thread = os.environ.get("CODEX_THREAD_ID", "")
    try:
        if str(UUID(thread)) != thread:
            raise ValueError
    except ValueError:
        raise FreezeError(
            "Formal adoption needs the researcher's explicit reply in the current Codex chat"
        ) from None
    home = codex_home()
    databases = [p for p in home.glob("state_*.sqlite") if re.fullmatch(r"state_\d+\.sqlite", p.name)]
    databases.sort(key=lambda p: int(p.stem.split("_")[-1]), reverse=True)
    for path in databases:
        if path.is_symlink():
            continue
        try:
            db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)
            try:
                row = db.execute("SELECT rollout_path FROM threads WHERE id = ?", (thread,)).fetchone()
            finally:
                db.close()
        except sqlite3.Error:
            continue
        if row:
            log = Path(row[0]).resolve(strict=True)
            if not log.is_relative_to((home / "sessions").resolve()) or not log.name.endswith(
                thread + ".jsonl"
            ):
                raise FreezeError("The current Codex chat has no registered local interactive history")
            return read_reply(log, thread)
    raise FreezeError("Cannot verify this Codex chat in local history. Use the signed-in workbench.")


def read_reply(log, thread):
    assistant = None
    visible_refs = set()
    proposal = ""
    offered = False
    pending = frozenset()
    discussion = []
    decision = None
    active_turn = None
    user_turn = True
    interactive = False
    # Read only the host's completed, user-visible message events. Tool output, injected
    # context, raw model inputs and compaction summaries cannot attest a human decision.
    with log.open("rb") as stream:
        for line in stream:
            if not line.endswith(b"\n"):
                raise FreezeError("Codex is saving the chat. Retry after the message is recorded.")
            if b'"session_meta"' in line and not interactive:
                event = json.loads(line)
                if event.get("type") == "session_meta":
                    meta = event["payload"]
                    interactive = (
                        meta.get("id") == thread
                        and meta.get("source") in ("vscode", "cli")
                        and meta.get("thread_source") in ("user", None)
                    )
                    if not interactive:
                        raise FreezeError("Result decisions require a human's interactive Codex chat")
                    continue
            if b'"task_started"' in line:
                event = json.loads(line)
                payload = event.get("payload", {})
                if event.get("type") == "event_msg" and payload.get("type") == "task_started":
                    active_turn = payload.get("turn_id")
                    attribution = payload.get("turn_attribution")
                    user_turn = not attribution or (
                        not attribution.get("initiating_agent_path")
                        and not attribution.get("parent_turn_id")
                        and attribution.get("turn_trigger") in ("composer", "queue")
                    )
                    if not user_turn:
                        assistant, visible_refs, offered = None, set(), False
                        pending, discussion = frozenset(), []
                    continue
            if b'"item_completed"' not in line or not (b'"UserMessage"' in line or b'"AgentMessage"' in line):
                continue
            event = json.loads(line)
            payload = event.get("payload", {})
            if (event.get("type"), payload.get("type"), payload.get("thread_id")) != (
                "event_msg",
                "item_completed",
                thread,
            ):
                continue
            item = payload["item"]
            parts = item.get("content", [])
            text = "\n".join(p["text"] for p in parts if p.get("type") in ("text", "Text"))
            if not user_turn:
                continue
            if item["type"] == "AgentMessage" and item.get("phase") in ("commentary", "final_answer", None):
                assistant = text
                refs = REFERENCE.findall(text)
                visible_refs.update(refs)
                if refs and QUESTION in text:
                    proposal = text
                    offered = True
                if pending:
                    discussion.append(text)
            elif item["type"] == "UserMessage":
                user_text = text if all(p.get("type") in ("text", "Text") for p in parts) else ""
                reviewed = pending
                if visible_refs:
                    reviewed = frozenset(visible_refs)
                    if not offered:
                        reviewed |= pending
                    pending = reviewed if offered and len(reviewed) == 1 else frozenset()
                    if not offered and not REFERENCE.search(assistant or ""):
                        reviewed = frozenset()
                    discussion = []
                decision = (
                    assistant,
                    user_text,
                    thread,
                    payload["turn_id"],
                    item["id"],
                    reviewed,
                    tuple(discussion),
                )
                words = request_text(user_text)
                if pending and clarification(words, proposal):
                    discussion.append(words)
                else:
                    pending, discussion = frozenset(), []
                assistant, visible_refs, offered = None, set(), False
    if (
        not interactive
        or not user_turn
        or not decision
        or not decision[0]
        or (active_turn and decision[3] != active_turn)
    ):
        raise FreezeError("Present the exact candidate in Codex before the researcher explicitly confirms it")
    return decision


def request_text(raw):
    # Codex annotations quote old assistant text. Only the human's own request may approve.
    if raw.startswith("# Response annotations:") and "</response-annotations>" in raw:
        _, _, tail = raw.rpartition("</response-annotations>")
        match = re.fullmatch(r"\s*## My request:\s*(.*?)\s*", tail, re.S)
        return match[1] if match else ""
    return raw.strip()


def candidate_sources(view):
    fit_ids, origin_runs = set(), set()
    for path in view["candidate"]["files"]:
        sources = view.get("fit_sources", {}).get(path)
        if sources:
            fit_ids.update(ref["fit"] for ref in sources.values())
            origin_runs.update(ref["run"] for ref in sources.values())
        else:
            fit_ids.update(view["output_fits"].get(path, ()))
            fit_ids.update(fit for fit, source in view["fits"].items() if source == path)
            if len(view["fits"]) == 1:
                fit_ids.update(view["fits"])
    return fit_ids, origin_runs


def affirmative(words, view, focused):
    """Accept complete, unqualified instructions; a quotation, future example or refusal is not a decision."""
    words = unicodedata.normalize("NFKC", words).casefold().strip()
    if not words or any(c in words for c in '?¿\n`“”"「」'):
        return False
    words = words.rstrip("。.!！").strip()
    if focused and words in {
        "好",
        "好的",
        "可以",
        "是",
        "是的",
        "确定",
        "确认",
        "同意",
        "我同意",
        "我确认",
        "可以定稿了",
        "就这版",
        "就定这版",
        "定稿吧",
        "就这么定",
        "就这么定了",
        "确认替换",
        "yes",
        "confirm",
        "approved",
    }:
        return True
    candidate = view["candidate"]
    fit_ids, origin_runs = candidate_sources(view)
    names = {candidate["run"], candidate["purpose"], *candidate["files"], *fit_ids, *origin_runs}
    english = re.fullmatch(
        r"(?:yes[, ]+)?(?:please )?(?:adopt|approve|confirm|use|make) "
        r"(?:this|this version|these results|this result|the reviewed result)"
        r"(?: (?:as |the |as the )?(?:final|formal|official)(?: results?)?)?",
        words,
    )
    if english:
        return focused or re.search(r"\b(?:adopt|approve|confirm|official|formal|final)\b", words) is not None
    if len(words) > 600:
        return False

    def norm(value):
        return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value).casefold())

    compact = norm(words)
    for group in (fit_ids, origin_runs - {candidate["run"]}, candidate["files"]):
        mentioned = [name for name in group if norm(name) in compact]
        if mentioned and len(mentioned) != len(group):
            return False
    if len(candidate["files"]) > 1 and re.search(r"这(?:张|个)(?:表|图)|主表|这份表", compact):
        return False
    known = "|".join(re.escape(norm(name)) for name in sorted(names, key=len, reverse=True) if name)
    descriptor = (
        rf"(?:{known}|这(?:一|个|份|版|次|组|张|套)?|上面(?:的)?|刚才(?:的)?|该|眼前的|当前"
        r"|一版|版本|版|的|表格|表|图|主表|分析|结果|估计|候选|[/·])"
    )
    target = rf"(?:{descriptor}){{1,16}}"
    result = (
        rf"(?:{re.escape(norm(candidate['purpose']))}的?)?(?:论文的?)?"
        r"(?:(?:最终|正式|定稿)(?:版|版本|结果|分析结果|主结果|主表)?|论文(?:主分析)?结果|定稿)"
    )
    lead = r"(?:(?:好的?|可以|是的|同意|我同意|确认)[,，])?(?:我(?:们)?(?:确认|决定|同意)?|请|那就|就)?"
    action = r"(?:定为|定成|确定为|作为|用作|设(?:定)?为|列为|当(?:作|成)?|采用为|是)"
    adopt = r"(?:明确|正式|确认|同意)?(?:采纳|采用)"
    clauses = [
        rf"(?:把|将)?{target}(?:就)?{action}{result}(?:使用)?",
        rf"{adopt}{target}(?:{action}{result})?",
        rf"(?:使用|用){target}{action}{result}",
        rf"(?:按|用){target}(?:来)?定稿",
        rf"{target}(?:就)?定稿",
        rf"{result}(?:就)?用{target}",
        r"(?:正式|确认|同意)采纳",
        r"定为(?:最终|正式)结果",
    ]
    if focused:
        clauses.extend(
            [rf"(?:使用|用){target}", rf"以{target}为准", rf"{target}(?:就)?定了"]
        )
    previous = view.get("previous")
    replace = rf"(?:[,，]?(?:正式)?替换{re.escape(norm(previous['run']))})?" if previous else ""
    return bool(re.fullmatch(lead + "(?:" + "|".join(clauses) + ")" + replace + "(?:吧|了)?", compact))


def authority(root, token, view, supplied=None):
    reference_id = reference(root, token)
    offer, raw, thread, turn, message, references, discussion = host_reply()
    words = request_text(raw)
    if references != {reference_id} or (discussion and competing_subject(view, discussion)):
        raise FreezeError("The user's reply does not identify this exact reviewed candidate in Codex")
    ending = offer.rstrip()
    focused = (
        reference_id in offer
        and ending.endswith((QUESTION, QUESTION + " " + reference_id))
        and not re.search(r"[?？]", ending.rsplit(QUESTION, 1)[0])
    )
    if supplied is not None and supplied != words:
        raise FreezeError("The supplied instruction differs from the human's latest Codex message")
    if not affirmative(words, view, focused):
        raise FreezeError("The user's latest Codex message does not explicitly adopt this candidate")
    return {
        "source": "conversation",
        "instruction": words,
        "thread_id": thread,
        "turn_id": turn,
        "message_id": message,
        "review_reference": reference_id,
    }


def competing_subject(view, discussion):
    """An explanation that introduces another result needs a fresh, unambiguous proposal."""
    candidate = view["candidate"]
    fits, origins = candidate_sources(view)
    names = {candidate["run"], *candidate["files"], *fits, *origins}
    known = {re.sub(r"\s+", "", n.casefold()) for n in names}
    for text in discussion:
        if re.search(
            r"改为|换成|另一(?:份|张|组|个)|下一个候选|另一个项目|different candidate|another project",
            text,
            re.I,
        ):
            return True
        mentions = re.findall(
            r"(?<![a-zA-Z0-9_-])(?:(?i:run|fit)[_-]?\d+[a-zA-Z0-9_.-]*|(?:Run|Fit)\s+[a-zA-Z0-9_.-]+)"
            r"|(?:figures|tables)/[\w./-]+\.[a-zA-Z0-9]+",
            text,
        )
        for name in mentions:
            label = name.rstrip(".").casefold()
            if re.sub(r"\s+", "", label) not in known and label.split()[-1] not in known:
                return True
    return False
