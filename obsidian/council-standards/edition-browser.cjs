const {Modal} = require("obsidian");
const {button} = require("./controls.cjs");
const {ReaderFind} = require("./reader-find.cjs");
const {changes, markRevisions} = require("./protocol-history.cjs");

// Compare complete manuscripts, including the introduction and deleted headings.
// Keep links, footnotes and table values searchable even when a Markdown excerpt
// on its own would suppress them. Never run embedded content in a change list.
function excerpt(part, source) {
    const body = part.createDiv({cls:"council-value"});
    let rows;
    for (const line of source.split("\n")) {
        const text = line.trim().replace(/\*\*([^*]+)\*\*/gu, "$1").replace(/<br\s*\/?>/giu, " ");
        if (/^\|.*\|$/u.test(text)) {
            if (/^\|(?:\s*:?-+:?\s*\|)+$/u.test(text)) continue;
            if (!rows) rows = body.createEl("table").createEl("tbody");
            const row = rows.createEl("tr");
            for (const cell of text.slice(1, -1).split(/(?<!\\)\|/u))
                row.createEl("td", {text:cell.trim().replaceAll("\\|", "|")});
            continue;
        }
        rows = null;
        if (!text) continue;
        if (/^#{1,6}\s/u.test(text)) body.createEl("strong", {text:text.replace(/^#{1,6}\s+/u, "")});
        else body.createEl("p", {text:text.replace(/^\*([^*]+)\*$/u, "$1").replace(/^>\s+/u, "")});
    }
    return body;
}

class EditionBrowser extends Modal {
    constructor(view, query) {
        super(view.app);
        this.view = view;
        this.reviewed = view.reviewed;
        this.query = query;
        this.scope.register(["Mod"], "f", () => { this.find?.open(); return false; });
    }
    async onOpen() {
        this.modalEl.addClass("council-editions");
        this.titleEl.setText("历史版本");
        this.contentEl.createEl("p", {cls:"council-status", text:"正在读取各版原稿…"});
        try {
            const data = await this.view.readEditions(this.reviewed, true);
            if (!this.closed) this.render(data);
        } catch (error) {
            if (!this.closed) this.contentEl.setText(error.message);
        }
    }
    onClose() {
        this.closed = true;
        this.find?.close();
        this.contentEl.empty();
    }
    render({versions, unordered, current}) {
        this.contentEl.empty();
        const layout = this.contentEl.createDiv({cls:"council-edition-layout"});
        const nav = layout.createEl("nav", {attr:{"aria-label":"各版全文"}});
        const panel = layout.createDiv({cls:"council-edition-panel"});
        const scroller = panel.createDiv({cls:"council-edition-scroll", attr:{tabindex:"0"}});
        this.find = new ReaderFind(panel, () => ({root:scroller, scroller}), "查找版本变更，含已删除的文字");
        panel.prepend(this.find.bar);
        const message = panel.createDiv({cls:"council-status"});
        this.find.bar.after(message);
        const pairs = [];
        let selected = null;
        const select = pair => {
            selected = pair;
            all.setAttribute("aria-pressed", String(!pair));
            for (const item of pairs) {
                item.button.setAttribute("aria-pressed", String(item === pair));
                item.group.hidden = !!pair && pair !== item;
            }
            this.find.input.placeholder = pair ? "查找这两版的变更" : "查找所有版本的变更，含已删除的文字";
            scroller.scrollTop = 0;
            this.find.open();
        };
        const all = button(nav, "全部版本变更", "all-changes", () => select(null));
        const add = (version, predecessor, uncertain = false) => {
            const row = nav.createDiv({cls:"council-edition-row", attr:{"data-version":version.hash}});
            const here = this.reviewed.hash === version.hash;
            const label = [current?.hash === version.hash ? "最新版" : "", here ? "正在阅读" : "",
                uncertain ? "顺序未确定" : ""].filter(Boolean);
            if (label.length) row.createEl("small", {text:label.join(" · ")});
            row.createEl("strong", {text:version.edition});
            const actions = row.createDiv();
            button(actions, here ? "返回全文" : "打开全文", "open-edition", async () => {
                if (here && this.reviewed === this.view.reviewed) return this.close();
                const leaf = await this.view.openEdition(version);
                this.close();
                this.app.workspace.setActiveLeaf(leaf, {focus:true});
            });
            const older = uncertain ? version : predecessor;
            const revised = uncertain ? current : version;
            if (!older || !revised) return;
            const group = scroller.createEl("section", {cls:"council-edition-pair"});
            const pair = {group};
            pairs.push(pair);
            pair.button = button(actions, uncertain ? "对照最新版" : "与上版对比", "edition-changes", () => select(pair));
            group.createEl("h3", {text:older.edition + (uncertain ? " 与 " : " → ") +
                revised.edition, attr:{"data-find-skip":""}});
            const blocks = changes(older.body, revised.body);
            if (!blocks.length) group.createEl("p", {cls:"council-status", text:"没有正文变更。", attr:{"data-find-skip":""}});
            for (const block of blocks) {
                const card = group.createDiv({cls:"council-edition-change"});
                const side = (text, name, label) => {
                    if (!text) return null;
                    const part = card.createDiv({cls:"council-edition-" + name});
                    part.createEl("small", {text:label, attr:{"data-find-skip":""}});
                    return excerpt(part, text);
                };
                const before = side(block.before, "before", block.after ? "原文" : "删除");
                const after = side(block.after, "after", block.before ? "修订后" : "新增");
                // Large rewrites read better as two intact passages. Keep inline marks for local edits.
                if (before && after && block.before.length + block.after.length < 1200)
                    markRevisions(before, after);
            }
        };
        for (let i = versions.length - 1; i >= 0; i--) add(versions[i], versions[i-1]);
        for (const version of unordered) add(version, null, true);
        this.find.onResults = (ranges, query) => {
            const hits = new Set(ranges.map(r => r.startContainer.parentElement.closest(".council-edition-change")));
            for (const pair of pairs) {
                let count = 0;
                for (const card of pair.group.querySelectorAll(".council-edition-change")) {
                    card.toggleAttribute("data-no-hit", !!query && !hits.has(card));
                    if (hits.has(card)) count++;
                }
                pair.group.toggleAttribute("data-no-hit", !!query && !count);
            }
            message.setText(!pairs.length ? "目前只有这一版，暂无可对照的变更。" :
                query && !hits.size ? (selected ? "这两版没有匹配的变更，可切换到全部版本。" : "历次变更中没有匹配的文字。") : "");
            message.hidden = !message.textContent;
        };
        this.find.input.value = this.query;
        select(null);
    }
}

module.exports = {EditionBrowser};
