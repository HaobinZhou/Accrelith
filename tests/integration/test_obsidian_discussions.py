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
        const side = () => view().querySelector(".council-comment-sidebar");
        const editor = () => side()?.querySelector(".council-side-editor");
        const reader = () => view().querySelector(".council-discussion-reader");
        const action = (el, name) => el?.querySelector('[data-council-action="' + name + '"]');
        const press = (el, name) => {
            const b = action(el, name);
            if (!b || b.disabled) throw Error("unavailable action: " + name);
            b.click();
        };
        const input = (field, text) => {
            const el = (modal() || editor()).querySelector('[data-council-field="' + field + '"]');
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
        const findKey = () => document.activeElement.dispatchEvent(new KeyboardEvent("keydown", {
            key:"f", code:"KeyF", keyCode:70, which:70, bubbles:true, cancelable:true,
            metaKey:process.platform === "darwin", ctrlKey:process.platform !== "darwin"
        }));
        const status = () => [...view().querySelectorAll('[data-council-action=read-section]')]
            .map(b => b.getAttribute("aria-pressed")).join(",");
        const first = "## 选择\n\n先读**原句**。\n\n" + "逐段阅读。\n\n".repeat(80) +
            "## 后续\n\n另一个问题。\n\n" + "更多细节。\n\n".repeat(30);
        const comment = () => view().querySelector(".council-protocol-comment");
        try {
            if (vault.getAbstractFileByPath("Discussions/" + tag)) throw Error("Fixture already exists");
            workspace.setActiveLeaf(tab, {focus:true});
            app.commands.executeCommandById("council-standards:discussions");
            await wait(() => action(view(), "new-discussion"), "discussion board");
            findKey();
            if (document.activeElement !== view().querySelector("input[type=search]"))
                throw Error("Mod-F did not focus the discussion filter");
            press(view(), "new-discussion");
            await wait(modal, "new draft form");
            input("project", tag); input("topic", title); input("body", first);
            press(modal(), "save-discussion");
            await wait(() => status() === "false,false" && tab.view.annotations, "two unread sections");
            if (view().querySelector(".council-protocol-comments,.council-thread-popup") || !side())
                throw Error("Discussion still uses bottom comments or a popup");
            const layout = () => view().querySelector(".council-discussion-layout");
            const wide = layout().clientWidth >= 770;
            const left = side().getBoundingClientRect().left;
            if (wide && (side().hidden || left < reader().getBoundingClientRect().right))
                throw Error("Expected the margin to the right of the document");
            if (action(view(), "section-history") || action(view(), "deleted-sections") ||
                action(view(), "find-changes") || action(view(), "edition-history"))
                throw Error("Protocol history leaked into discussion");
            findKey();
            const find = tab.view.find;
            if (find.bar.hidden || find.input !== document.activeElement)
                throw Error("Missing discussion search");
            find.input.value = "先读原句";
            find.input.dispatchEvent(new Event("input", {bubbles:true}));
            if (find.count.textContent !== "1 / 1") throw Error("Can't match inline emphasis");
            press(view(), "find-close");
            for (const b of view().querySelectorAll('[data-council-action=read-section]')) b.click();
            if (status() !== "true,true") throw Error("read state not recorded");
            const range = document.createRange();
            range.selectNodeContents(view().querySelector("article p"));
            document.getSelection().removeAllRanges();
            document.getSelection().addRange(range);
            press(view(), "add-comment");
            await wait(() => action(editor(), "save-comment"), "sidebar comment form");
            if (modal() || side().hidden) throw Error("Composer must stay next to the draft");
            input("comment", "这句能解释一下吗？");
            press(editor(), "save-comment");
            await wait(() => comment() && view().querySelector(mark), "anchored comment");
            const draft = await cli("read");
            if (draft.comments.length !== 1 || draft.comments[0].quote !== "先读原句。")
                throw Error("CLI missing quoted comment");
            const root = draft.comments[0];
            const top = el => el.getBoundingClientRect().top;
            await wait(() => Math.abs(top(comment()) - top(view().querySelector(mark))) < 3, "aligned note");
            press(side(), "close-comments");
            if (!side().hidden) throw Error("Collapse failed");
            document.getSelection().removeAllRanges();
            view().querySelector(mark).click();
            if (side().hidden || !comment().classList.contains("is-current") ||
                !view().querySelector("strong " + mark + ".is-current"))
                throw Error("Selecting a passage must reveal its entire conversation");
            const copy = async (id, text, section, quote) => {
                const path = folder + "/评论/" + root.id + ".md";
                let raw = await vault.read(vault.getAbstractFileByPath(path));
                if (section) raw = raw.replace(root.quote, quote).replace("选择", section);
                return vault.create(folder + "/评论/" + id + ".md", raw.replace(root.text, text));
            };
            const duplicate = await copy("duplicate", "同一原文的第二条评论。");
            const turn = id => view().querySelector('[data-comment-id="' + id + '"]');
            await wait(() => turn("duplicate") && turn("duplicate").style.top, "second card");
            const cards = [...side().querySelectorAll(".council-protocol-comment")];
            cards.sort((a,b) => top(a)-top(b));
            if (cards[0].getBoundingClientRect().bottom > top(cards[1])) throw Error("Cards overlap");
            view().querySelector(mark).click();
            if (!turn("duplicate").classList.contains("is-current")) throw Error("Cannot cycle shared mark");
            await vault.delete(duplicate);
            await wait(() => !turn("duplicate"), "duplicate removed");
            const bulk = await Promise.all(Array.from({length:18}, (_,i) =>
                copy("dense-" + i, "第 " + i + " 个问题。" + "补充说明。".repeat(i))));
            bulk.push(await copy("later", "讨论文末。", "后续", "另一个问题。"));
            bulk.push(await copy("unmatched", "保留原文。", "选择", "这一句已经删掉。"));
            const scroll = side().querySelector(".council-comment-scroll");
            const mode = side().querySelector("select");
            const inMargin = el => top(el) >= top(scroll) - 1 &&
                top(el) < scroll.getBoundingClientRect().bottom;
            await wait(() => turn("unmatched")?.hidden && turn("later")?.style.top, "other messages link");
            const dense = [...side().querySelectorAll(".council-protocol-comment:not([hidden])")];
            dense.sort((a,b) => top(a)-top(b));
            if (dense.length !== 20 || dense.some((el,i) => i && dense[i-1].getBoundingClientRect().bottom >
                top(el))) throw Error("Crowded comments overlap");
            for (let i=0; i<14; i++) {
                press(side(), "next-thread");
                await Promise.resolve();
            }
            if (scroll.scrollTop < 1 || reader().scrollTop !== 0 ||
                !inMargin(side().querySelector(".is-current"))) throw Error("Could not read dense margin");
            scroll.dispatchEvent(new WheelEvent("wheel", {deltaY:60}));
            scroll.scrollTop += 60;
            const current = side().querySelector(".is-current").dataset.commentId;
            const oldTop = top(turn(current));
            await vault.modify(bulk[0], await vault.read(bulk[0]) + "\n\n" + "新增意见。".repeat(80));
            await wait(() => turn("dense-0")?.textContent.includes("新增意见"), "incoming message");
            if (Math.abs(top(turn(current)) - oldTop) > 2) throw Error("New comment moved reading position");
            const later = [...view().querySelectorAll(mark)].find(m => m.textContent === "另一个问题。");
            later.scrollIntoView({block:"center"});
            await wait(() => Math.abs(top(turn("later")) - top(later)) < 3,
                "far quote follows body scroll").catch(() => {
                throw Error("End position: " + JSON.stringify([top(turn("later")), top(later),
                    scroll.scrollTop, scroll.scrollHeight, scroll.clientHeight, reader().scrollTop]));
            });
            const before = reader().scrollTop;
            press(side(), "other-comments");
            if (mode.value !== "list" || turn("unmatched").hidden || !inMargin(turn("unmatched")) ||
                reader().scrollTop !== before) throw Error("Unmatched comments displaced body");
            press(turn(root.id), "locate-comment");
            await wait(() => reader().scrollTop < 100, "jump back to original text");
            if (side().hidden) press(view(), "read-comments");
            mode.value = "aligned";
            mode.dispatchEvent(new Event("change"));
            for (const item of bulk) await vault.delete(item);
            await wait(() => side().querySelectorAll(".council-protocol-comment").length === 1,
                "temporary stress comments removed");
            press(comment(), "reply-comment");
            input("comment", "还在输入");
            const answer = await cli("reply", root.id, "--text", "解释如下。");
            await wait(() => turn(answer.id)?.parentElement === comment(), "CLI answer on original turn");
            if (editor().querySelector("textarea").value !== "还在输入") throw Error("Lost unsent text");
            press(view(), "edit-discussion");
            await wait(modal, "edit form");
            input("body", first.replace("先读", "这里先读"));
            press(modal(), "save-discussion");
            await wait(() => status() === "false,true" && action(comment(), "locate-comment"), "moved quote");
            if (editor().querySelector("textarea").value !== "还在输入") throw Error("Lost text during edit");
            press(editor(), "cancel-comment");
            if (!comment().textContent.includes("此前的讨论稿") || !turn(answer.id))
                throw Error("Earlier answer missing after edit");
            reader().scrollTop = reader().scrollHeight;
            press(side(), "previous-thread");
            await wait(() => reader().scrollTop < 100, "card navigation scrolls to correct passage");
            layout().style.width = "520px";
            await wait(() => layout().classList.contains("is-narrow"), "compact drawer");
            press(side(), "close-comments");
            press(view(), "read-comments");
            if (side().hidden || getComputedStyle(side()).position !== "absolute")
                throw Error("Expected a right-side drawer in a narrow pane");
            layout().style.removeProperty("width");
            if (wide) await wait(() => !layout().classList.contains("is-narrow"), "restored margin");
            const live = await cli("read");
            const source = require("path").join(settings, "draft.md");
            require("fs").writeFileSync(source, first.replace("先读**原句**。", "先读原句。先读原句。"));
            await cli("update", "--input", source, "--previous", live.sha256);
            await wait(() => comment()?.textContent.includes("无法唯一定位") && !view().querySelector(mark),
                "ambiguous quote kept off body");
            press(turn(answer.id), "reply-comment");
            await wait(() => action(editor(), "save-comment"), "sidebar follow-up form");
            input("comment", "继续追问。");
            press(editor(), "save-comment");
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
