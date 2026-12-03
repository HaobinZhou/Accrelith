"""Exercise the desktop file-opening route, comment anchoring and revision changes."""

import json
import os
import subprocess
import uuid

import pytest


def test_protocol_is_read_only_and_comments_follow_the_quoted_edition():
    vault_name = os.environ.get("COUNCIL_OBSIDIAN_TEST_VAULT")
    if not vault_name:
        pytest.skip("Set COUNCIL_OBSIDIAN_TEST_VAULT to exercise the live desktop")
    script = r"""
    async function check(id) {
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
            "# 示例方案\n\n## 研究对象\n\n各观察月分别入组。\n\n- [ ] 清单示例\n" +
            "\n**补充说明**采用旧方法。[^basis]\n" +
            "\n观察频率保持不变。\n\n按月复查。[^retired]\n\n记录单位相同。\n\n模型按月估计。\n" +
            "\n| 方案 | 次数 |\n| --- | --- |\n| 甲组 | 12 |\n| 乙组 | 24 |\n" +
            "\n## 数据来源\n\n数据平台自行维护。\n" + removedSection +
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
        let file, snapshot, historyLeaf;
        try {
            if (!vault.getAbstractFileByPath("Protocols")) await vault.createFolder("Protocols");
            await vault.createFolder(folder);
            file = await vault.create(folder + "/阅读与评论.md", source);
            await leaf.openFile(file);
            const article = await wait(() => leaf.view.contentEl.querySelector("article p"),
                "opening a note from the vault");
            const openType = leaf.view.getViewType();
            const noEditor = !leaf.view.contentEl.querySelector(".cm-editor,[contenteditable=true]");
            const checkBox = leaf.view.contentEl.querySelector("article input[type=checkbox]");
            const locked = !checkBox || checkBox.disabled;
            const selectedRange = document.createRange();
            selectedRange.selectNodeContents(article);
            const selection = document.getSelection();
            selection.removeAllRanges();
            selection.addRange(selectedRange);
            click(leaf.view.contentEl, "add-comment");
            const input = await wait(() => document.querySelector('[data-council-field=comment]'),
                "comment form");
            const modal = input.closest(".modal");
            const quote = modal.querySelector("blockquote")?.textContent;
            const section = modal.querySelector('[data-council-field=section]').value;
            input.value = "这一条需要说明。";
            input.dispatchEvent(new Event("input", {bubbles:true}));
            click(modal, "save-comment");
            await wait(() => leaf.view.contentEl.querySelector(".council-protocol-comment"), "saved comment");
            const unchanged = await vault.read(file) === source;
            const folderEntry = vault.getAbstractFileByPath(comments);
            const stored = await vault.read(folderEntry.children[0]);
            const hash = stored.match(/^content_sha256: ["']?([a-f0-9]{64})/m)[1];
            if (!vault.getAbstractFileByPath("Protocols/维护资料/历史版本"))
                await vault.createFolder("Protocols/维护资料/历史版本");
            await vault.createFolder(history);
            snapshot = await vault.create(history + "/" + hash + ".md", source);
            await leaf.openFile(folderEntry.children[0]);
            const normal = await wait(() => leaf.view.getViewType() === "markdown", "ordinary Markdown");
            await leaf.openFile(file);
            await wait(() => leaf.view.contentEl.querySelector(".council-protocol-comment"),
                "comment after reopen");
            await vault.modify(file, source.replace("第一稿", "第二稿").replace("旧方法", "新方法")
                .replace("第一稿出处", "第二稿出处").replace("example.org/old", "example.org/new")
                .replace("按月复查。[^retired]", "按月复查。")
                .replace("模型按月估计。", "模型按月估计。[^fresh]")
                .replace("[^retired]: 旧版来源。", "[^fresh]: 新版来源。")
                .replace("| 乙组 | 24 |", "| 乙组 | 36 |\n| 丙组 | 48 |")
                .replace(selected, "更新研究对象。").replace(removedSection, ""));
            const old = await wait(() => {
                const entry = leaf.view.contentEl.querySelector(".council-protocol-comment");
                return entry?.textContent.includes("历史稿") && entry.textContent;
            }, "anchoring the comment to the old edition");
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
            click(leaf.view.contentEl, "read-earlier-protocol");
            historyLeaf = await wait(() => workspace.getLeavesOfType("council-protocol-review")
                .find(l => l.view.file === snapshot && l.view.contentEl.querySelector("article p")),
                "opening the reviewed historical edition");
            const original = historyLeaf.view.contentEl.querySelector("article p").textContent;
            return {openType, noEditor, locked, quote, section, unchanged, stored, normal, old, original,
                chapterOnly, removedLabel, removedBody, checkedReferences, gapInside, gapBetween,
                onlyReferenceChanged, wordPair, cleanStrong, cleanHeaders, oldCells, newCells,
                decoration, highlight, clickedMark};
        } finally {
            if (fixtureModal(".council-section-modal")) closeHistory();
            const modal = document.querySelector('[data-council-field=comment]')?.closest(".modal");
            modal?.querySelector('[data-council-action=cancel-comment]')?.click();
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
    code = f"({script.strip()})({json.dumps(fixture_id)}).then(JSON.stringify)"
    result = subprocess.run(
        ["obsidian", f"vault={vault_name}", "eval", f"code={code}"],
        capture_output=True, text=True, check=True, timeout=50,
    )
    assert result.stdout.startswith("=> "), result.stdout or result.stderr
    outcome = json.loads(result.stdout.removeprefix("=> "))
    assert outcome["openType"] == "council-protocol-review"
    assert outcome["noEditor"] and outcome["locked"] and outcome["unchanged"] and outcome["normal"]
    assert outcome["quote"] == "各观察月分别入组。" and outcome["section"] == "研究对象"
    assert "content_sha256:" in outcome["stored"] and "这一条需要说明。" in outcome["stored"]
    assert "历史稿 · 第一稿" in outcome["old"] and outcome["quote"] in outcome["old"]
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
