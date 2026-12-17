const { Plugin, Modal, Notice, MarkdownView, FileView, Component, MarkdownRenderer, Scope,
    stringifyYaml, MarkdownRenderChild, setIcon } = require("obsidian");
const { spawn } = require("child_process");
const fs = require("fs");
const os = require("os");
const net = require("net");
const crypto = require("crypto");
const path = require("path");
const {button, field, readReviewNote, ensureFolder} = require("./controls.cjs");
const discussions = require("./discussions.cjs");
const {CommentSidebar} = require("./comment-sidebar.cjs");
const {ReaderFind} = require("./reader-find.cjs");
const {EditionBrowser} = require("./edition-browser.cjs");
const historyTools = require("./protocol-history.cjs");
const annotationTools = require("./protocol-annotations.cjs");
const tableTools = require("./reading-tables.cjs");

const BASE = "Standards/规范总览.base";
const REVIEW_FOLDER = "Standards/维护资料/审阅/";
const CONTRACT_PAGE = "Standards/三级 · 项目证据契约/查看项目证据契约.md";
const PROTOCOL_VIEW = "council-protocol-review";
const PROTOCOL_COMMENTS = "Protocols/维护资料/评论";
const PROTOCOL_HISTORY = "Protocols/维护资料/历史版本";
const LEVELS = {required: "强制", default: "默认偏好", advisory: "建议"};
const CATEGORIES = ["通用科研规范", "通用科研规范/数值一致性", "展示与写作规范", "展示与写作规范/表格格式", "通用工作规范"];

function pendingReview(status) {
    const review = status.review;
    if (status.problem || status.state === "已合并" || !review?.modified) return null;
    return review.enabled || status.current?.state === "active" ? review : null;
}

function runLocal(app, request) {
    const vault = fs.realpathSync(app.vault.adapter.getBasePath());
    if (process.platform !== "win32") {
        let address = path.join(vault, ".obsidian", ".council-standards.sock");
        if (Buffer.byteLength(address) >= 100) {
            const digest = crypto.createHash("sha256").update(vault).digest("hex").slice(0,16);
            address = path.join("/tmp", "council-" + process.getuid() + "-" + digest, "editor.sock");
        }
        return new Promise((resolve, reject) => {
            const socket = net.createConnection(address);
            let buffer = "";
            socket.setEncoding("utf8");
            socket.setTimeout(12000, () => socket.destroy(new Error("本地 Accrelith 编辑服务响应超时")));
            socket.on("error", error => reject(new Error("本地 Accrelith 编辑服务 · " + error.message)));
            socket.on("connect", () => socket.write(JSON.stringify({vault, request}) + "\n"));
            socket.on("data", chunk => { buffer += chunk; });
            socket.on("end", () => {
                try {
                    const reply = JSON.parse(buffer);
                    if (reply.error) throw new Error(reply.error);
                    resolve(reply.result);
                } catch (error) { reject(error); }
            });
        });
    }
    const pluginSkill = path.join(os.homedir(), ".codex", "skills", "accrelith");
    const root = process.env.ACCRELITH_DIRECTORY || process.env.OPPEN_COUNCIL_DIRECTORY || path.resolve(fs.realpathSync(pluginSkill), "../..");
    const python = path.join(root, "council", ".venv", ...(process.platform === "win32" ? ["Scripts", "python.exe"] : ["bin", "python"]));
    const helper = path.join(root, "skills", "accrelith", "scripts", "accrelith.py");
    return new Promise((resolve, reject) => {
        const worker = spawn(python, [helper, "standards", "vault-action", "--in-vault", app.vault.adapter.getBasePath()],
            {stdio: ["pipe", "pipe", "pipe"], windowsHide: true});
        let stdout = "", stderr = "";
        worker.on("error", reject);
        worker.stdin.on("error", reject);
        worker.stdout.setEncoding("utf8").on("data", chunk => { stdout += chunk; });
        worker.stderr.setEncoding("utf8").on("data", chunk => { stderr += chunk; });
        worker.on("close", code => {
            if (code !== 0) return reject(new Error(stderr.trim() || "Accrelith 操作失败"));
            try { resolve(JSON.parse(stdout)); } catch (error) { reject(error); }
        });
        worker.stdin.end(JSON.stringify(request));
    });
}

class StandardForm {
    constructor(plugin, contentEl, status, navigate, onDirty) {
        this.plugin = plugin;
        this.contentEl = contentEl;
        this.status = status;
        this.navigate = navigate;
        this.onDirty = onDirty;
    }
    render(page) {
        const status = this.status;
        this.contentEl.empty();
        this.contentEl.setAttr("data-council-id", status.id);
        this.contentEl.createEl("h2", {text:status.title});
        const version = status.effective_version ? "当前生效 v" + status.effective_version :
            status.version ? "最近确认 v" + status.version : "";
        this.contentEl.createEl("p", {cls:"council-status", text:[status.level_name, status.state, version].filter(Boolean).join(" · ")});
        if (status.problem) this.contentEl.createEl("p", {text:status.problem});
        if (page === "auto") page = pendingReview(status) ? "review" : "edit";
        if (page === "edit" && !status.problem && status.state !== "已合并") this.editor();
        else if (page === "retire" && status.current?.state === "active") this.retirement();
        else this.review();
    }
    async act(request, message, next) {
        try {
            await runLocal(this.plugin.app, {id:this.status.id, ...request});
        } catch (error) {
            const checking = request.action === "confirm";
            // A sync can redraw the form while the rejected confirmation is in flight.
            if (checking) new Notice(error.message, 9000);
            let alert = this.contentEl.querySelector(".council-form-error");
            if (!alert) alert = this.contentEl.createDiv({cls:"council-form-error", attr:{role:"alert"}});
            alert.empty();
            alert.createSpan({text:error.message});
            button(alert, checking ? "重新审阅" : "重新载入工作稿", "reload",
                () => this.navigate(checking ? "review" : "edit"));
            return;
        }
        new Notice(message);
        await this.navigate(next);
    }
    confirmation(review, saveOpenNote) {
        const scope=review.draft.when || {};
        const level=scope.project ? 3 : scope.methods?.length ? 2 : 1;
        if (Math.min(this.status.level,level)<3) {
            this.contentEl.createEl("h4",{text:"全局规范变更"});
            this.contentEl.createEl("p",{text:"本次适用层级 L"+level+" · "+review.scope.join("；")});
            if (review.proposal_review) {
                this.contentEl.createEl("p",{text:"现行规范的缺口 · "+review.proposal_review.gap});
                this.contentEl.createEl("p",{text:"对其他项目的影响 · "+review.proposal_review.impact});
            }
        }
        const actions = this.contentEl.createDiv({cls:"council-confirm-actions"});
        const label = review.enabled ? "确认生效" : "确认停用";
        button(actions, label, "confirm", async () => {
            if (saveOpenNote) await saveOpenNote();
            await this.act({action:"confirm", token:review.token},
                review.enabled ? "规范已生效" : "规范已停用");
        }, review.enabled ? "mod-cta" : "mod-warning");
        actions.createSpan({text:"确认后为 v" + review.next_version});
    }
    editor() {
        const {body,review,current,category,token} = this.status;
        const root=this.contentEl.createDiv({cls:"council-fields"});
        const toggleRow=root.createDiv({cls:"council-toggle-row"});
        const toggle=toggleRow.createEl("label",{cls:"council-toggle"});
        const active=toggle.createEl("input",{attr:{type:"checkbox","data-council-field":"enabled"}});
        const effective = current?.state === "active";
        active.checked = review?.enabled ?? effective;
        toggle.createSpan({text:"启用"});
        const enableHint = toggleRow.createSpan({cls:"council-toggle-hint", attr:{"aria-live":"polite"}});
        const requirement=field(root,"文字描述","requirement",body.requirement,{multiline:5});
        const strength=field(root,"强度","strength",body.strength,{choices:LEVELS});
        const subject=field(root,"领域","category",review?.category || category,{placeholder:"通用科研规范/数值一致性"});
        const options=root.createEl("datalist",{attr:{id:"council-subjects-"+crypto.randomUUID()}});
        for (const text of new Set([category,...CATEGORIES])) options.createEl("option",{attr:{value:text}});
        subject.setAttr("list",options.id);
        const actions=this.contentEl.createDiv({cls:"council-actions"});
        button(actions,"保存工作稿","save-draft",()=>this.act({
            action:"save-human",token,controls:{enabled:active.checked,requirement:requirement.value,
                strength:strength.value,category:subject.value.trim()}
        },"已保存工作稿","review"),"mod-cta");
        const saved = review?.modified && button(actions,"审阅已保存的修改","review-saved",()=>this.navigate("review"));
        const initial = {enabled:active.checked, requirement:requirement.value, strength:strength.value, category:subject.value};
        const changed = () => {
            const dirty = active.checked !== initial.enabled || requirement.value !== initial.requirement ||
                strength.value !== initial.strength || subject.value !== initial.category;
            this.onDirty?.(dirty);
            if (saved) saved.disabled = dirty;
            enableHint.textContent = active.checked === effective ? "" :
                (active.checked ? "保存并确认后启用" : "保存并确认后停用");
        };
        changed();
        root.addEventListener("input", changed);
    }
    review() {
        const status=this.status, review=pendingReview(status);
        if (review) {
            this.confirmation(review);
            this.contentEl.createEl("p",{text:status.scope.join(" · "),cls:"council-status"});
            const current=status.current;
            const original=current?.body || {};
            const diffs=[
                ["文字描述",original.requirement,review.draft.requirement],
                ["启用",current ? (current.state==="active" ? "启用":"停用") : null,review.enabled ? "启用":"停用"],
                ["强度",LEVELS[original.strength],LEVELS[review.draft.strength]],
                ["领域",review.confirmed_category,review.category]
            ];
            let count=0;
            for (const [label,old,next] of diffs) {
                if (old===next) continue;
                count++;
                this.contentEl.createEl("h4",{text:label});
                if (old!=null) this.contentEl.createEl("p",{text:"上次确认\n"+old,cls:"council-value"});
                this.contentEl.createEl("p",{text:current ? "本次工作稿\n"+next : next,cls:"council-value"});
            }
            if (!count) this.contentEl.createEl("p",{text:"Codex 更新了这条规范的执行设置。"});
            if (status.execution.mode==="required_check") this.contentEl.createEl("p",{text:"交付时须运行此规范已登记的核查工具。"});
        } else if (status.body.requirement) this.contentEl.createEl("p",{text:status.body.requirement});
        const actions=this.contentEl.createDiv({cls:"council-actions"});
        if (status.state==="工作稿缺失") button(actions,"恢复工作稿","restore",()=>this.act({action:"restore",token:status.token},"已恢复上次确认的工作稿","review"));
        if (!status.problem && status.state!=="已合并") button(actions,"编辑规范","edit",()=>this.navigate("edit"));
        if (status.current?.state==="active" && (!status.problem || status.state==="工作稿缺失"))
            button(actions,"停用规范","review-retire",()=>this.navigate("retire"));
    }
    retirement() {
        this.contentEl.createEl("p",{text:"确认后，Codex 在新任务中停止匹配这条规范。历次确认仍可在总览的「已停用」中查看。"});
        button(this.contentEl,"确认停用","retire",()=>this.act({action:"retire",token:this.status.token},"规范已停用"),"mod-warning");
    }
}

class StandardModal extends Modal {
    constructor(plugin, status, page) { super(plugin.app); this.plugin = plugin; this.status = status; this.page = page; }
    onOpen() {
        this.modalEl.addClass("council-standard-modal");
        new StandardForm(this.plugin, this.contentEl, this.status, async page => {
            this.close();
            if (page) await this.plugin.show(this.status.id, page);
        }).render(this.page);
    }
    onClose() { this.contentEl.empty(); }
}

class ContractModal extends Modal {
    constructor(plugin, projects) { super(plugin.app); this.projects=projects; }
    onOpen() {
        this.contentEl.createEl("h2",{text:"项目证据契约"});
        const choose=field(this.contentEl,"项目","contract-project","",{choices:{"":"选择项目",...Object.fromEntries(this.projects.map(p=>[p.id,p.name]))}});
        const rows=this.contentEl.createDiv(), detail=this.contentEl.createDiv();
        choose.onchange=async()=>{
            rows.empty(); detail.empty(); const project=choose.value;
            if (!project) return;
            try {
                const refs=await runLocal(this.app,{action:"contracts",project_id:project});
                if (project!==choose.value) return;
                if (!refs.length) rows.createEl("p",{text:"此项目尚未关联已确认的项目契约或产物规格。"});
                for (const ref of refs) button(rows,ref.role+" · "+ref.owner+" · "+ref.question_id+" v"+ref.version,"read-contract",async()=>{
                    const record=await runLocal(this.app,{action:"contract",project_id:project,binding:ref});
                    if (project!==choose.value) return;
                    detail.empty();detail.createEl("h3",{text:record.title});
                    detail.createEl("p",{text:record.text,cls:"council-value"});
                    detail.createEl("small",{text:"已确认 v"+record.number+" · "+(record.sha256 || record.text_sha256)});
                });
            } catch(error) { new Notice(error.message,9000); }
        };
    }
    onClose(){this.contentEl.empty();}
}

function isProtocol(filePath) {
    return typeof filePath === "string" && filePath.startsWith("Protocols/") &&
        (!filePath.startsWith("Protocols/维护资料/") || filePath.startsWith("Protocols/维护资料/历史版本/")) &&
        filePath.endsWith(".md");
}

function checkCommentFile(vault, commentsPath, note) {
    const expected = commentsPath + "/" + note.id + ".md";
    if (note.file.path !== expected || vault.getAbstractFileByPath(expected) !== note.file)
        throw Error("这条评论已移动或删除，请重新选择。");
}

async function saveReviewComment(vault, reviewed, anchor, comment, parent) {
    const folder = reviewed.commentsPath;
    if (reviewed.discussion) await discussions.checkDraft(vault, reviewed);
    if (parent) checkCommentFile(vault, folder, parent);
    await ensureFolder(vault, folder);
    const created = new Date().toISOString();
    const identity = reviewed.discussion ? {council_discussion:reviewed.id} :
        {council_protocol:reviewed.id, protocol_edition:reviewed.edition};
    const metadata = {...identity, content_sha256:reviewed.hash, created,
        section:anchor.section, quote:anchor.quote, author:"researcher"};
    if (Number.isSafeInteger(anchor.quote_start)) metadata.quote_start = anchor.quote_start;
    if (anchor.quote_ranges) metadata.quote_ranges = anchor.quote_ranges;
    if (anchor.quote_ambiguous) metadata.quote_ambiguous = true;
    if (parent) metadata.reply_to = parent.id;
    const raw = "---\n" + stringifyYaml(metadata).trimEnd() + "\n---\n\n" + comment + "\n";
    if (Buffer.byteLength(raw) > 2 * 1024 * 1024) throw Error("评论和引文超过 2 MB，请缩短后重试。");
    return vault.create(folder + "/" + created.replace(/[:.]/g, "-") + "-" + crypto.randomUUID() + ".md", raw);
}

function commentForm(host, vault, reviewed, headings, anchor, parent, close) {
    const {quote, section} = anchor;
    if (!reviewed.discussion) host.createEl("p", {cls:"council-editor-edition", text:"留言归属 · " + reviewed.edition,
        attr:{"data-edition":reviewed.edition, "data-hash":reviewed.hash}});
    let scope;
    if (parent) {
        host.createEl("blockquote", {cls:"council-value", text:parent.body.trim()});
    } else {
        const choices = Object.fromEntries([reviewed.whole, ...headings].map(item => [item, item]));
        scope = field(host, "评论位置", "section", section, {choices});
        if (quote) {
            scope.disabled = true;
            host.createEl("blockquote", {cls:"council-value", text:quote});
        }
    }
    const input = field(host, parent ? "你的回复" : "你的评论", "comment", "", {multiline:4});
    const actions = host.createDiv({cls:"council-actions"});
    const save = button(actions, parent ? "保存回复" : "保存评论", "save-comment", async () => {
        const message = input.value.trim();
        if (!message) return;
        const location = {...anchor, section:scope?.value ?? section};
        const file = await saveReviewComment(vault, reviewed, location, message, parent);
        close(file.basename);
        const messageType = parent ? "回复" : "评论";
        new Notice(messageType + "已保存" + (reviewed.discussion ? "" : "至 " + reviewed.edition));
    }, "mod-cta");
    save.disabled = true;
    input.addEventListener("input", () => { save.disabled = !input.value.trim(); });
    input.onkeydown = event => {
        if (!event.isComposing && (event.metaKey || event.ctrlKey) && event.key === "Enter") {
            event.preventDefault();
            save.click();
        }
    };
    button(actions, "取消", "cancel-comment", () => close());
    input.focus({preventScroll:true});
}

class DeleteCommentModal extends Modal {
    constructor(app, commentsPath, note) {
        super(app);
        this.commentsPath = commentsPath;
        this.note = note;
    }
    onOpen() {
        this.titleEl.setText("删除这条评论？");
        this.contentEl.createEl("blockquote", {cls:"council-value", text:this.note.body.trim()});
        this.contentEl.createEl("p", {text:"这条评论将移入当前库的回收站。已有回复会保留。"});
        const actions = this.contentEl.createDiv({cls:"council-actions"});
        const cancel = button(actions, "取消", "cancel-delete-comment", () => this.close());
        button(actions, "确认删除", "confirm-delete-comment", async () => {
            const vault = this.app.vault;
            checkCommentFile(vault, this.commentsPath, this.note);
            await vault.trash(this.note.file, false);
            this.close();
            new Notice("评论已移入当前库的回收站");
        }, "mod-warning");
        cancel.focus();
    }
    onClose() { this.contentEl.empty(); }
}

class SectionHistoryModal extends Modal {
    constructor(view, timeline, section) {
        super(view.app);
        this.historyTools = view.historyTools;
        this.tableTools = view.tableTools;
        this.timeline = timeline;
        this.section = section;
        this.renderer = new Component();
        this.scope.register(["Mod"], "f", () => { this.find.open(); return false; });
    }
    onOpen() {
        this.modalEl.addClass("council-section-modal");
        this.find = new ReaderFind(this.modalEl, () => ({root:this.contentEl, scroller:this.contentEl}),
            "查找已展开的章节和修改", () => this.find.close());
        this.contentEl.before(this.find.bar);
        this.renderer.load();
        if (this.section) this.showSection(this.section);
        else this.showDeleted();
    }
    onClose() { this.find.close(); this.renderer.unload(); this.contentEl.empty(); }
    async renderPassage(parent, text, section, version, comparison = false) {
        const body = parent.createDiv({cls:"markdown-rendered council-history-text"});
        try {
            const fragment = this.historyTools.previewMarkdown(text, section.body, comparison);
            const markdown = this.historyTools.withFootnotes(fragment, version.footnotes);
            await MarkdownRenderer.render(this.app, markdown, body, version.path, this.renderer);
            if (!body.textContent.trim()) body.createDiv({cls:"council-value", text:text || "此版只有章节标题。"});
            this.linkFootnotes(body, version.footnotes);
            for (const marker of body.querySelectorAll("thead .council-column-context")) {
                marker.closest("thead").classList.add("council-history-context");
                marker.remove();
            }
            for (const input of body.querySelectorAll("input,textarea,select")) input.disabled = true;
            for (const editable of body.querySelectorAll("[contenteditable]")) editable.contentEditable = "false";
            const cleanup = this.tableTools.enableTables(body, setIcon);
            if (cleanup) this.renderer.register(cleanup);
            return body;
        } catch (error) { body.setText(error.message); return null; }
    }
    async renderChange(parent, block, event) {
        const hunk = parent.createDiv({cls:"council-section-change"});
        const renderSide = (side, label, section, version) => {
            if (!block[side]) return null;
            const part = hunk.createDiv({cls:"council-change-" + side});
            part.createEl("small", {text:label});
            return this.renderPassage(part, block[side], section, version, true);
        };
        const [before, after] = await Promise.all([
            renderSide("before", "原文", event.before, event.previous),
            renderSide("after", "修订后", event.after, event.version)
        ]);
        if (hunk.isConnected && (!block.before || before) && (!block.after || after))
            this.historyTools.markRevisions(before, after, event.previous.footnotes, event.version.footnotes);
    }
    linkFootnotes(body, footnotes) {
        const list = body.querySelector(":scope > .footnotes");
        if (!list) return;
        const items = new Map([...list.querySelectorAll(":scope > ol > li[id]")].map(li => [li.id, li]));
        const references = [];
        for (const link of body.querySelectorAll("sup.footnote-ref a[data-footref]")) {
            const id = link.dataset.footref;
            const note = items.get(link.getAttribute("href")?.slice(1));
            if (!note) continue;
            const number = footnotes.get(id)?.number || Number(note.getAttribute("value")) || references.length + 1;
            const button = body.ownerDocument.createElement("button");
            button.className = "council-history-footnote";
            button.type = "button";
            button.textContent = "[" + number + "]";
            button.dataset.councilAction = "history-footnote";
            button.dataset.footref = id;
            button.setAttribute("aria-label", "查看第 " + number + " 条出处");
            button.setAttribute("aria-expanded", "false");
            button.setAttribute("aria-controls", note.id);
            note.value = number;
            link.replaceWith(button);
            references.push({button, note});
        }
        if (!references.length) return;
        list.addClass("council-history-citations");
        list.hidden = true;
        for (const {button, note} of references) {
            button.onclick = () => {
                const show = button.getAttribute("aria-expanded") !== "true";
                for (const ref of references) ref.button.setAttribute("aria-expanded", "false");
                button.setAttribute("aria-expanded", String(show));
                for (const item of items.values()) item.hidden = item !== note;
                list.hidden = !show;
            };
        }
        for (const back of list.querySelectorAll(".footnote-backref")) back.remove();
    }
    showDeleted() {
        this.titleEl.setText("已删除章节");
        this.contentEl.empty();
        if (!this.timeline.deleted.length)
            this.contentEl.createEl("p", {text:"截至所读版本，没有已删除章节。"});
        for (const history of this.timeline.deleted) {
            const event = history.events.at(-1);
            const row = this.contentEl.createDiv({cls:"council-deleted-section"});
            button(row, history.last.path, "open-deleted-section", () => this.showSection(history, true));
            row.createEl("small", {text:event.kind === "删除" ? event.version.edition + " 删除" : "见于 " + event.previous.edition});
        }
    }
    showSection(history, fromDeleted = false) {
        this.contentEl.empty();
        this.titleEl.setText(history.last.title + " · 章节历史");
        if (fromDeleted) button(this.contentEl, "返回已删除章节", "back-to-deleted", () => this.showDeleted());
        if (this.timeline.unordered) this.contentEl.createEl("p", {cls:"council-status",
            text:"部分早期稿件没有版次顺序。「版本对照」直接比较标明的两稿。"});
        let newest = true;
        for (const event of [...history.events].reverse()) {
            const detail = this.contentEl.createEl("details", {cls:"council-history-edition"});
            const label = event.kind === "版本对照" ? event.previous.edition + " 与 " + event.version.edition :
                event.previous ? event.previous.edition + " → " + event.version.edition : event.version.edition;
            detail.createEl("summary", {text:event.kind + " · " + label});
            let filled = false;
            const populate = () => {
                if (filled) return;
                filled = true;
                if (event.kind === "改名" || event.kind === "移动") {
                    const path = detail.createEl("p");
                    const before = path.createSpan({text:event.before.path});
                    path.append(" → ");
                    const after = path.createSpan({text:event.after.path});
                    this.historyTools.markRevisions(before, after);
                }
                if (event.before && event.after) {
                    const blocks = this.historyTools.changes(event.before.body, event.after.body);
                    for (const block of blocks) void this.renderChange(detail, block, event);
                    if (!blocks.length && event.kind === "修改")
                        detail.createEl("p", {text:"此处调整了排版。可展开本版章节阅读。"});
                }
                const section = event.after || event.before;
                const version = event.after ? event.version : event.previous;
                const whole = detail.createEl("details");
                whole.createEl("summary", {text:event.after ? "阅读此版章节" : "阅读删除前的章节"});
                let rendered = false;
                whole.ontoggle = async () => {
                    if (!whole.open || rendered) return;
                    rendered = true;
                    const body = await this.renderPassage(whole, section.body, section, version);
                    if (event.kind === "删除") this.historyTools.markRevisions(body, null, version.footnotes);
                    if (event.previous && (event.kind === "新增" || event.kind === "恢复"))
                        this.historyTools.markRevisions(null, body, undefined, version.footnotes);
                };
                if (!event.before || !event.after) whole.open = true;
            };
            detail.ontoggle = () => { if (detail.open) populate(); };
            if (newest) { detail.open = true; populate(); newest = false; }
        }
    }
}

class ReviewView extends FileView {
    constructor(leaf, historyTools, annotationTools, tableTools) {
        super(leaf);
        this.historyTools = historyTools;
        this.annotationTools = annotationTools;
        this.tableTools = tableTools;
        this.scope = new Scope(this.app.scope);
        this.scope.register(["Mod"], "f", () => {
            if (!this.find) return;
            this.showFind();
            return false;
        });
    }
    getViewType() { return PROTOCOL_VIEW; }
    getDisplayText() {
        if (this.file?.path.startsWith(PROTOCOL_HISTORY + "/"))
            return "历史版本 · " + (this.reviewed?.edition ||
                this.app.metadataCache.getFileCache(this.file)?.frontmatter?.protocol_edition || "科研方案");
        return this.file?.basename || "科研方案";
    }
    getIcon() { return "book-open"; }
    async onOpen() {
        this.contentEl.addClass("council-protocol");
        const changed = file => this.refreshFile(file.path);
        for (const event of ["create", "modify", "delete"])
            this.registerEvent(this.app.vault.on(event, changed));
        this.registerEvent(this.app.vault.on("rename", (file, oldPath) => {
            this.refreshFile(oldPath);
            this.refreshFile(file.path);
        }));
        this.registerEvent(this.app.metadataCache.on("changed", file => {
            if (file.path === this.file?.path || (this.reviewed &&
                file.path.startsWith(PROTOCOL_HISTORY + "/" + this.reviewed.id + "/"))) this.historyTask = null;
        }));
    }
    refreshFile(filePath) {
        if (this.reviewed && filePath.startsWith(PROTOCOL_HISTORY + "/" + this.reviewed.id + "/"))
            this.historyTask = null;
        if (filePath === this.file?.path) void this.display(this.file);
        else if (this.reviewed && filePath.startsWith(this.reviewed.commentsPath + "/"))
            void this.loadComments();
    }
    async onLoadFile(file) { await this.display(file); }
    async onUnloadFile() {
        this.find?.close();
        this.find = null;
        this.sidebar?.dispose();
        this.sidebar = null;
        this.annotations = null;
        this.renderTicket = null;
        this.reviewed = null;
        this.historyTask = null;
        if (this.renderer) { this.removeChild(this.renderer); this.renderer = null; }
        this.contentEl.empty();
    }
    async display(file) {
        const ticket = this.renderTicket = Symbol();
        try {
            const source = await this.app.vault.read(file);
            if (this.renderTicket !== ticket) return;
            const {properties, body} = readReviewNote(source);
            const discussion = discussions.topic(file.path);
            const id = discussion ? properties.council_discussion : properties.council_protocol;
            const edition = discussion ? "讨论稿 · " + discussion.title : properties.protocol_edition;
            if (discussion) {
                if (typeof id !== "string" || !/^d-[0-9a-f]{32}$/.test(id))
                    throw Error("这份讨论稿缺少有效的讨论编号。");
            } else if (typeof id !== "string" || !/^[a-z0-9][a-z0-9_-]{0,95}$/.test(id) ||
                typeof edition !== "string" || !edition.trim())
                throw Error("此方案缺少可用于关联评论的方案编号或审阅版本。");
            if (this.renderer) this.removeChild(this.renderer);
            this.renderer = this.addChild(new Component());
            const previous = this.reviewed?.id === id && this.reviewed.file === file ? this.sidebar : null;
            const scrollTop = previous?.reader.scrollTop || 0;
            const editorFocused = previous?.editor.contains(this.contentEl.ownerDocument.activeElement);
            this.sidebar?.dispose();
            this.sidebar = null;
            const reviewed = this.reviewed = {id, edition, discussion, file,
                commentsPath:discussion ? discussion.folder + "/评论" : PROTOCOL_COMMENTS + "/" + id,
                whole:discussion ? "整篇讨论" : "整篇方案", hash:crypto.createHash("sha256").update(source).digest("hex")};
            this.historyTask = null;
            this.annotations = null;
            this.contentEl.empty();
            const controls = this.contentEl.createDiv({cls:"council-protocol-controls"});
            if (discussion) {
                button(controls, "讨论区", "discussions", () => discussions.openBoard(this.app));
                controls.createSpan({cls:"council-status", text:discussion.project + " · 讨论稿"});
            } else controls.createSpan({cls:"council-status",
                text:(file.path.startsWith(PROTOCOL_HISTORY + "/") ? "历史版本 · " : "") + edition + " · 只读"});
            const article = this.contentEl.createEl("article", {cls:"council-protocol-article markdown-rendered"});
            const search = button(controls, "查找", "find", () => this.showFind());
            search.title = "查找 · " + (process.platform === "darwin" ? "⌘F" : "Ctrl+F");
            search.onmousedown = event => event.preventDefault();
            const headingNodes = () => Array.from(article.querySelectorAll("h1,h2,h3,h4,h5,h6"));
            const add = button(controls, "添加评论", "add-comment", () => {
                const headings = headingNodes();
                const passage = this.annotationTools.selectedPassage(article, this.tableTools.originalRows, reviewed.whole);
                const anchor = {quote:"", section:reviewed.whole, ...passage};
                this.writeComment(reviewed, headings.map(h => h.textContent), anchor);
            }, "mod-cta");
            add.onmousedown = event => event.preventDefault();
            const jump = target => target?.scrollIntoView();
            this.sidebar = new CommentSidebar(this.contentEl, controls, article, previous);
            this.commentList = this.sidebar.list;
            this.setupFind(article, search);
            const origin = this.sidebar.editor.querySelector(".council-editor-edition");
            if (origin) {
                const changed = origin.dataset.hash !== reviewed.hash;
                origin.setText((changed ? "正文已更新，留言仍归属 · " : "留言归属 · ") + origin.dataset.edition);
                origin.classList.toggle("is-earlier", changed);
            }
            if (editorFocused) this.sidebar.editor.querySelector("textarea")?.focus({preventScroll:true});
            if (discussion) {
                button(controls, "编辑正文", "edit-discussion", () => new discussions.DraftModal(this.app, reviewed, body).open());
                button(controls, "丢弃", "discard-discussion", () => new discussions.DiscardModal(this, reviewed).open());
            } else {
                button(controls, "历史版本", "edition-history", () => new EditionBrowser(this, "").open());
                this.deletedButton = button(controls, "已删除章节", "deleted-sections", async () => {
                    const history = await this.sectionHistory();
                    if (this.reviewed === reviewed) new SectionHistoryModal(this, history).open();
                });
            }
            await MarkdownRenderer.render(this.app, body, article, file.path, this.renderer);
            if (this.renderTicket !== ticket) return;
            if (discussion && !article.querySelector("h1")) {
                const title = article.createEl("h1", {text:discussion.title});
                article.prepend(title);
            }
            for (const input of article.querySelectorAll("input, textarea, select")) input.disabled = true;
            for (const editable of article.querySelectorAll("[contenteditable]")) editable.contentEditable = "false";
            const headings = headingNodes().filter(h => h.tagName === "H2" || h.tagName === "H3");
            if (headings.length) {
                const select = controls.createEl("select", {attr:{"aria-label":"跳转章节"}});
                select.createEl("option", {text:"跳转章节", attr:{value:""}});
                headings.forEach((h, index) => select.createEl("option", {text:h.textContent, attr:{value:String(index)}}));
                select.onchange = () => { jump(headings[select.value]); select.value = ""; };
            }
            const occurrences = new Map();
            const outline = headingNodes().filter(h => !h.closest(".internal-embed"));
            const progress = discussion && discussions.readingProgress(controls, article, outline, reviewed, jump);
            for (const [index, h] of outline.entries()) {
                if (index === 0 && h.tagName === "H1") continue;
                const row = h.ownerDocument.createElement("div");
                row.className = "council-section-heading";
                h.before(row); row.append(h);
                button(row, "评论本节", "comment-section", () => {
                    const anchor = {quote:"", section:h.textContent};
                    this.writeComment(reviewed, headingNodes().map(n => n.textContent), anchor);
                });
                if (discussion) {
                    progress.get(h)?.(row);
                    continue;
                }
                const level = Number(h.tagName.slice(1)), name = this.historyTools.headingName(h.dataset.heading || h.textContent);
                const key = JSON.stringify([level, name]), occurrence = occurrences.get(key) || 0;
                occurrences.set(key, occurrence + 1);
                button(row, "章节历史", "section-history", async () => {
                    const history = await this.sectionHistory();
                    if (this.reviewed !== reviewed) return;
                    const section = [...history.active.keys()].filter(s => s.level === level && s.name === name)[occurrence];
                    if (!section) throw Error("Obsidian 正在更新本章的目录，请稍后重试。");
                    new SectionHistoryModal(this, history, history.active.get(section)).open();
                });
            }
            const cleanup = this.tableTools.enableTables(article, setIcon);
            if (cleanup) this.renderer.register(cleanup);
            if (scrollTop) this.sidebar.reader.scrollTop = scrollTop;
            this.annotations = new this.annotationTools.ProtocolAnnotations(article, this.tableTools.originalRows, this.sidebar);
            await this.loadComments();
        } catch (error) {
            if (this.renderTicket !== ticket) return;
            this.reviewed = null;
            this.find?.close();
            this.find = null;
            this.sidebar?.dispose();
            this.sidebar = null;
            this.contentEl.empty();
            this.contentEl.createEl("p", {text:error.message, attr:{role:"alert"}});
        }
    }
    setupFind(article, trigger) {
        const side = this.sidebar;
        let restore;
        const reset = () => {
            if (restore) {
                side.mode.value = restore.mode;
                side.expanded = restore.expanded;
                side.position();
                restore = null;
            }
        };
        const find = this.find = new ReaderFind(this.contentEl, () => {
            if (where.value === "comments") {
                if (!restore) {
                    restore = {mode:side.mode.value, expanded:side.expanded};
                    side.mode.value = "list";
                    side.expanded = true;
                    side.position();
                }
                return {root:side.list, scroller:side.scroller};
            }
            return {root:article, scroller:side.reader};
        }, "查找文字", () => {
            find.close();
            reset();
            where.value = "article";
            trigger.focus({preventScroll:true});
        });
        this.renderer.register(() => { find.close(); if (this.find === find) this.find = null; });
        const where = find.bar.createEl("select", {attr:{"aria-label":"查找范围"}});
        where.createEl("option", {text:"正文", attr:{value:"article"}});
        where.createEl("option", {text:"评论", attr:{value:"comments"}});
        where.onchange = () => { reset(); find.open(); };
        find.bar.prepend(where);
        if (!this.reviewed.discussion) {
            const versions = button(find.bar, "查找版本变更", "find-changes",
                () => new EditionBrowser(this, find.input.value).open());
            find.dismiss.before(versions);
        }
        side.layout.before(find.bar);
    }
    showFind() {
        const selection = this.contentEl.ownerDocument.getSelection();
        const selected = selection && !selection.isCollapsed && this.contentEl.contains(selection.anchorNode) &&
            !this.find.bar.contains(selection.anchorNode) ? selection.toString().trim() : "";
        if (selected && this.find.bar.hidden && this.sidebar.list.contains(selection.anchorNode))
            this.find.bar.querySelector("select").value = "comments";
        this.find.open(selected && selected.length <= 200 ? selected : undefined);
    }
    async openEdition(version) {
        const {workspace, vault} = this.app;
        const file = vault.getAbstractFileByPath(version.path);
        if (!file || crypto.createHash("sha256").update(await vault.read(file)).digest("hex") !== version.hash)
            throw Error("稿件已经更新，请重新打开历史版本。");
        const existing = workspace.getLeavesOfType(PROTOCOL_VIEW).find(l => l.view.file === file);
        if (existing) {
            await workspace.revealLeaf(existing);
            return existing;
        }
        const leaf = workspace.getLeaf("tab");
        await leaf.setViewState({type:PROTOCOL_VIEW, state:{file:file.path}, active:true});
        return leaf;
    }
    async sectionHistory() {
        if (this.historyTask) return this.historyTask;
        const reviewed = this.reviewed;
        const task = this.historyTask = this.readEditions(reviewed).then(this.historyTools.timeline);
        try {
            const timeline = await task;
            if (this.historyTask === task) this.deletedButton.setText("已删除章节（" + timeline.deleted.length + "）");
            return timeline;
        } catch (error) {
            if (this.historyTask === task) this.historyTask = null;
            throw error;
        }
    }
    async readEditions(reviewed, browse = false) {
        const {vault, metadataCache} = this.app;
        const {file} = reviewed;
        const directory = PROTOCOL_HISTORY + "/" + reviewed.id;
        // Chapter history ends at the edition being read. The whole-document browser
        // can also return from an archived copy to the current published manuscript.
        let head = file;
        if (browse && file.path.startsWith(directory + "/")) {
            const live = vault.getMarkdownFiles().filter(note => /^Protocols\/[^/]+\/[^/]+\.md$/.test(note.path) &&
                !note.path.startsWith("Protocols/维护资料/") &&
                metadataCache.getFileCache(note)?.frontmatter?.council_protocol === reviewed.id);
            if (live.length === 1) head = live[0];
        }
        const folder = vault.getAbstractFileByPath(directory);
        const oldFiles = (folder?.children || []).filter(f => f.extension === "md" && /^[a-f0-9]{64}$/.test(f.basename));
        const path = directory + "/版本关系.json";
        const parents = await vault.adapter.exists(path) ? JSON.parse(await vault.adapter.read(path)) : {};
        if (parents === null || Array.isArray(parents) || typeof parents !== "object" ||
            Object.entries(parents).some(([k,v]) => !/^[0-9a-f]{64}$/.test(k) || (v !== null && !/^[0-9a-f]{64}$/.test(v))))
            throw Error("版本关系文件尚未完整同步。");
        const records = await Promise.all([...new Set([head, file, ...oldFiles])].map(async note => {
            const raw = await vault.read(note);
            const hash = crypto.createHash("sha256").update(raw).digest("hex");
            if ((note === file && reviewed.hash !== hash) || (note.path.startsWith(directory + "/") && note.basename !== hash))
                throw Error("版本原文正在同步或已经改变，请重新打开审阅稿。");
            const {properties, body} = readReviewNote(raw);
            if (properties.council_protocol !== reviewed.id || typeof properties.protocol_edition !== "string")
                throw Error("历史原稿的方案编号或版次不一致。");
            if (browse) return {hash, path:note.path, edition:properties.protocol_edition, body};
            let cache = metadataCache.getFileCache(note);
            const indexed = () => cache?.frontmatter?.council_protocol === reviewed.id &&
                cache.frontmatter.protocol_edition === properties.protocol_edition;
            for (let attempt = 0; !indexed() && attempt < 40; attempt++) {
                await new Promise(resolve => setTimeout(resolve, 50));
                cache = metadataCache.getFileCache(note);
            }
            if (!indexed()) throw Error("Obsidian 正在索引历史原稿，请稍后重试。");
            return {hash, path:note.path, edition:properties.protocol_edition,
                footnotes:this.historyTools.footnoteIndex(raw, cache.footnotes || [], cache.footnoteRefs || []),
                sections:this.historyTools.outline(raw, cache.headings || [])};
        }));
        const byHash = new Map(records.map(record => [record.hash, record]));
        const archived = head.path.startsWith(directory + "/");
        const ordered = this.historyTools.orderEditions(records[0], byHash, parents, archived);
        return {...ordered, current:archived ? null : records[0]};
    }
    writeComment(reviewed, headings, anchor, parent = null) {
        this.sidebar.compose(host => {
            commentForm(host, this.app.vault, reviewed, headings, anchor, parent, saved => {
                host.empty();
                if (saved && this.sidebar?.editor === host && (reviewed.discussion || this.reviewed.hash === reviewed.hash))
                    this.sidebar.saved(saved);
            });
        });
    }
    renderComment(container, reviewed, note, nested) {
        const {properties, body} = note;
        const entry = container.createDiv({cls:nested ? "council-protocol-reply" : "council-protocol-comment",
            attr:{"data-comment-id":note.id}});
        if (!nested) {
            const earlier = properties.content_sha256 !== reviewed.hash;
            const origin = reviewed.discussion ? (earlier ? "此前的讨论稿" : "") : properties.protocol_edition;
            entry.createEl("strong", {text:[origin, properties.section].filter(Boolean).join(" · ")});
            const mark = this.sidebar.marks.get(note.id)?.[0];
            if (mark) button(entry, "定位原文", "locate-comment", () => {
                this.sidebar.select(note.id, true);
                mark.focus({preventScroll:true});
            });
            else if (properties.quote || properties.section !== reviewed.whole)
                entry.createEl("small", {cls:"council-status", text:"原文已改或无法唯一定位"});
            if (properties.reply_to) entry.createEl("small", {cls:"council-status", text:"原评论暂不可用"});
            if (properties.quote) entry.createEl("blockquote", {cls:"council-value", text:properties.quote});
        }
        const author = properties.author === "codex" ? "Codex" : "研究者";
        const created = new Date(properties.created);
        entry.createEl("small", {cls:"council-comment-author", text: Number.isFinite(created.getTime())
            ? author + " · " + created.toLocaleString() : author});
        entry.createEl("p", {cls:"council-value", text:body.trim()});
        const actions = entry.createDiv({cls:"council-actions"});
        button(actions, "回复", "reply-comment", () => {
            const edition = {...reviewed, hash:properties.content_sha256};
            this.writeComment(edition, [], properties, note);
        });
        button(actions, "删除", "delete-comment", () => new DeleteCommentModal(this.app, reviewed.commentsPath, note).open());
        return entry;
    }
    async loadComments() {
        const reviewed = this.reviewed;
        if (!reviewed || !this.annotations) return;
        const ticket = this.commentTicket = Symbol();
        const folder = this.app.vault.getAbstractFileByPath(reviewed.commentsPath);
        const files = (folder?.children || []).filter(file => file.extension === "md");
        try {
            const all = await Promise.all(files.map(async file => ({
                file, id:file.basename, ...readReviewNote(await this.app.vault.read(file))
            })));
            if (reviewed !== this.reviewed || this.commentTicket !== ticket) return;
            const notes = all.filter(({properties:p}) => reviewed.discussion ? p.council_discussion === reviewed.id :
                p.council_protocol === reviewed.id && p.protocol_edition === reviewed.edition && p.content_sha256 === reviewed.hash);
            this.sidebar.startRefresh();
            this.commentList.empty();
            if (!notes.length) this.commentList.createEl("p", {cls:"council-status", text:"选中原句后可添加评论，也可以对" + reviewed.whole + "或一个章节留言。"});
            notes.sort((a,b) => new Date(a.properties.created) - new Date(b.properties.created) ||
                a.id.localeCompare(b.id));
            const children = new Map(notes.map(note => [note.id, []]));
            const roots = [];
            for (const note of notes) (children.get(note.properties.reply_to) || roots).push(note);
            this.annotations.update(roots, reviewed.discussion ? reviewed.hash : null);
            const pending = roots.map(note => ({note, parent:this.commentList})).reverse();
            let count = 0;
            while (pending.length) {
                const {note, parent} = pending.pop();
                const entry = this.renderComment(parent, reviewed, note, parent !== this.commentList);
                count++;
                const replies = children.get(note.id);
                for (let i = replies.length-1; i >= 0; i--) pending.push({note:replies[i], parent:entry});
            }
            if (count !== notes.length)
                this.commentList.createEl("p", {attr:{role:"alert"}, text:"部分评论存在循环回复关系，无法显示。"});
            this.sidebar.update(notes.length);
        } catch (error) {
            if (reviewed === this.reviewed && this.commentTicket === ticket) {
                this.sidebar?.startRefresh();
                this.commentList.empty();
                this.commentList.createEl("p", {attr:{role:"alert"}, text:"无法读取审阅评论 · " + error.message});
                this.sidebar?.update(0);
            }
        }
    }
}

class DiscussionView extends ReviewView {
    getViewType() { return discussions.VIEW; }
    getDisplayText() { return discussions.topic(this.file?.path)?.title || "讨论稿"; }
    getIcon() { return "messages-square"; }
}

module.exports = class CouncilStandards extends Plugin {
    idOf(file) {
        if (!file || !file.path.startsWith("Standards/") || file.extension !== "md") return null;
        if (file.path.startsWith("Standards/维护资料/") && !file.path.startsWith(REVIEW_FOLDER) &&
            !file.path.startsWith("Standards/维护资料/已停用工作稿/")) return null;
        const props=this.app.metadataCache.getFileCache(file)?.frontmatter;
        return props?.["规范编号"] || props?.council_id || file.basename.match(/（([A-Za-z0-9_.-]+)）$/u)?.[1] ||
            (props && Object.hasOwn(props,"启用") ? file.path : null);
    }
    async standardId(id) {
        if (id.startsWith("Standards/")) {
            const file=this.app.vault.getAbstractFileByPath(id);
            const raw=await this.app.vault.cachedRead(file);
            id=raw.match(/%% council-standard ([A-Za-z0-9_.-]+) [0-9a-f]{64} %%\s*$/u)?.[1];
            if (!id) throw new Error("找不到这条规范的标识");
        }
        return id;
    }
    async show(id, page="review") {
        const view = this.app.workspace.getActiveViewOfType(MarkdownView);
        if (view?.file && !view.file.path.startsWith(REVIEW_FOLDER) && this.idOf(view.file) === id) await view.save();
        const status = await runLocal(this.app, {action:"status", id:await this.standardId(id)});
        new StandardModal(this, status, page).open();
    }
    async contracts() {
        new ContractModal(this,await runLocal(this.app,{action:"projects"})).open();
    }
    async overview() { await this.app.workspace.openLinkText(BASE, "", false); }
    async displayStandard(pane, page = "auto", refresh = false) {
        if (refresh && (pane.dirty || pane.loading)) return;
        const request = ++pane.request;
        pane.loading = true;
        const stillOpen = () => this.panes.get(pane.view) === pane && pane.view.file?.path === pane.path &&
            request === pane.request;
        try {
            const status = await runLocal(this.app, {action:"status", id:await this.standardId(pane.id)});
            if (!stillOpen() || (refresh && (pane.dirty || pane.token === status.token))) return;
            pane.page = page;
            pane.token = status.token;
            pane.reviewPath = status.review_path;
            pane.dirty = false;
            if (pane.workingActions) {
                pane.workingActions.empty();
                const review = pendingReview(status);
                if (review) {
                    const form = new StandardForm(this, pane.workingActions, status, () => this.displayStandard(pane));
                    form.confirmation(review, () => pane.view.save());
                }
                return;
            }
            pane.view.contentEl.addClass("council-review-open");
            pane.host.empty();
            const form = pane.host.createDiv({cls:"council-review-form"});
            new StandardForm(this, form, status, next => this.displayStandard(pane, next),
                dirty => { pane.dirty = dirty; }).render(page);
            const links = form.createDiv({cls:"council-note-links"});
            for (const [label, action, target] of [["工作稿", "open-draft", status.draft_path],
                ["确认原文", "open-snapshot", status.snapshot], ["规范总览", "overview", BASE]]) {
                if (target) button(links, label, action, () => this.app.workspace.openLinkText(target, pane.path, false));
            }
        } catch (error) {
            if (!stillOpen() || refresh || pane.workingActions) return;
            pane.view.contentEl.removeClass("council-review-open");
            pane.host.empty();
            pane.host.createSpan({text:error.message, attr:{role:"alert"}});
            button(pane.host, "重新打开表单", "retry", () => this.displayStandard(pane, page));
        } finally {
            if (stillOpen()) pane.loading = false;
        }
    }
    removePane(pane) {
        pane.host.remove();
        for (const item of pane.toolbar) item.remove();
        pane.view.contentEl.removeClass("council-review-open", "council-working-open");
        this.panes.delete(pane.view);
    }
    updatePanes() {
        const views = new Set(this.app.workspace.getLeavesOfType("markdown").map(leaf => leaf.view));
        for (const pane of this.panes.values()) {
            if (!views.has(pane.view) || pane.view.file?.path !== pane.path || pane.host.parentElement !== pane.view.contentEl)
                this.removePane(pane);
        }
        for (const view of views) {
            if (!(view instanceof MarkdownView) || this.panes.has(view)) continue;
            const path = view.file?.path;
            const type = path === discussions.HOME ? discussions.HOME_VIEW :
                discussions.topic(path) ? discussions.VIEW : isProtocol(path) ? PROTOCOL_VIEW : null;
            if (type) {
                if (!this.openingReviews.has(view)) {
                    this.openingReviews.add(view);
                    void view.leaf.setViewState({type, state:{file:path}})
                        .catch(error => new Notice(error.message, 9000))
                        .finally(() => this.openingReviews.delete(view));
                }
                continue;
            }
            const id = this.idOf(view.file);
            const contract = view.file?.path === CONTRACT_PAGE;
            if (!id && !contract) continue;
            const review = view.file.path.startsWith(REVIEW_FOLDER);
            const host = view.contentEl.createDiv({cls:review ? "council-review-panel" : "council-note-controls"});
            view.contentEl.prepend(host);
            const pane = {view, host, id, path:view.file.path, toolbar:[], page:"auto", request:0, token:null, dirty:false, loading:false};
            this.panes.set(view, pane);
            if (contract) {
                pane.toolbar.push(view.addAction("folder-search", "查看项目证据契约", () => this.contracts().catch(e => new Notice(e.message))));
                button(host, "查看项目证据契约", "projects", () => this.contracts());
                view.contentEl.addClass("council-working-open");
                continue;
            }
            for (const [page,icon,label] of [["edit","sliders-horizontal","可视化编辑规范"],["review","list-checks","审阅、停用或恢复规范"]]) {
                pane.toolbar.push(view.addAction(icon, label, () => this.show(id, page).catch(error => new Notice(error.message))));
            }
            if (review) {
                host.setText("正在载入规范…");
            } else {
                view.contentEl.addClass("council-working-open");
                pane.workingActions = host.createDiv({cls:"council-working-confirm"});
                button(host, "编辑规范", "open-editor", () => this.show(id, "edit"));
                button(host, "审阅修改", "open-review", () => this.show(id, "review"));
            }
            void this.displayStandard(pane);
        }
    }
    onload() {
        this.panes = new Map();
        this.openingReviews = new WeakSet();
        this.registerView(discussions.HOME_VIEW, leaf => new discussions.Board(leaf));
        this.registerView(discussions.VIEW, leaf => new DiscussionView(leaf, historyTools, annotationTools, tableTools));
        this.registerView(PROTOCOL_VIEW, leaf => new ReviewView(leaf, historyTools, annotationTools, tableTools));
        this.registerMarkdownPostProcessor((el, ctx) => {
            if (el.closest(".council-protocol-article,.council-history-text,.cm-editor")) return;
            const cleanup = tableTools.enableTables(el, setIcon);
            if (cleanup) {
                const child = new MarkdownRenderChild(el);
                child.register(cleanup);
                ctx.addChild(child);
            }
        });
        const openDiscussions = () => discussions.openBoard(this.app).catch(e => new Notice(e.message, 9000));
        this.addRibbonIcon("messages-square", "Accrelith 讨论区", openDiscussions);
        this.addCommand({id:"discussions", name:"打开讨论区", callback:openDiscussions});
        this.addCommand({id:"new-discussion", name:"新建讨论", callback:() => new discussions.DraftModal(this.app).open()});
        this.addRibbonIcon("table-2","Accrelith 规范总览",()=>this.overview());
        this.addCommand({id:"contracts",name:"查看项目证据契约",callback:()=>this.contracts().catch(e=>new Notice(e.message))});
        this.addCommand({id:"overview",name:"打开规范总览",callback:()=>this.overview()});
        for (const [page,name] of [["edit","可视化编辑当前规范"],["review","审阅当前规范、停用或恢复"]])
            this.addCommand({id:page,name,checkCallback:checking=>{
                const id = this.idOf(this.app.workspace.getActiveFile());
                if (!id) return false;
                if (!checking) this.show(id,page).catch(err=>new Notice(err.message,9000));
                return true;
            }});
        this.registerEvent(this.app.workspace.on("file-menu",(menu,file)=>{
            const id = this.idOf(file);
            if (id) for (const [page,name] of [["edit","Accrelith · 可视化编辑"],["review","Accrelith · 审阅或停用"]])
                menu.addItem(item=>item.setTitle(name).onClick(()=>this.show(id,page).catch(err=>new Notice(err.message))));
        }));
        const update = () => this.updatePanes();
        this.registerEvent(this.app.workspace.on("file-open", update));
        this.registerEvent(this.app.workspace.on("layout-change", update));
        this.registerEvent(this.app.metadataCache.on("changed", file => {
            if (!file.path.startsWith("Standards/")) return;
            update();
            for (const pane of this.panes.values()) {
                if (pane.id && (pane.path === file.path || pane.reviewPath === file.path))
                    void this.displayStandard(pane, pane.page, true);
            }
        }));
        this.app.workspace.onLayoutReady(update);
    }
    onunload() {
        for (const pane of this.panes.values()) this.removePane(pane);
    }
};
