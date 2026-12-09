"""Exercise table controls and quoted cells in Obsidian's two Markdown reading routes."""

import json
import os
import subprocess
import uuid

import pytest


def test_sort_and_filter_rendered_tables():
    vault_name = os.environ.get("COUNCIL_OBSIDIAN_TEST_VAULT")
    if not vault_name:
        pytest.skip("Set COUNCIL_OBSIDIAN_TEST_VAULT to exercise the live desktop")
    script = r"""
    async id => {
        const {vault, workspace} = app, previous = workspace.activeLeaf;
        const leaf = workspace.getLeaf("tab");
        const table = "| 名称 | 属性 | 数值 |\n|---|---|---|\n" +
            "| **甲类** | | |\n| A | 连续 | 10 |\n| B | 分类 | 2 |\n| C | 连续 | -1.5 |\n" +
            "| **乙类** | | |\n| D | 分类 | 5 |\n| E | 连续 | |\n";
        const body = "# 示例\n\n" + table + "\n| Other | Count |\n|---|---|\n| X | 2 |\n| Y | 1 |\n";
        const source = "---\ncouncil_protocol: " + id + "\nprotocol_edition: v1\n---\n\n" + body;
        const files = [];
        const ensure = (ok, label) => { if (!ok) throw Error(label); };
        const wait = async (get, label) => {
            for (let i=0; i<120; i++) {
                const value = get();
                if (value) return value;
                await new Promise(resolve => setTimeout(resolve, 50));
            }
            throw Error(label);
        };
        const triggers = t => [...t.querySelectorAll("thead .council-column-trigger")];
        const menu = (t,i) => {
            triggers(t)[i].click();
            const p = t.nextElementSibling.nextElementSibling;
            ensure(p.matches(":popover-open"), "column menu did not open");
            return p;
        };
        const choose = (t,i,text) => {
            const p = menu(t,i), select = p.querySelector("select");
            select.value = [...select.options].find(o => o.textContent === text).value;
            select.dispatchEvent(new Event("change")); p.hidePopover();
        };
        const sort = (t,i,direction) => {
            const p = menu(t,i);
            [...p.querySelectorAll("button")].find(b => b.textContent === direction).click();
        };
        const names = t => [...t.tBodies[0].rows].filter(r => getComputedStyle(r).display !== "none")
            .map(r => r.cells[0].textContent).join("/");
        try {
            if (!vault.getAbstractFileByPath("Protocols")) await vault.createFolder("Protocols");
            const file = await vault.create("Protocols/" + id + ".md", source);
            files.push(file);
            await leaf.openFile(file);
            const view = await wait(() => leaf.view.contentEl.querySelector("article .council-column-trigger")
                && leaf.view, "protocol tables were not enhanced");
            const article = view.contentEl.querySelector("article");
            const [t,u] = article.querySelectorAll("table");
            ensure(triggers(t).length === 3 && triggers(u).length === 2, "missing or duplicate controls");
            const rows = [...t.tBodies[0].rows], cell = rows[1].cells[1];
            const selection = document.getSelection();
            function anchor(start, end) {
                const range = document.createRange();
                range.setStart(start,0); range.setEnd(end,end.length);
                selection.removeAllRanges(); selection.addRange(range);
                return view.annotationTools.selectedPassage(article, view.tableTools.originalRows);
            }
            const before = anchor(cell.firstChild, cell.firstChild);
            sort(t,2,"升序");
            ensure(names(t) === "甲类/C/B/A/乙类/D/E", "grouped numeric ascending or blank placement");
            sort(t,2,"降序");
            ensure(names(t) === "甲类/A/B/C/乙类/D/E", "descending");
            choose(t,1,"连续");
            ensure(names(t) === "甲类/A/C/乙类/E" && names(u) === "X/Y", "per-table exact match");
            choose(t,2,"10");
            ensure(names(t) === "甲类/A", "combined filters or empty group");
            const after = anchor(cell.firstChild, cell.firstChild);
            ensure(after.quote === before.quote && after.quote_start === before.quote_start, "anchor drift");
            const p = menu(t,0), search = p.querySelector("input");
            search.value = "no-match"; search.dispatchEvent(new Event("input"));
            ensure(names(t) === "" && p.textContent.includes("0 / 5 行"), "empty results");
            p.hidePopover();
            t.nextElementSibling.querySelector("button").click();
            ensure(names(t) === "甲类/A/B/C/乙类/D/E", "reset");
            sort(t,2,"升序");
            choose(t,1,"连续");
            const quote = anchor(rows[3].cells[2].firstChild, rows[1].cells[0].firstChild);
            ensure(quote.quote_ranges?.length === 2, "multi-row quote in a sorted, filtered table");
            view.annotations.update([{id:"synthetic",properties:quote}], () => {});
            ensure(rows[3].cells[2].querySelector(".council-comment-anchor") &&
                rows[1].cells[0].querySelector(".council-comment-anchor") &&
                !rows[2].querySelector(".council-comment-anchor"), "highlighted incorrect cells");
            ensure(await vault.read(file) === source, "source was changed");
            const ordinary = await vault.create(id + ".md", body);
            files.push(ordinary);
            await leaf.setViewState({type:"markdown",state:{file:ordinary.path,mode:"preview"}});
            const ordinaryTrigger = ".markdown-reading-view th .council-column-trigger";
            const getNoteTable = () => leaf.view.contentEl.querySelector(ordinaryTrigger)?.closest("table");
            const noteTable = await wait(getNoteTable, "ordinary reading view");
            sort(noteTable,2,"升序");
            choose(noteTable,2,"（空白）");
            ensure(names(noteTable) === "乙类/E" && await vault.read(ordinary) === body, "ordinary table");
            return "ok";
        } finally {
            leaf.detach();
            if (previous) workspace.setActiveLeaf(previous, {focus:false});
            for (const file of files) await vault.delete(file);
        }
    }
    """
    identifier = "table-test-" + uuid.uuid4().hex
    code = f"({script.strip()})({json.dumps(identifier)})"
    result = subprocess.run(
        ["obsidian", f"vault={vault_name}", "eval", f"code={code}"],
        capture_output=True, text=True, check=True, timeout=40,
    )
    assert result.stdout.strip() == "=> ok", result.stdout or result.stderr
