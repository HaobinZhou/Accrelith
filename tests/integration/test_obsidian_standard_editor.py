"""Opt-in desktop regression for the route a reviewer takes from the Bases table."""

import json
import os
import subprocess

import pytest


def test_overview_and_working_note_open_the_four_field_editor():
    vault = os.environ.get("COUNCIL_OBSIDIAN_TEST_VAULT")
    identifier = os.environ.get("COUNCIL_OBSIDIAN_TEST_STANDARD")
    if not (vault and identifier):
        pytest.skip("Set COUNCIL_OBSIDIAN_TEST_VAULT and COUNCIL_OBSIDIAN_TEST_STANDARD for a desktop test")

    script = r"""
    async function checkEntry(identifier) {
        const workspace = app.workspace;
        const view = () => workspace.activeLeaf.view;
        async function waitFor(read, label) {
            const deadline = Date.now() + 6000;
            do {
                const result = read();
                if (result) return result;
                await new Promise(resolve => setTimeout(resolve, 50));
            } while (Date.now() < deadline);
            throw Error("Missing on desktop: " + label);
        }
        function controls(root) {
            return [...root.querySelectorAll("[data-council-field]")]
                .filter(el => el.getBoundingClientRect().height > 0 && !el.disabled)
                .map(el => el.dataset.councilField);
        }
        async function openFromOverview() {
            document.querySelector('[aria-label="Council 规范总览"]').click();
            await waitFor(() => view().getViewType() === "bases", "overview");
            const views = await waitFor(() => {
                const selector = view().containerEl.querySelector(".bases-header .text-icon-button");
                return selector?.innerText.trim() && selector;
            }, "loaded views");
            if (views.innerText.trim() !== "使用中") {
                views.click();
                const menuItems = ".suggestion-item.bases-toolbar-menu-item";
                const option = await waitFor(() => [...document.querySelectorAll(menuItems)]
                    .find(el => el.innerText.trim() === "使用中"), "使用中");
                option.click();
            }
            const nameLinks = '.bases-td[data-property="file.name"] .internal-link';
            const link = await waitFor(() => [...view().containerEl.querySelectorAll(nameLinks)]
                .find(el => el.textContent.endsWith("（" + identifier + "）")), "standard name");
            const box = link.getBoundingClientRect();
            const mouse = {bubbles:true, cancelable:true, button:0, view:window,
                clientX:box.x + box.width / 2, clientY:box.y + box.height / 2};
            for (const type of ["pointerdown", "mousedown", "pointerup", "mouseup", "click"]) {
                const event = type.startsWith("pointer") ? new PointerEvent(type, mouse) : new MouseEvent(type, mouse);
                link.dispatchEvent(event);
            }
            return waitFor(() => {
                const form = view().contentEl.querySelector(".council-review-form");
                return form?.dataset.councilId === identifier && form;
            }, "edit form opened by name");
        }
        const form = await openFromOverview();
        const pageControls = controls(form);
        const toggle = form.querySelector('[data-council-field="enabled"]');
        const before = toggle.checked;
        toggle.closest("label").click();
        const toggled = before !== toggle.checked;
        const hint = form.querySelector(".council-toggle-hint").textContent;
        toggle.closest("label").click();
        form.querySelector('[data-council-action="open-draft"]').click();
        const editSelector = '.council-note-controls [data-council-action="open-editor"]';
        const edit = await waitFor(() => view().contentEl.querySelector(editSelector), "working note edit");
        const visible = edit.getBoundingClientRect().height > 0;
        edit.click();
        const modalSelector = ".council-standard-modal";
        const modal = await waitFor(() => document.querySelector(modalSelector), "working note editor");
        const modalControls = controls(modal);
        const escape = new KeyboardEvent("keydown", {key:"Escape", code:"Escape", bubbles:true});
        document.dispatchEvent(escape);
        await waitFor(() => !document.querySelector(modalSelector), "modal closed");
        const reopened = await openFromOverview();
        return {pageControls, modalControls, visible, toggled, hint, initial:before,
            reopened:reopened.querySelector('[data-council-field="enabled"]').checked};
    }
    """
    code = f"({script.strip()})({json.dumps(identifier)}).then(JSON.stringify)"
    result = subprocess.run(
        ["obsidian", f"vault={vault}", "eval", f"code={code}"],
        capture_output=True, text=True, check=True, timeout=40,
    )
    assert result.stdout.startswith("=> "), result.stdout or result.stderr
    outcome = json.loads(result.stdout.removeprefix("=> "))
    fields = ["enabled", "requirement", "strength", "category"]
    assert outcome["pageControls"] == outcome["modalControls"] == fields
    assert outcome["visible"] and outcome["toggled"]
    assert outcome["hint"] == ("保存并确认后停用" if outcome["initial"] else "保存并确认后启用")
    assert outcome["initial"] == outcome["reopened"]
