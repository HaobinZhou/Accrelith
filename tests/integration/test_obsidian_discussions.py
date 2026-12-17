"""Opt-in desktop test, exercising the installed plugin with a disposable, uniquely named topic."""

import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest


def test_live_discussion(tmp_path):
    name = os.environ.get("COUNCIL_OBSIDIAN_TEST_VAULT")
    if not name:
        pytest.skip("Set COUNCIL_OBSIDIAN_TEST_VAULT to exercise the live desktop")

    def evaluate(code):
        proc = subprocess.run(
            ["obsidian", f"vault={name}", "eval", "code=" + code], check=True, timeout=45,
            capture_output=True, text=True,
        )
        assert proc.stdout.startswith("=> "), proc.stdout or proc.stderr
        return proc.stdout.removeprefix("=> ").strip()

    vault = Path(evaluate("app.vault.adapter.getBasePath()"))
    (tmp_path / "vault.local.json").write_text(json.dumps({"vault": str(vault)}))
    tag = "discussion-test-" + uuid.uuid4().hex
    helper = Path(__file__).resolve().parents[2] / "skills/accrelith/scripts/accrelith.py"
    params = [tag, str(helper), sys.executable, str(tmp_path)]
    script = r"""
    async function check(tag, helper, python, settings) {
        const {workspace, vault} = app, previous = workspace.activeLeaf;
        const title = "比较窗口-" + tag.slice(-8);
        const topic = tag + "/" + title;
        const folder = "Discussions/" + topic;
        const file = folder + "/讨论稿.md";
        const tab = workspace.getLeaf("tab");
        const existing = new Set(document.querySelectorAll(".modal"));
        const modal = () => [...document.querySelectorAll(".modal")].find(m => !existing.has(m));
        const view = () => tab.view.contentEl;
        const action = (el, name) => el?.querySelector('[data-council-action="' + name + '"]');
        const press = (el, name) => {
            const b = action(el, name);
            if (!b || b.disabled) throw Error("unavailable action: " + name);
            b.click();
        };
        const input = (field, text) => {
            const el = modal().querySelector('[data-council-field="' + field + '"]');
            el.value = text;
            el.dispatchEvent(new Event("input", {bubbles:true}));
        };
        const wait = async (fn, label) => {
            for (let i=0; i<100; i++) {
                const value = fn();
                if (value) return value;
                await new Promise(resolve => setTimeout(resolve, 50));
            }
            throw Error("Missing " + label + " in " + tab.view.getViewType());
        };
        const exec = require("util").promisify(require("child_process").execFile);
        const cli = async (op, ...args) => JSON.parse((await exec(python,
            [helper, "discussion", op, topic, ...args],
            {env:{...process.env, ACCRELITH_STANDARDS_DIR:settings}})).stdout);
        const mark = ".council-comment-anchor";
        const status = () => [...view().querySelectorAll('[data-council-action=read-section]')]
            .map(b => b.getAttribute("aria-pressed")).join(",");
        const first = "## 选择\n\n先读**原句**。\n\n## 后续\n\n另一个问题。";
        const comment = () => view().querySelector(".council-protocol-comment");
        try {
            if (vault.getAbstractFileByPath("Discussions/" + tag)) throw Error("Fixture already exists");
            workspace.setActiveLeaf(tab, {focus:true});
            app.commands.executeCommandById("council-standards:discussions");
            await wait(() => action(view(), "new-discussion"), "discussion board");
            press(view(), "new-discussion");
            await wait(modal, "new draft form");
            input("project", tag); input("topic", title); input("body", first);
            press(modal(), "save-discussion");
            await wait(() => status() === "false,false" && tab.view.annotations, "two unread sections");
            if (action(view(), "section-history") || action(view(), "deleted-sections"))
                throw Error("Protocol history leaked into discussion");
            for (const b of view().querySelectorAll('[data-council-action=read-section]')) b.click();
            if (status() !== "true,true") throw Error("read state not recorded");
            const range = document.createRange();
            range.selectNodeContents(view().querySelector("article p"));
            document.getSelection().removeAllRanges();
            document.getSelection().addRange(range);
            press(view(), "add-comment");
            await wait(() => action(modal(), "save-comment"), "comment form");
            input("comment", "这句能解释一下吗？");
            press(modal(), "save-comment");
            await wait(() => comment() && view().querySelector(mark), "anchored comment");
            const draft = await cli("read");
            if (draft.comments.length !== 1 || draft.comments[0].quote !== "先读原句。")
                throw Error("CLI missing quoted comment");
            const root = draft.comments[0];
            const answer = await cli("reply", root.id, "--text", "解释如下。");
            const turn = id => view().querySelector('[data-comment-id="' + id + '"]');
            await wait(() => turn(answer.id)?.parentElement === comment(), "CLI answer on original turn");
            press(view(), "edit-discussion");
            await wait(modal, "edit form");
            input("body", first.replace("先读", "这里先读"));
            press(modal(), "save-discussion");
            await wait(() => status() === "false,true" && action(comment(), "locate-comment"), "moved quote");
            if (!comment().textContent.includes("此前的讨论稿") || !turn(answer.id))
                throw Error("Earlier answer missing after edit");
            const live = await cli("read");
            const source = require("path").join(settings, "draft.md");
            require("fs").writeFileSync(source, first.replace("先读**原句**。", "先读原句。先读原句。"));
            await cli("update", "--input", source, "--previous", live.sha256);
            await wait(() => comment()?.textContent.includes("无法唯一定位") && !view().querySelector(mark),
                "ambiguous quote kept off body");
            press(turn(answer.id), "reply-comment");
            await wait(modal, "follow-up form");
            input("comment", "继续追问。");
            press(modal(), "save-comment");
            await wait(() => turn(answer.id)?.querySelector("[data-comment-id]"), "follow-up");
            const follow = (await cli("comments")).find(n => n.reply_to === answer.id);
            if (follow?.content_sha256 !== draft.sha256 || follow?.quote !== root.quote)
                throw Error("Follow-up did not inherit original anchor");
            press(view(), "discussions");
            const row = await wait(() => [...view().querySelectorAll(".council-discussion-row")]
                .find(row => row.textContent.includes(tag)), "board lists topic");
            if (!row.textContent.includes("3 条留言")) throw Error("Wrong message count");
            press(row, "open-discussion");
            await wait(() => status() === "false,true" && turn(follow.id), "reopened discussion");
            press(view(), "discard-discussion");
            await wait(modal, "discard confirmation");
            press(modal(), "cancel-discard");
            if (!vault.getAbstractFileByPath(file)) throw Error("Cancel discarded topic");
            press(view(), "discard-discussion");
            await wait(modal, "discard confirmation");
            press(modal(), "confirm-discard");
            await wait(() => !vault.getAbstractFileByPath(folder) && !modal(), "move topic to trash");
            return {title, id:root.council_discussion};
        } finally {
            for (const actionName of ["cancel-discussion", "cancel-comment", "cancel-discard"])
                action(modal(),actionName)?.click();
            if (tab.parent) tab.detach();
            if (previous?.parent) workspace.setActiveLeaf(previous, {focus:true});
            const owned = vault.getAbstractFileByPath(folder);
            if (owned) await vault.delete(owned, true);
            const project = vault.getAbstractFileByPath("Discussions/" + tag);
            if (project && project.children.length === 0) await vault.delete(project, true);
        }
    }
    """
    result = json.loads(evaluate(f"({script.strip()})(...{json.dumps(params)}).then(JSON.stringify)"))
    copies = (vault / ".trash").rglob("讨论稿.md")
    [copy] = [p for p in copies if result["title"] in p.parent.name and result["id"] in p.read_text("utf-8")]
    assert result["title"] in copy.parent.name
    messages = list((copy.parent / "评论").glob("*.md"))
    assert len(messages) == 3 and all(result["id"] in msg.read_text(encoding="utf-8") for msg in messages)
    for path in [copy, *messages]:
        path.unlink()
    (copy.parent / "评论").rmdir()
    copy.parent.rmdir()
