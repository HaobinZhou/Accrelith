const {FileView, Modal, Notice, TFolder, MarkdownRenderer, Component, Scope} = require("obsidian");
const crypto = require("crypto");
const {button, field, ensureFolder, readReviewNote} = require("./controls.cjs");
const {HOME, digest, topic, draftPath, prepareDraft, replaceDraft, sectionKeys} = require("./discussion-tools.cjs");

const HOME_VIEW = "accrelith-discussions";
const VIEW = "accrelith-discussion";
const welcome = "# 讨论区\n\n一个议题只保留一份讨论稿。选中原句可以评论，改稿后仍能查看和回复之前的意见。讨论内容不会自动写入正式方案或决策记忆。\n";

async function openBoard(app) {
    const {vault, workspace} = app;
    let home = vault.getAbstractFileByPath(HOME);
    if (!home) {
        await ensureFolder(vault, "Discussions");
        home = await vault.create(HOME, welcome);
    }
    await workspace.getLeaf().openFile(home);
}

class Board extends FileView {
    constructor(leaf) {
        super(leaf);
        this.scope = new Scope(this.app.scope);
        this.scope.register(["Mod"], "f", () => {
            const search = this.contentEl.querySelector("input[type=search]");
            if (!search) return;
            search.focus();
            search.select();
            return false;
        });
    }
    getViewType() { return HOME_VIEW; }
    getDisplayText() { return "讨论区"; }
    getIcon() { return "messages-square"; }
    async onOpen() {
        this.contentEl.addClass("council-discussions");
        const refresh = (file, old) => {
            if (file.path.startsWith("Discussions/") || (typeof old === "string" && old.startsWith("Discussions/")))
                this.list?.();
        };
        for (const event of ["create", "delete", "modify", "rename"])
            this.registerEvent(this.app.vault.on(event, refresh));
    }
    async onUnloadFile() {
        this.list = null;
        if (this.renderer) this.removeChild(this.renderer);
        this.renderer = null;
        this.contentEl.empty();
    }
    async onLoadFile(file) {
        const {vault} = this.app;
        const page = this.contentEl.createDiv({cls:"council-discussion-index"});
        const intro = page.createDiv({cls:"markdown-rendered"});
        this.renderer = this.addChild(new Component());
        await MarkdownRenderer.render(this.app, await vault.read(file), intro, file.path, this.renderer);
        if (!page.isConnected) return;
        const controls = page.createDiv({cls:"council-actions"});
        const search = controls.createEl("input", {attr:{type:"search", placeholder:"按项目或议题查找", "aria-label":"查找讨论"}});
        button(controls, "新建讨论", "new-discussion", () => new DraftModal(this.app).open(), "mod-cta");
        const list = page.createDiv({cls:"council-discussion-list"});
        this.list = () => {
            const query = search.value.trim().toLowerCase();
            const items = [];
            for (const draft of vault.getMarkdownFiles()) {
                const info = topic(draft.path);
                if (!info || !(info.project + " " + info.title).toLowerCase().includes(query)) continue;
                const folder = vault.getAbstractFileByPath(info.folder + "/评论");
                const notes = (folder?.children || []).filter(f => f.extension === "md");
                const updated = notes.reduce((t, n) => Math.max(t, n.stat.mtime), draft.stat.mtime);
                items.push({...info, draft, updated, count:notes.length});
            }
            list.empty();
            if (!items.length) list.createEl("p", {cls:"council-status", text:query ? "没有匹配的讨论。" :
                "还没有讨论。点击「新建讨论」，或告诉 Codex「把这几个选择写成一篇讨论稿」。"});
            for (const item of items.sort((a,b) => b.updated - a.updated)) {
                const row = list.createDiv({cls:"council-discussion-row"});
                row.createEl("small", {text:item.project});
                button(row, item.title, "open-discussion", () => this.leaf.openFile(item.draft));
                row.createEl("small", {text:item.count + " 条留言 · " + new Date(item.updated).toLocaleString()});
            }
        };
        search.oninput = this.list;
        this.list();
    }
}

class DraftModal extends Modal {
    constructor(app, reviewed = null, body = "") {
        super(app);
        this.reviewed = reviewed;
        this.body = body;
    }
    onOpen() {
        this.modalEl.addClass("council-draft-modal");
        const draft = this.reviewed;
        this.titleEl.setText(draft ? "编辑讨论稿 · " + draft.discussion.title : "新建讨论");
        const form = this.contentEl.createDiv({cls:"council-fields"});
        const project = !draft && field(form, "项目", "project", "", {placeholder:"例如，门诊随访研究"});
        const title = !draft && field(form, "议题", "topic", "", {placeholder:"这次要讨论的决定"});
        const input = field(form, "讨论正文（Markdown）", "body", this.body, {multiline:14,
            placeholder:"先写要决定什么。用 ## 把长文分成一次能看完的小节。"});
        this.contentEl.createEl("p", {cls:"council-status", text:"保存会直接更新正文，保留评论和引用的原句。讨论区不保留历次全文。"});
        const actions = this.contentEl.createDiv({cls:"council-actions"});
        button(actions, draft ? "更新正文" : "开始讨论", "save-discussion", async () => {
            const {vault, workspace} = this.app;
            if (draft) {
                await checkDraft(vault, draft);
                await vault.process(draft.file, raw => replaceDraft(raw, draft.hash, input.value));
                this.close();
            } else {
                const path = draftPath(project.value.trim(), title.value.trim());
                const id = "d-" + crypto.randomUUID().replaceAll("-", "");
                const raw = prepareDraft("---\ncouncil_discussion: " + id + "\n---", input.value);
                const folder = topic(path).folder;
                if (vault.getAbstractFileByPath(folder)) throw Error("这个议题已存在，请打开原稿或换个名称。");
                await ensureFolder(vault, folder);
                const file = await vault.create(path, raw);
                this.close();
                await workspace.getLeaf().openFile(file);
            }
        }, "mod-cta");
        button(actions, "取消", "cancel-discussion", () => this.close());
        (project || input).focus();
    }
    onClose() { this.contentEl.empty(); }
}

async function checkDraft(vault, reviewed) {
    const {file, discussion} = reviewed;
    if (vault.getAbstractFileByPath(discussion.folder + "/讨论稿.md") !== file)
        throw Error("讨论稿已移动或丢弃，请重新打开。");
    const raw = await vault.read(file);
    if (readReviewNote(raw).properties.council_discussion !== reviewed.id)
        throw Error("这份讨论稿已被替换，请重新打开。");
    return raw;
}

const progressKey = reviewed => "accrelith-discussion-" + reviewed.id;

class DiscardModal extends Modal {
    constructor(view, reviewed) {
        super(view.app);
        this.reviewed = reviewed;
        this.view = view;
    }
    onOpen() {
        const {discussion, file, id, commentsPath, hash} = this.reviewed;
        const {vault} = this.app;
        const folder = file.parent;
        const comments = vault.getAbstractFileByPath(commentsPath);
        const notes = [...(comments?.children || [])];
        const times = notes.map(note => note.stat?.mtime);
        this.titleEl.setText("丢弃这次讨论？");
        this.contentEl.createEl("p", {text:discussion.project + " · " + discussion.title});
        this.contentEl.createEl("p", {text:"正文和 " + notes.length + " 条留言将一起移入本库回收站。需要保留的结论请先另行整理。"});
        const actions = this.contentEl.createDiv({cls:"council-actions"});
        const cancel = button(actions, "取消", "cancel-discard", () => this.close());
        button(actions, "移入回收站", "confirm-discard", async () => {
            if (folder.path !== discussion.folder || folder.children.some(f => f !== file && f !== comments) ||
                (comments && !(comments instanceof TFolder))) throw Error("目录中还有其他文件，未丢弃讨论。");
            for (const note of notes) {
                if (note.extension !== "md" || readReviewNote(await vault.read(note)).properties.council_discussion !== id)
                    throw Error("评论目录中还有其他文件，未丢弃讨论。");
            }
            if (digest(await checkDraft(vault, this.reviewed)) !== hash || this.view.reviewed !== this.reviewed ||
                vault.getAbstractFileByPath(commentsPath) !== comments || (comments?.children.length || 0) !== notes.length ||
                notes.some((n, i) => !comments.children.includes(n) || n.stat.mtime !== times[i]))
                throw Error("这次讨论刚刚有更新，请重新查看后再丢弃。");
            await vault.trash(folder, false);
            window.localStorage.removeItem(progressKey(this.reviewed));
            this.close();
            new Notice("讨论稿和留言已移入本库回收站");
        }, "mod-warning");
        cancel.focus();
    }
    onClose() { this.contentEl.empty(); }
}

function readingProgress(controls, article, outline, reviewed, jump) {
    const headings = outline.filter(h => h.tagName === "H2");
    if (!headings.length) headings.push(...outline.filter(h => h.tagName === "H3"));
    if (!headings.length) return new Map();
    const keys = sectionKeys(headings.map((heading, i) => {
        const range = article.ownerDocument.createRange();
        range.selectNodeContents(article);
        range.setStartBefore(heading);
        if (headings[i+1]) range.setEndBefore(headings[i+1]);
        return range.toString();
    }));
    const store = window.localStorage;
    const key = progressKey(reviewed);
    const checked = new Set((store.getItem(key) || "").split(",").filter(item => keys.includes(item)));
    const buttons = [];
    const refresh = () => {
        next.setText(checked.size === keys.length ? "全部已读" : "继续阅读 " + checked.size + "/" + keys.length);
        next.disabled = checked.size === keys.length;
        buttons.forEach((b,i) => {
            b.setText(checked.has(keys[i]) ? "已读 ✓" : "标为已读");
            b.setAttribute("aria-pressed", String(checked.has(keys[i])));
        });
    };
    const next = button(controls, "", "next-unread", () => {
        jump(headings[keys.findIndex(k => !checked.has(k))]);
    });
    next.title = "跳到第一节未读或改写过的内容。已读只记录阅读进度。";
    return new Map(headings.map((h,i) => [h, row => {
        buttons[i] = button(row, "", "read-section", () => {
            if (checked.has(keys[i])) checked.delete(keys[i]);
            else checked.add(keys[i]);
            store.setItem(key, [...checked].join(","));
            refresh();
        });
        if (i === keys.length - 1) refresh();
    }]));
}

module.exports = {HOME, HOME_VIEW, VIEW, Board, DraftModal, DiscardModal, checkDraft, openBoard, readingProgress, topic};
