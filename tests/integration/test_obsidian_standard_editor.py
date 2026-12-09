"""Opt-in desktop regression for the route a reviewer takes from the Bases table."""

import json
import os
import subprocess
import uuid
from pathlib import Path

import pytest


@pytest.mark.parametrize("route", ["editor", "confirm-overview", "confirm-working", "stale-working"])
def test_standard_actions_from_overview_and_working_note(route):
    vault = os.environ.get("COUNCIL_OBSIDIAN_TEST_VAULT")
    identifier = os.environ.get("COUNCIL_OBSIDIAN_TEST_STANDARD")
    if not vault or (route == "editor" and not identifier):
        pytest.skip("Configure a desktop vault and standard for the editor test")
    if route != "editor":
        directory = os.environ.get("COUNCIL_OBSIDIAN_DISPOSABLE_STANDARDS_DIR")
        if not directory:
            pytest.skip("Confirmation tests write real revisions in a disposable desktop vault")
        from accrelith.standard_review import refresh
        from accrelith.standards import Standards

        library = Standards(Path(directory))
        open_vault = subprocess.check_output(["obsidian", f"vault={vault}", "vault", "info=path"], text=True)
        assert library.review_host and library.vault.root.parent.resolve() == Path(open_vault.strip()).resolve()
        identifier = "CLICK-" + uuid.uuid4().hex
        proposal = library.change({
            "id": identifier, "action": "propose", "expected": 0, "request_id": identifier,
            "proposal_review": {"gap": "未规定如何展示窗口", "impact": "后续方案将按行列出各观察窗口"},
            "body": {"title": "科研写作规范试稿 " + identifier[-8:], "requirement": "每个观察窗口单列。\n\n" * 80},
        }, base=Path(directory))
        refresh(library)

    script = r"""
    async function checkEntry(identifier, route) {
        const workspace = app.workspace;
        const view = () => workspace.activeLeaf.view;
        async function waitFor(read, label) {
            const deadline = Date.now() + 6000;
            do {
                const result = read();
                if (result) return result;
                await new Promise(resolve => setTimeout(resolve, 50));
            } while (Date.now() < deadline);
            throw Error("Missing on desktop: " + label + " in " + (view().file?.path || view().getViewType()));
        }
        function controls(root) {
            return [...root.querySelectorAll("[data-council-field]")]
                .filter(el => el.getBoundingClientRect().height > 0 && !el.disabled)
                .map(el => el.dataset.councilField);
        }
        async function openFromOverview(step) {
            document.querySelector('[aria-label="Accrelith 规范总览"]').click();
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
            }, step + " form opened by name");
        }
        const form = await openFromOverview("initial");
        if (route !== "editor") {
            if (form.innerText.includes("上次确认")) throw Error("First adoption showed an earlier decision");
            let root = form;
            if (route.endsWith("-working")) {
                form.querySelector('[data-council-action="open-draft"]').click();
                root = await waitFor(() => view().contentEl.querySelector(".council-note-controls"), "working note");
            }
            const selector = '[data-council-action="confirm"]';
            const confirm = await waitFor(() => root.querySelector(selector), "direct confirmation");
            if (!confirm.parentElement.innerText.includes("确认后为 v2")) throw Error("Missing confirmation version");
            const bounds = confirm.getBoundingClientRect();
            const onscreen = document.elementFromPoint(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2);
            if (!confirm.contains(onscreen)) throw Error("Confirmation requires scrolling or opening another panel");
            const label = confirm.innerText;
            if (route === "stale-working") {
                const editor = view().editor;
                editor.setValue(editor.getValue().replace("每个观察窗口单列。", "每个窗口和分母单列。"));
                confirm.click();
                await waitFor(() => [...document.querySelectorAll(".notice")].some(
                    notice => notice.innerText.includes("请重新查看差异后确认")), "stale version warning");
                return {label, stale: true};
            }
            confirm.click();
            await waitFor(() => !view().contentEl.querySelector(selector), "confirmed version");
            return {label};
        }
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
        const reopened = await openFromOverview("reopened");
        return {pageControls, modalControls, visible, toggled, hint, initial:before,
            reopened:reopened.querySelector('[data-council-field="enabled"]').checked};
    }
    """
    code = f"({script.strip()})({json.dumps(identifier)}, {json.dumps(route)}).then(JSON.stringify)"
    result = subprocess.run(
        ["obsidian", f"vault={vault}", "eval", f"code={code}"],
        capture_output=True, text=True, check=True, timeout=40,
    )
    assert result.stdout.startswith("=> "), result.stdout or result.stderr
    outcome = json.loads(result.stdout.removeprefix("=> "))
    if route == "stale-working":
        assert outcome == {"label": "确认生效", "stale": True}
        assert not library.list(identifier)
        assert [event["state"] for event in library.list(history=identifier)] == ["proposed"]
        return
    if route != "editor":
        assert outcome == {"label": "确认生效"}
        current, = library.list(identifier)
        assert current["state"] == "active" and current["version"] == 2
        assert current["content_sha256"] == proposal["content_sha256"]
        assert library.list(history=identifier)[-1]["authority"]["source"] == "obsidian"
        return
    fields = ["enabled", "requirement", "strength", "category"]
    assert outcome["pageControls"] == outcome["modalControls"] == fields
    assert outcome["visible"] and outcome["toggled"]
    assert outcome["hint"] == ("保存并确认后停用" if outcome["initial"] else "保存并确认后启用")
    assert outcome["initial"] == outcome["reopened"]
