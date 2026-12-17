"""Exercise the desktop file-opening route, comment anchoring and revision changes."""

import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest


def test_protocol_is_read_only_and_comments_follow_the_quoted_edition(tmp_path):
    vault_name = os.environ.get("COUNCIL_OBSIDIAN_TEST_VAULT")
    if not vault_name:
        pytest.skip("Set COUNCIL_OBSIDIAN_TEST_VAULT to exercise the live desktop")
    script = r"""
    async function check(id, python, helper, settings) {
        const {vault, workspace} = app;
        const folder = "Protocols/桌面验收-" + id;
        const comments = "Protocols/维护资料/评论/" + id;
        const history = "Protocols/维护资料/历史版本/" + id;
        const previous = workspace.activeLeaf;
        const leaf = workspace.getLeaf("tab");
        const openModals = new Set(document.querySelectorAll(".modal"));
        const fixtureModal = selector =>
            [...document.querySelectorAll(selector)].find(modal => !openModals.has(modal));
        const removedSection = "\n## 退出标准\n\n停止研究随访。\n";
        const source = "---\ncouncil_protocol: " + id + "\nprotocol_edition: 第一稿\n---\n\n" +
            "# 示例方案\n\n## 研究对象\n\n各*观察月*分别入组。\n\n- [ ] 清单示例\n" +
            "\n**补充说明**采用旧方法。[^basis]\n" +
            "\n观察频率保持不变。\n\n按月复查。[^retired]\n\n记录单位相同。\n\n模型按月估计。\n" +
            "\n| 方案 | 次数 |\n| --- | --- |\n| 甲组 | 12 |\n| 乙组 | 24 |\n" +
            "\n## 数据来源\n\n数据平台自行维护。\n\n重复定位。重复**定位**。\n" +
            '\n~~~mermaid\nflowchart TD\nA["核查原文<br/>保留出处"] --> B["完成"]\n~~~\n' + removedSection +
            "\n## 文献\n\n[^basis]: 第一稿出处。[文章](https://example.org/old)\n[^retired]: 旧版来源。\n";
        const selected = "各观察月分别入组。";
        const click = (root, action) => {
            const button = root?.querySelector('[data-council-action="' + action + '"]');
            if (!button) throw Error("Missing action: " + action);
            button.click();
        };
        const closeHistory = () => {
            const modal = fixtureModal(".council-section-modal");
            const close = modal?.querySelector(".modal-header-button:has(.lucide-x), .modal-close-button");
            if (!close) throw Error("Missing history close button: " + modal?.outerHTML.slice(0, 650));
            close.click();
        };
        const wait = async (read, label) => {
            const end = Date.now() + 7000;
            do {
                const value = read();
                if (value) return value;
                await new Promise(resolve => setTimeout(resolve, 50));
            } while (Date.now() < end);
            throw Error("Missing on desktop: " + label + " (" + leaf.view.getViewType() + ")");
        };
        const sidebar = () => leaf.view.contentEl.querySelector(".council-comment-sidebar");
        const editor = () => sidebar()?.querySelector(".council-side-editor");
        const shows = (view, n) => view.sidebar?.toggle.textContent === "评论（" + n + "）";
        const marker = ".council-comment-anchor";
        const findKey = () => document.activeElement.dispatchEvent(new KeyboardEvent("keydown", {
            key:"f", code:"KeyF", keyCode:70, which:70, bubbles:true, cancelable:true,
            metaKey:process.platform === "darwin", ctrlKey:process.platform !== "darwin"
        }));
        const typeSearch = (input, text) => {
            input.value = text;
            input.dispatchEvent(new Event("input", {bubbles:true}));
        };
        const currentHit = () => [...(CSS.highlights.get("accrelith-current") || [])]
            .find(r => leaf.view.contentEl.contains(r.startContainer) ||
                fixtureModal(".council-editions,.council-section-modal")?.contains(r.startContainer));
        const activeId = () =>
            sidebar().querySelector(".council-protocol-comment.is-current")?.dataset.commentId;
        let file, snapshot, historyLeaf;
        try {
            if (!vault.getAbstractFileByPath("Protocols")) await vault.createFolder("Protocols");
            await vault.createFolder(folder);
            file = await vault.create(folder + "/阅读与评论.md", source);
            workspace.setActiveLeaf(leaf, {focus:true});
            await leaf.openFile(file);
            const article = await wait(() => leaf.view.contentEl.querySelector("article p"),
                "opening a note from the vault");
            const openType = leaf.view.getViewType();
            await wait(() => shows(leaf.view, 0), "Protocol sidebar");
            const {layout, reader} = leaf.view.sidebar;
            const host = leaf.view.contentEl;
            const savedWidth = host.style.width;
            host.style.width = "2048px";
            if (host.clientWidth >= 2000 && (layout.clientWidth < 1800 ||
                host.querySelector("article").clientWidth < 1250 || sidebar().clientWidth > 490))
                throw Error("Wide panes should allocate extra space to the text");
            host.style.width = savedWidth;
            const unwanted = ".council-protocol-comments,.council-thread-popup," +
                "[data-council-action=next-unread]," +
                "[data-council-action=edit-discussion],[data-council-action=discard-discussion]";
            if (!sidebar() || leaf.view.contentEl.querySelector(unwanted))
                throw Error("Expected only the shared comment UI and Protocol controls");
            if (layout.clientWidth >= 770 && (sidebar().hidden ||
                sidebar().getBoundingClientRect().left < reader.getBoundingClientRect().right))
                throw Error("The margin must sit to the right of the text");
            const noEditor = !leaf.view.contentEl.querySelector(".cm-editor,[contenteditable=true]");
            const checkBox = leaf.view.contentEl.querySelector("article input[type=checkbox]");
            const locked = !checkBox || checkBox.disabled;
            const selectedRange = document.createRange();
            const selection = document.getSelection();
            const label = await wait(() => [...leaf.view.contentEl.querySelectorAll(".mermaid svg text")]
                .find(el => el.textContent.includes("核查原文")), "multiline Mermaid label");
            const chars = label.getNumberOfChars();
            const width = label.getComputedTextLength();
            selectedRange.selectNodeContents(label);
            selection.removeAllRanges();
            selection.addRange(selectedRange);
            const {annotations, annotationTools, tableTools} = leaf.view;
            const anchor = annotationTools.selectedPassage(annotations.article, tableTools.originalRows);
            if (anchor.quote?.replace(/\s/g, "") !== "核查原文保留出处" || !chars || !width)
                throw Error("Mermaid label was not selectable");
            click(leaf.view.contentEl, "add-comment");
            const diagram = editor().querySelector("textarea");
            diagram.value = "核对图中文字";
            diagram.dispatchEvent(new Event("input", {bubbles:true}));
            click(editor(), "save-comment");
            await wait(() => shows(leaf.view, 1) && label.querySelector(marker), "diagram annotation");
            const diagramNote = vault.getAbstractFileByPath(comments).children[0];
            selection.removeAllRanges();
            const checkLabel = marked => {
                if (!!label.querySelector(marker) !== marked || label.getNumberOfChars() !== chars ||
                    Math.abs(label.getComputedTextLength() - width) > 0.1)
                    throw Error("Adding, refreshing or clearing a comment changed the rendered Mermaid text");
            };
            checkLabel(true);
            await leaf.view.loadComments();
            checkLabel(true);
            click(sidebar(), "close-comments");
            label.querySelector(marker).dispatchEvent(new MouseEvent("click", {bubbles:true}));
            if (sidebar().hidden || activeId() !== diagramNote.basename)
                throw Error("Clicking a diagram label must open its comment in the sidebar");
            await vault.delete(diagramNote);
            await wait(() => shows(leaf.view, 0), "removing the diagram comment");
            checkLabel(false);
            selectedRange.selectNodeContents(article);
            selection.removeAllRanges();
            selection.addRange(selectedRange);
            click(leaf.view.contentEl, "add-comment");
            const input = await wait(() => editor()?.querySelector('[data-council-field=comment]'),
                "comment form");
            if (!editor().querySelector(".council-editor-edition")?.textContent.includes("第一稿"))
                throw Error("The comment editor must identify the edition being reviewed");
            const quote = editor().querySelector("blockquote")?.textContent;
            const section = editor().querySelector('[data-council-field=section]').value;
            input.value = "这一条需要说明。";
            input.dispatchEvent(new Event("input", {bubbles:true}));
            click(editor(), "save-comment");
            await wait(() => leaf.view.contentEl.querySelector(".council-protocol-comment"), "saved comment");
            const unchanged = await vault.read(file) === source;
            const folderEntry = vault.getAbstractFileByPath(comments);
            const firstComment = folderEntry.children[0];
            const stored = await vault.read(firstComment);
            // A pre-thread comment on exactly the same passage as the new comment.
            const legacy = stored.replace(/^(author|quote_start):.*\n/gm, "");
            await vault.create(comments + "/legacy-target.md", legacy);
            const execFile = require("util").promisify(require("child_process").execFile);
            const machineReply = async (parent, text) => {
                const args = [helper, "protocol", "reply", id, parent, "--text", text];
                const {stdout} = await execFile(python, args,
                    {env:{...process.env, ACCRELITH_STANDARDS_DIR:settings}});
                return JSON.parse(stdout).id;
            };
            const answer = await machineReply("legacy-target", "第一条机器答复。");
            let discussionLeaf = leaf;
            const findTurn = id =>
                discussionLeaf.view.commentList?.querySelector('[data-comment-id="' + id + '"]');
            const turn = await wait(() => findTurn(answer), "agent reply arriving in the open desktop");
            if (turn.parentElement !== findTurn("legacy-target") ||
                !turn.querySelector(".council-comment-author").textContent.includes("Codex"))
                throw Error("The answer must be attributed to Codex under the exact legacy comment");
            const parts = [...article.querySelectorAll(marker)];
            if (parts.map(p => p.textContent).join("") !== selected ||
                !getComputedStyle(parts[0]).textDecorationLine.includes("underline") ||
                !article.querySelector("em"))
                throw Error("The underline must cover the selected formatted passage");
            parts[0].dispatchEvent(new MouseEvent("mouseenter"));
            if (!findTurn(firstComment.basename).classList.contains("is-linked") ||
                !findTurn("legacy-target").classList.contains("is-linked"))
                throw Error("Both conversations on the same text must be available");
            parts[0].dispatchEvent(new MouseEvent("mouseleave"));
            click(findTurn(answer), "reply-comment");
            const followUp = await wait(() => editor()?.querySelector('[data-council-field=comment]'),
                "reply form");
            if (editor().querySelector("blockquote").textContent !== "第一条机器答复。")
                throw Error("Wrong parent");
            followUp.value = "继续追问。";
            followUp.dispatchEvent(new Event("input", {bubbles:true}));
            click(editor(), "save-comment");
            const directReply = ":scope > .council-protocol-reply";
            const question = await wait(() => findTurn(answer)?.querySelector(directReply),
                "researcher's follow-up");
            const questionId = question.dataset.commentId;
            const last = await machineReply(questionId, "第二条机器答复。");
            const intact = () => findTurn(last)?.parentElement === findTurn(questionId) &&
                findTurn(questionId)?.parentElement === findTurn(answer) &&
                findTurn(answer)?.parentElement === findTurn("legacy-target") &&
                !!findTurn(last) &&
                discussionLeaf.view.commentList?.querySelectorAll(".council-protocol-comment").length === 2;
            await wait(intact, "four-turn conversation on the correct root");
            selection.removeAllRanges();
            findKey();
            const find = leaf.view.find;
            if (find.bar.hidden || document.activeElement !== find.input)
                throw Error("Mod-F did not focus the review find bar");
            typeSearch(find.input, "观察月分别");
            if (find.count.textContent !== "1 / 1" || currentHit()?.toString() !== "观察月分别")
                throw Error("The range must cross Markdown and comment anchors");
            typeSearch(find.input, "重复定位");
            const firstMatch = currentHit();
            find.input.dispatchEvent(new KeyboardEvent("keydown", {key:"Enter", bubbles:true}));
            if (find.count.textContent !== "2 / 2" || currentHit() === firstMatch)
                throw Error("Enter must advance to the next match");
            find.input.dispatchEvent(new KeyboardEvent("keydown", {key:"Enter",shiftKey:true,bubbles:true}));
            if (currentHit() !== firstMatch) throw Error("Shift-Enter must return to the preceding match");
            const scope = find.bar.querySelector("select");
            scope.value = "comments";
            scope.dispatchEvent(new Event("change"));
            typeSearch(find.input, "第二条机器答复");
            if (!findTurn(last).contains(currentHit()?.startContainer))
                throw Error("Can't find nested replies in sidebar");
            find.input.dispatchEvent(new KeyboardEvent("keydown", {key:"Escape", bubbles:true}));
            if (!find.bar.hidden || currentHit() || !intact() || !article.querySelector(marker))
                throw Error("Closing search must leave comments intact");
            click(sidebar(), "close-comments");
            article.querySelector(marker).click();
            const firstActive = activeId();
            article.querySelector(marker).click();
            const targets = new Set([firstActive, activeId()]);
            if (sidebar().hidden || !targets.has(firstComment.basename) || !targets.has("legacy-target") ||
                !findTurn("legacy-target").contains(findTurn(last)))
                throw Error("Clicking the same quote must cycle through both conversations and keep replies");
            click(findTurn("legacy-target"), "locate-comment");
            if (!article.querySelector(marker + ".is-current") || activeId() !== "legacy-target")
                throw Error("The card must highlight the original passage");
            const hash = stored.match(/^content_sha256: ["']?([a-f0-9]{64})/m)[1];
            if (!vault.getAbstractFileByPath("Protocols/维护资料/历史版本"))
                await vault.createFolder("Protocols/维护资料/历史版本");
            await vault.createFolder(history);
            snapshot = await vault.create(history + "/" + hash + ".md", source);
            await leaf.openFile(folderEntry.children[0]);
            const normal = await wait(() => leaf.view.getViewType() === "markdown", "ordinary Markdown");
            findKey();
            if (leaf.view.contentEl.querySelector(".council-find"))
                throw Error("An ordinary note should keep its native find behavior");
            await leaf.openFile(file);
            await wait(() => leaf.view.contentEl.querySelector(".council-protocol-comment"),
                "comment after reopen");
            await wait(intact, "thread after reopen");
            click(leaf.view.contentEl.querySelector(".council-section-heading"), "comment-section");
            const pending = editor().querySelector("textarea");
            pending.value = "写到一半收到新版本。";
            pending.dispatchEvent(new Event("input", {bubbles:true}));
            const earlierFiles = new Set(folderEntry.children);
            await vault.modify(file, source.replace("第一稿", "第二稿").replace("旧方法", "新方法")
                .replace("第一稿出处", "第二稿出处").replace("example.org/old", "example.org/new")
                .replace("按月复查。[^retired]", "按月复查。")
                .replace("模型按月估计。", "模型按月估计。[^fresh]")
                .replace("[^retired]: 旧版来源。", "[^fresh]: 新版来源。")
                .replace("| 乙组 | 24 |", "| 乙组 | 36 |\n| 丙组 | 48 |")
                .replace("各*观察月*分别入组。", "更新研究对象。").replace(removedSection, ""));
            await wait(() => shows(leaf.view, 0) && !leaf.view.contentEl.querySelector(marker),
                "old comments and marks hidden in revised edition");
            const warning = editor().querySelector(".council-editor-edition.is-earlier")?.textContent;
            if (!warning?.includes("第一稿") || editor().querySelector("textarea")?.value !== pending.value)
                throw Error("A new edition must preserve the draft and show its original edition");
            click(editor(), "save-comment");
            const late = await wait(() => !editor().querySelector("textarea") &&
                folderEntry.children.find(file => !earlierFiles.has(file)), "comment saved after revision");
            const lateText = await vault.read(late);
            await leaf.view.loadComments();
            if (!lateText.includes(hash) || !lateText.includes("第一稿") || !lateText.includes("研究对象") ||
                !lateText.includes(pending.value) || !shows(leaf.view, 0))
                throw Error("Saving a pending comment must not attach it to the newer text");
            await vault.delete(late);
            await leaf.view.loadComments();
            const repeated = [...leaf.view.contentEl.querySelectorAll("article p")]
                .find(p => p.textContent === "重复定位。重复定位。");
            const second = document.createRange();
            second.setStart(repeated.firstChild, "重复定位。".length);
            second.setEndAfter(repeated.lastChild);
            selection.removeAllRanges();
            selection.addRange(second);
            click(leaf.view.contentEl, "add-comment");
            const newInput = await wait(() => editor()?.querySelector('[data-council-field=comment]'),
                "second comment form");
            newInput.value = "第二处的新版评论";
            newInput.dispatchEvent(new Event("input", {bubbles:true}));
            click(editor(), "save-comment");
            await wait(() => shows(leaf.view, 1) && repeated.querySelector(marker),
                "new edition mark");
            if (repeated.firstChild.textContent !== "重复定位。" ||
                [...repeated.querySelectorAll(marker)].map(el => el.textContent).join("") !== "重复定位。")
                throw Error("The second identical phrase must be marked, including its formatted text");
            const currentId = leaf.view.commentList.querySelector("[data-comment-id]").dataset.commentId;
            const currentFile = vault.getAbstractFileByPath(comments + "/" + currentId + ".md");
            const currentRaw = await vault.read(currentFile);
            const withQuote = (text, quote) => text.replace(/^quote:.*$/m, "quote: '" + quote + "'");
            const sectionNote = withQuote(currentRaw, "").replace(/^quote_start:.*\n/m, "");
            const extras = [];
            for (const [name, raw] of [
                ["overlap", withQuote(currentRaw, "重复")],
                ["section", sectionNote],
                ["whole", sectionNote.replace("section: 数据来源", "section: 整篇方案")],
                ["other-hash", currentRaw.replace(leaf.view.reviewed.hash, "0".repeat(64))],
            ]) extras.push(await vault.create(comments + "/" + name + ".md", raw));
            await wait(() => shows(leaf.view, 4) && leaf.view.contentEl.querySelector("h2 " + marker),
                "section, whole-document and same-label edition filtering");
            if (leaf.view.contentEl.querySelector("h2 " + marker).textContent !== "数据来源" ||
                leaf.view.contentEl.querySelector("h1 " + marker)) throw Error("Incorrect section underline");
            selection.removeAllRanges();
            repeated.querySelector(marker).click();
            const shared = new Set([activeId()]);
            repeated.querySelector(marker).click();
            shared.add(activeId());
            if (!shared.has(currentId) || !shared.has("overlap") || findTurn("other-hash"))
                throw Error("Incorrect overlapping threads");
            if (!findTurn("whole").hidden || leaf.view.sidebar.other.hidden)
                throw Error("The margin must offer a separate link for whole-document comments");
            click(sidebar(), "other-comments");
            if (findTurn("whole").hidden || activeId() !== "whole" || leaf.view.sidebar.mode.value !== "list")
                throw Error("The complete list must reveal whole-document comments");
            for (const extra of extras) await vault.delete(extra);
            await wait(() => shows(leaf.view, 1) && !leaf.view.contentEl.querySelector("h2 " + marker),
                "removing temporary section and overlap annotations");
            const sectionRow = [...leaf.view.contentEl.querySelectorAll(".council-section-heading")]
                .find(row => row.querySelector("h2")?.textContent === "研究对象");
            click(sectionRow, "section-history");
            const changes = await wait(() => {
                const modal = fixtureModal(".council-section-modal");
                return modal?.innerText.includes("更新研究对象。") && modal;
            }, "opening changes for a single chapter");
            const chapterOnly = changes.innerText;
            const groups = changes.querySelectorAll(".council-section-change");
            const bounds = element => element.getBoundingClientRect();
            const pair = groups[0];
            const gapInside = bounds(pair.querySelector(".council-change-after")).top -
                bounds(pair.querySelector(".council-change-before")).bottom;
            const gapBetween = bounds(groups[1]).top - bounds(pair).bottom;
            const markup = ".council-revision-removed,.council-revision-added";
            const markedWords = side => side.querySelectorAll(markup);
            const removedRef = await wait(() => changes.querySelector("button[data-footref=retired] del"),
                "a struck-through removed footnote");
            const addedRef = await wait(() => changes.querySelector("button[data-footref=fresh] mark"),
                "a highlighted added footnote");
            const onlyReferenceChanged = [removedRef, addedRef].every(ref =>
                markedWords(ref.closest(".council-section-change")).length === 1);
            const oldTable = changes.querySelector(".council-change-before table");
            const newTable = changes.querySelector(".council-change-after table");
            const tableWords = (table, tag) => [...table.querySelectorAll(tag)].map(el => el.textContent);
            const oldCells = tableWords(oldTable, "tbody del"), newCells = tableWords(newTable, "tbody mark");
            const cleanHeaders = [oldTable, newTable].every(table => !markedWords(table.tHead).length);
            const cleanStrong = [...changes.querySelectorAll("strong")].every(s => !markedWords(s).length);
            const oldMethod = changes.querySelector(".council-change-before strong")?.parentElement;
            const newMethod = changes.querySelector(".council-change-after strong")?.parentElement;
            const wordPair = [oldMethod.querySelector("del")?.textContent,
                newMethod.querySelector("mark")?.textContent];
            const decoration = getComputedStyle(removedRef).textDecorationLine;
            const highlight = getComputedStyle(addedRef).backgroundColor;
            addedRef.click();
            const clickedMark = !addedRef.closest(".council-change-after").querySelector(".footnotes").hidden;
            addedRef.click();
            const checkedReferences = [];
            for (const side of ["before", "after"]) {
                const part = await wait(() => [...changes.querySelectorAll(".council-change-" + side)]
                    .find(n => n.querySelector("[data-footref=basis]")), "native footnote on " + side);
                const ref = part.querySelector("button[data-footref=basis]");
                const list = part.querySelector("section.footnotes");
                if (!ref || !list.hidden) throw Error("Expected a collapsed Markdown footnote: " + side);
                ref.click();
                const entry = list.querySelector("li:not([hidden])");
                if (list.hidden || ref.getAttribute("aria-expanded") !== "true")
                    throw Error("Opening footnote did not reveal its definition");
                checkedReferences.push([part.querySelector("strong")?.textContent, entry.innerText,
                    entry.querySelector(".external-link")?.getAttribute("href")]);
                ref.click();
                if (!list.hidden) throw Error("Footnote did not collapse");
            }
            findKey();
            const inChapter = changes.querySelector("input[data-council-field=find]");
            if (document.activeElement !== inChapter) throw Error("Can't find within chapter history");
            typeSearch(inChapter, "旧方法");
            if (!currentHit()?.startContainer.parentElement.closest(".council-change-before"))
                throw Error("Missing old text in the open chapter");
            closeHistory();
            click(leaf.view.contentEl, "deleted-sections");
            const deletedAction = "[data-council-action=open-deleted-section]";
            const deletedButton = await wait(
                () => fixtureModal(".council-section-modal")?.querySelector(deletedAction),
                "listing deleted chapters");
            const removedLabel = deletedButton.textContent;
            deletedButton.click();
            const removedBody = await wait(() => {
                const body = fixtureModal(".council-section-modal")?.querySelector(".council-history-text");
                const text = body?.querySelector("del")?.innerText;
                return text?.includes("停止研究随访。") && text;
            }, "reading the text from the edition before deletion");
            closeHistory();
            click(leaf.view.contentEl, "find");
            typeSearch(leaf.view.find.input, "停止研究随访");
            if (leaf.view.find.results.length) throw Error("Deleted sentence present in current text");
            click(leaf.view.find.bar, "find-changes");
            const versions = await wait(() => fixtureModal(".council-editions:has(.council-edition-row)"),
                "open whole manuscript history");
            const versionRows = versions.querySelectorAll(".council-edition-row");
            if (versionRows.length !== 2 || !versionRows[0].textContent.includes("第二稿") ||
                !versionRows[1].textContent.includes("第一稿") ||
                currentHit()?.toString() !== "停止研究随访" ||
                !currentHit().startContainer.parentElement.closest(".council-edition-before"))
                throw Error("Search must find deleted text and show the revision it came from");
            const searchHistory = versions.querySelector("input[type=search]");
            typeSearch(searchHistory, "新方法");
            if (!currentHit()?.startContainer.parentElement.closest(".council-edition-after"))
                throw Error("Missing revised text");
            typeSearch(searchHistory, "数据平台自行维护");
            if (currentHit()) throw Error("Unchanged paragraphs must not count as revisions");
            typeSearch(searchHistory, "36");
            if (!currentHit()?.startContainer.parentElement.closest("td"))
                throw Error("The revised table cell must be searchable");
            click(versionRows[0], "edition-changes");
            click(versionRows[1], "open-edition");
            historyLeaf = await wait(() => workspace.getLeavesOfType("council-protocol-review")
                .find(l => l.view.file === snapshot), "opening an archived manuscript from the list");
            discussionLeaf = historyLeaf;
            await wait(intact, "original conversation in the archived edition");
            await wait(() => !fixtureModal(".council-editions"), "dismiss version browser after navigation");
            if (findTurn(currentId) || !shows(historyLeaf.view, 5) ||
                !historyLeaf.view.contentEl.querySelector(".council-comment-sidebar")?.contains(findTurn(last)))
                throw Error("The archive must show only its own messages");
            const original = historyLeaf.view.contentEl.querySelector("article p").textContent;
            click(historyLeaf.view.contentEl, "edition-history");
            const fromArchive = await wait(() => fixtureModal(".council-editions:has(.council-edition-row)"),
                "version list from an archive");
            const currentRow = fromArchive.querySelector(".council-edition-row");
            if (!currentRow.textContent.includes("最新版") || !currentRow.textContent.includes("第二稿"))
                throw Error("The archive must offer the current edition");
            click(currentRow, "open-edition");
            await wait(() => workspace.activeLeaf === leaf && !fixtureModal(".council-editions"),
                "return to open tab");
            click(leaf.view.contentEl, "find-close");
            workspace.setActiveLeaf(historyLeaf, {focus:true});
            const openDelete = async entry => {
                click(entry, "delete-comment");
                const selector = ".modal:has([data-council-action=confirm-delete-comment])";
                const confirm = await wait(() => fixtureModal(selector),
                    "comment deletion prompt");
                const preview = confirm.querySelector("blockquote").textContent;
                if (preview !== entry.querySelector("p.council-value").textContent)
                    throw Error("Deletion preview must identify the selected message");
                return confirm;
            };
            click(await openDelete(findTurn(answer)), "cancel-delete-comment");
            if (!intact() || !vault.getAbstractFileByPath(comments + "/" + answer + ".md"))
                throw Error("Cancelling deletion must preserve the conversation");
            click(await openDelete(findTurn(answer)), "confirm-delete-comment");
            const survivors = () => !findTurn(answer) && !!findTurn("legacy-target") &&
                findTurn(questionId)?.classList.contains("council-protocol-comment") &&
                findTurn(last)?.parentElement === findTurn(questionId);
            await wait(survivors, "descendants after deleting a reply");
            click(await openDelete(findTurn(firstComment.basename)), "confirm-delete-comment");
            await wait(() => shows(leaf.view, 1) && shows(historyLeaf.view, 3),
                "updated count on both editions");
            await historyLeaf.openFile(vault.getAbstractFileByPath(comments + "/legacy-target.md"));
            await historyLeaf.openFile(snapshot);
            await wait(() => survivors() && !findTurn(firstComment.basename) && shows(historyLeaf.view, 3),
                "deletion after reopening the protocol");
            if (vault.getAbstractFileByPath(comments + "/" + answer + ".md") ||
                vault.getAbstractFileByPath(comments + "/" + firstComment.name))
                throw Error("Deleted comment files are still active");
            return {openType, noEditor, locked, quote, section, unchanged, stored, normal, original,
                chapterOnly, removedLabel, removedBody, checkedReferences, gapInside, gapBetween,
                onlyReferenceChanged, wordPair, cleanStrong, cleanHeaders, oldCells, newCells,
                decoration, highlight, clickedMark, trashed:[firstComment.name, answer + ".md"]};
        } finally {
            fixtureModal(".council-editions")?.querySelector(".modal-close-button")?.click();
            fixtureModal(".modal:has([data-council-action=cancel-delete-comment])")
                ?.querySelector('[data-council-action=cancel-delete-comment]').click();
            if (fixtureModal(".council-section-modal")) closeHistory();
            if (historyLeaf && historyLeaf !== leaf) historyLeaf.detach();
            leaf.detach();
            if (previous) workspace.setActiveLeaf(previous, {focus:true});
            const createdComments = vault.getAbstractFileByPath(comments);
            if (createdComments) {
                for (const child of [...createdComments.children]) await vault.delete(child);
                if (!createdComments.children.length) await vault.delete(createdComments, true);
            }
            if (file && vault.getAbstractFileByPath(file.path)) await vault.delete(file);
            if (snapshot && vault.getAbstractFileByPath(snapshot.path)) await vault.delete(snapshot);
            const archived = vault.getAbstractFileByPath(history);
            if (archived && !archived.children.length) await vault.delete(archived, true);
            const fixture = vault.getAbstractFileByPath(folder);
            if (fixture && !fixture.children.length) await vault.delete(fixture, true);
        }
    }
    """
    fixture_id = "protocol-test-" + uuid.uuid4().hex
    location = subprocess.run(
        ["obsidian", f"vault={vault_name}", "eval", "code=app.vault.adapter.getBasePath()"],
        capture_output=True, text=True, check=True, timeout=15,
    )
    assert location.stdout.startswith("=> "), location.stdout or location.stderr
    vault_path = location.stdout.removeprefix("=> ").strip()
    (tmp_path / "vault.local.json").write_text(json.dumps({"vault": vault_path}), encoding="utf-8")
    helper = Path(__file__).resolve().parents[2] / "skills/accrelith/scripts/accrelith.py"
    params = [fixture_id, sys.executable, str(helper), str(tmp_path)]
    code = f"({script.strip()})(...{json.dumps(params)}).then(JSON.stringify)"
    result = subprocess.run(
        ["obsidian", f"vault={vault_name}", "eval", f"code={code}"],
        capture_output=True, text=True, check=True, timeout=50,
    )
    assert result.stdout.startswith("=> "), result.stdout or result.stderr
    outcome = json.loads(result.stdout.removeprefix("=> "))
    for name in outcome["trashed"]:
        [trashed] = (Path(vault_path) / ".trash").rglob(name)
        assert fixture_id in trashed.read_text(encoding="utf-8")
        trashed.unlink()
    assert outcome["openType"] == "council-protocol-review"
    assert outcome["noEditor"] and outcome["locked"] and outcome["unchanged"] and outcome["normal"]
    assert outcome["quote"] == "各观察月分别入组。" and outcome["section"] == "研究对象"
    assert "content_sha256:" in outcome["stored"] and "这一条需要说明。" in outcome["stored"]
    assert "quote_start:" in outcome["stored"]
    assert outcome["original"] == outcome["quote"]
    assert "第一稿 → 第二稿" in outcome["chapterOnly"]
    assert "各观察月分别入组。" in outcome["chapterOnly"] and "更新研究对象。" in outcome["chapterOnly"]
    assert "数据平台自行维护" not in outcome["chapterOnly"] and "退出标准" not in outcome["chapterOnly"]
    assert "[^basis]" not in outcome["chapterOnly"] and "**补充说明**" not in outcome["chapterOnly"]
    assert abs(outcome["gapInside"]) <= 1 and outcome["gapBetween"] >= 16
    assert outcome["onlyReferenceChanged"] and outcome["clickedMark"] and outcome["cleanStrong"]
    assert outcome["wordPair"] == ["旧", "新"] and outcome["cleanHeaders"]
    assert outcome["oldCells"] == ["24"] and outcome["newCells"] == ["36", "丙组", "48"]
    assert outcome["decoration"] == "line-through"
    assert outcome["highlight"] not in ["transparent", "rgba(0, 0, 0, 0)"]
    expected = [("第一稿", "old"), ("第二稿", "new")]
    for reference, (edition, href) in zip(outcome["checkedReferences"], expected, strict=True):
        assert reference[0] == "补充说明" and edition + "出处" in reference[1]
        assert reference[2] == "https://example.org/" + href
    assert outcome["removedLabel"] == "退出标准" and outcome["removedBody"] == "停止研究随访。"
