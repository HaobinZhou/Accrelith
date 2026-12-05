const { Plugin, Modal, Notice, MarkdownView, FileView, Component, MarkdownRenderer,
    getFrontMatterInfo, parseYaml, stringifyYaml, TFolder } = require("obsidian");
const { spawn } = require("child_process");
const fs = require("fs");
const os = require("os");
const net = require("net");
const crypto = require("crypto");
const path = require("path");

const BASE = "Standards/规范总览.base";
const REVIEW_FOLDER = "Standards/维护资料/审阅/";
const CONTRACT_PAGE = "Standards/三级 · 项目证据契约/查看项目证据契约.md";
const PROTOCOL_VIEW = "council-protocol-review";
const PROTOCOL_COMMENTS = "Protocols/维护资料/评论";
const PROTOCOL_HISTORY = "Protocols/维护资料/历史版本";
const LEVELS = {required: "强制", default: "默认偏好", advisory: "建议"};
const CATEGORIES = ["通用科研规范", "通用科研规范/数值一致性", "展示与写作规范", "展示与写作规范/表格格式", "通用工作规范"];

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

function button(parent, label, action, handler, cls) {
    const el = parent.createEl("button", {text: label, cls, attr: {"data-council-action": action, type: "button"}});
    el.onclick = async () => {
        el.disabled = true;
        try { await handler(); } catch (error) { new Notice(error.message, 9000); }
        finally { el.disabled = false; }
    };
    return el;
}
function field(parent, label, name, value = "", options = {}) {
    const wrap = parent.createEl("label", {cls:"council-field"});
    wrap.createEl("span", {text:label});
    const input = wrap.createEl(options.choices ? "select" : options.multiline ? "textarea" : "input",
        {attr: {"data-council-field": name}});
    if (options.choices) {
        for (const [id, text] of Object.entries(options.choices)) input.createEl("option", {text, attr:{value:id}});
    }
    if (options.placeholder) input.placeholder = options.placeholder;
    if (options.multiline) input.rows = options.multiline;
    input.value = value || "";
    return input;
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
        if (page === "edit" && !status.problem && status.state !== "已合并") this.editor();
        else if (page === "retire" && status.current?.state === "active") this.retirement();
        else this.review();
    }
    async act(request, message, next) {
        try {
            await runLocal(this.plugin.app, {id:this.status.id, ...request});
        } catch (error) {
            let alert = this.contentEl.querySelector(".council-form-error");
            if (!alert) alert = this.contentEl.createDiv({cls:"council-form-error", attr:{role:"alert"}});
            alert.empty();
            alert.createSpan({text:error.message});
            button(alert, "重新载入工作稿", "reload", () => this.navigate("edit"));
            return;
        }
        new Notice(message);
        await this.navigate(next);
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
        const status=this.status, review=status.review;
        if (review?.modified && status.state!=="已合并") {
            this.contentEl.createEl("h3",{text:"审阅 v"+review.next_version});
            const scope=review.draft.when || {};
            const level=scope.project ? 3 : scope.methods?.length ? 2 : 1;
            if (Math.min(status.level,level)<3) {
                this.contentEl.createEl("h4",{text:"全局规范变更"});
                this.contentEl.createEl("p",{text:"本次适用层级 L"+level+" · "+review.scope.join("；")});
                if (review.proposal_review) {
                    this.contentEl.createEl("p",{text:"现行规范的缺口 · "+review.proposal_review.gap});
                    this.contentEl.createEl("p",{text:"对其他项目的影响 · "+review.proposal_review.impact});
                }
            }
            const current=status.current;
            const original=current?.body || {};
            const diffs=[
                ["启用",current?.state==="active" ? "启用":"停用",review.enabled ? "启用":"停用"],
                ["文字描述",original.requirement,review.draft.requirement],
                ["强度",LEVELS[original.strength],LEVELS[review.draft.strength]],
                ["领域",review.confirmed_category,review.category]
            ];
            let count=0;
            for (const [label,old,next] of diffs) {
                if (old===next) continue;
                count++;
                this.contentEl.createEl("h4",{text:label});
                if (old!=null) this.contentEl.createEl("p",{text:"上次确认\n"+old,cls:"council-value"});
                this.contentEl.createEl("p",{text:"本次工作稿\n"+next,cls:"council-value"});
            }
            if (!count) this.contentEl.createEl("p",{text:"Codex 更新了这条规范的执行设置。"});
            if (status.execution.mode==="required_check") this.contentEl.createEl("p",{text:"交付时须运行此规范已登记的核查工具。"});
            button(this.contentEl,review.enabled?"确认此版本生效":"确认停用","confirm",
                ()=>this.act({action:"confirm",token:review.token},review.enabled?"已确认新版本":"规范已停用"),"mod-cta");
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

function readReviewNote(source) {
    const info = getFrontMatterInfo(source);
    return {properties: info.exists ? parseYaml(info.frontmatter) || {} : {}, body: source.slice(info.contentStart)};
}

async function saveProtocolComment(vault, reviewed, section, quote, comment) {
    const folder = PROTOCOL_COMMENTS + "/" + reviewed.id;
    let partial = "";
    for (const segment of folder.split("/")) {
        partial = partial ? partial + "/" + segment : segment;
        if (!(vault.getAbstractFileByPath(partial) instanceof TFolder)) {
            try { await vault.createFolder(partial); }
            catch (error) { if (!(vault.getAbstractFileByPath(partial) instanceof TFolder)) throw error; }
        }
    }
    const created = new Date().toISOString();
    const metadata = {council_protocol: reviewed.id, protocol_edition: reviewed.edition,
        content_sha256: reviewed.hash, created, section, quote};
    await vault.create(folder + "/" + created.replace(/[:.]/g, "-") + "-" + crypto.randomUUID() + ".md",
        "---\n" + stringifyYaml(metadata).trimEnd() + "\n---\n\n" + comment + "\n");
}

class ProtocolCommentModal extends Modal {
    constructor(view, reviewed, headings, anchor) {
        super(view.app);
        this.reviewed = reviewed;
        this.headings = headings;
        this.anchor = anchor;
    }
    onOpen() {
        this.titleEl.setText("添加评论");
        this.contentEl.createEl("p", {cls:"council-status", text:this.reviewed.edition});
        const {quote, section} = this.anchor;
        const choices = Object.fromEntries(["整篇方案", ...this.headings].map(item => [item, item]));
        const scope = field(this.contentEl, "评论位置", "section", section, {choices});
        if (quote) {
            scope.disabled = true;
            this.contentEl.createEl("blockquote", {cls:"council-value", text:quote});
        }
        const input = field(this.contentEl, "你的评论", "comment", "", {multiline:4});
        const actions = this.contentEl.createDiv({cls:"council-actions"});
        const save = button(actions, "保存评论", "save-comment", async () => {
            const message = input.value.trim();
            if (!message) return;
            await saveProtocolComment(this.app.vault, this.reviewed, scope.value, quote, message);
            this.close();
            new Notice("评论已保存至所读版本");
        }, "mod-cta");
        save.disabled = true;
        input.addEventListener("input", () => { save.disabled = !input.value.trim(); });
        button(actions, "取消", "cancel-comment", () => this.close());
        input.focus();
    }
    onClose() { this.contentEl.empty(); }
}

class SectionHistoryModal extends Modal {
    constructor(view, timeline, section) {
        super(view.app);
        this.historyTools = view.historyTools;
        this.timeline = timeline;
        this.section = section;
        this.renderer = new Component();
    }
    onOpen() {
        this.modalEl.addClass("council-section-modal");
        this.renderer.load();
        if (this.section) this.showSection(this.section);
        else this.showDeleted();
    }
    onClose() { this.renderer.unload(); this.contentEl.empty(); }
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

class ProtocolReviewView extends FileView {
    constructor(leaf, historyTools) { super(leaf); this.historyTools = historyTools; }
    getViewType() { return PROTOCOL_VIEW; }
    getDisplayText() { return this.file?.basename || "科研方案"; }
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
        else if (this.reviewed && filePath.startsWith(PROTOCOL_COMMENTS + "/" + this.reviewed.id + "/"))
            void this.loadComments();
    }
    async onLoadFile(file) { await this.display(file); }
    async onUnloadFile() {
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
            const id = properties.council_protocol, edition = properties.protocol_edition;
            if (typeof id !== "string" || !/^[a-z0-9][a-z0-9_-]{0,95}$/.test(id) ||
                typeof edition !== "string" || !edition.trim())
                throw Error("此方案缺少可用于关联评论的方案编号或审阅版本。");
            if (this.renderer) this.removeChild(this.renderer);
            this.renderer = this.addChild(new Component());
            const reviewed = this.reviewed = {id, edition, hash:crypto.createHash("sha256").update(source).digest("hex")};
            this.historyTask = null;
            this.contentEl.empty();
            const controls = this.contentEl.createDiv({cls:"council-protocol-controls"});
            controls.createSpan({cls:"council-status", text:edition + " · 只读"});
            const article = this.contentEl.createEl("article", {cls:"council-protocol-article markdown-rendered"});
            const headingNodes = () => Array.from(article.querySelectorAll("h1,h2,h3,h4,h5,h6"));
            const add = button(controls, "添加评论", "add-comment", () => {
                const headings = headingNodes();
                const selection = article.ownerDocument.getSelection();
                const range = selection?.rangeCount ? selection.getRangeAt(0) : null;
                const quote = range && article.contains(range.commonAncestorContainer) ? selection.toString().trim() : "";
                const nearest = quote && headings.filter(h => h.contains(range.startContainer) ||
                    (h.compareDocumentPosition(range.startContainer) & Node.DOCUMENT_POSITION_FOLLOWING)).pop();
                const anchor = {quote, section:nearest?.textContent || "整篇方案"};
                new ProtocolCommentModal(this, reviewed, headings.map(h => h.textContent), anchor).open();
            }, "mod-cta");
            add.onmousedown = event => event.preventDefault();
            this.commentList = this.contentEl.createEl("section", {cls:"council-protocol-comments"});
            this.commentButton = button(controls, "查看评论", "read-comments", () => this.commentList.scrollIntoView());
            this.deletedButton = button(controls, "已删除章节", "deleted-sections", async () => {
                const history = await this.sectionHistory();
                if (this.reviewed === reviewed) new SectionHistoryModal(this, history).open();
            });
            await MarkdownRenderer.render(this.app, body, article, file.path, this.renderer);
            if (this.renderTicket !== ticket) return;
            for (const input of article.querySelectorAll("input, textarea, select")) input.disabled = true;
            for (const editable of article.querySelectorAll("[contenteditable]")) editable.contentEditable = "false";
            const headings = headingNodes().filter(h => h.tagName === "H2" || h.tagName === "H3");
            if (headings.length) {
                const select = controls.createEl("select", {attr:{"aria-label":"跳转章节"}});
                select.createEl("option", {text:"跳转章节", attr:{value:""}});
                headings.forEach((h, index) => select.createEl("option", {text:h.textContent, attr:{value:String(index)}}));
                select.onchange = () => { headings[select.value]?.scrollIntoView(); select.value = ""; };
            }
            const occurrences = new Map();
            const outline = headingNodes().filter(h => !h.closest(".internal-embed"));
            for (const [index, h] of outline.entries()) {
                if (index === 0 && h.tagName === "H1") continue;
                const level = Number(h.tagName.slice(1)), name = this.historyTools.headingName(h.dataset.heading || h.textContent);
                const key = JSON.stringify([level, name]), occurrence = occurrences.get(key) || 0;
                occurrences.set(key, occurrence + 1);
                const row = h.ownerDocument.createElement("div");
                row.className = "council-section-heading";
                h.before(row); row.append(h);
                button(row, "章节历史", "section-history", async () => {
                    const history = await this.sectionHistory();
                    if (this.reviewed !== reviewed) return;
                    const section = [...history.active.keys()].filter(s => s.level === level && s.name === name)[occurrence];
                    if (!section) throw Error("Obsidian 正在更新本章的目录，请稍后重试。");
                    new SectionHistoryModal(this, history, history.active.get(section)).open();
                });
            }
            await this.loadComments();
        } catch (error) {
            if (this.renderTicket !== ticket) return;
            this.reviewed = null;
            this.contentEl.empty();
            this.contentEl.createEl("p", {text:error.message, attr:{role:"alert"}});
        }
    }
    async sectionHistory() {
        if (this.historyTask) return this.historyTask;
        const reviewed = this.reviewed;
        const task = this.historyTask = this.readSectionHistory(reviewed, this.file);
        try {
            const timeline = await task;
            if (this.historyTask === task) this.deletedButton.setText("已删除章节（" + timeline.deleted.length + "）");
            return timeline;
        } catch (error) {
            if (this.historyTask === task) this.historyTask = null;
            throw error;
        }
    }
    async readSectionHistory(reviewed, file) {
        const {vault, metadataCache} = this.app;
        const directory = PROTOCOL_HISTORY + "/" + reviewed.id;
        const folder = vault.getAbstractFileByPath(directory);
        const oldFiles = (folder?.children || []).filter(f => f.extension === "md" && /^[a-f0-9]{64}$/.test(f.basename));
        const path = directory + "/版本关系.json";
        const parents = await vault.adapter.exists(path) ? JSON.parse(await vault.adapter.read(path)) : {};
        if (parents === null || Array.isArray(parents) || typeof parents !== "object" ||
            Object.entries(parents).some(([k,v]) => !/^[0-9a-f]{64}$/.test(k) || (v !== null && !/^[0-9a-f]{64}$/.test(v))))
            throw Error("版本关系文件尚未完整同步。");
        const records = await Promise.all([...new Set([file, ...oldFiles])].map(async note => {
            const raw = await vault.read(note);
            const hash = crypto.createHash("sha256").update(raw).digest("hex");
            if ((note === file && reviewed.hash !== hash) || (note.path.startsWith(directory + "/") && note.basename !== hash))
                throw Error("版本原文正在同步或已经改变，请重新打开审阅稿。");
            const {properties} = readReviewNote(raw);
            if (properties.council_protocol !== reviewed.id || typeof properties.protocol_edition !== "string")
                throw Error("历史原稿的方案编号或版次不一致。");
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
        return this.historyTools.timeline(this.historyTools.orderEditions(records[0], byHash, parents, file.path.startsWith(directory + "/")));
    }
    async loadComments() {
        const reviewed = this.reviewed;
        const ticket = this.commentTicket = Symbol();
        const folder = this.app.vault.getAbstractFileByPath(PROTOCOL_COMMENTS + "/" + reviewed.id);
        const files = (folder?.children || []).filter(file => file.extension === "md").sort((a,b) => a.name.localeCompare(b.name));
        try {
            const notes = await Promise.all(files.map(async file => readReviewNote(await this.app.vault.read(file))));
            if (reviewed !== this.reviewed || this.commentTicket !== ticket) return;
            this.commentList.empty();
            this.commentList.createEl("h2", {text:"审阅评论"});
            this.commentButton.setText("查看评论（" + notes.length + "）");
            if (!notes.length) this.commentList.createEl("p", {cls:"council-status", text:"选中原句后可添加评论，也可以对整篇方案或一个章节留言。"});
            for (const {properties, body} of notes) {
                const entry = this.commentList.createDiv({cls:"council-protocol-comment"});
                const historical = properties.content_sha256 !== reviewed.hash ? "历史稿 · " : "";
                entry.createEl("strong", {text:historical + properties.protocol_edition + " · " + properties.section});
                if (properties.quote) entry.createEl("blockquote", {cls:"council-value", text:properties.quote});
                entry.createEl("p", {cls:"council-value", text:body.trim()});
                if (historical && /^[a-f0-9]{64}$/.test(properties.content_sha256)) {
                    const oldPath = "Protocols/维护资料/历史版本/" + reviewed.id + "/" + properties.content_sha256 + ".md";
                    if (this.app.vault.getAbstractFileByPath(oldPath))
                        button(entry, "阅读当时的方案", "read-earlier-protocol",
                            () => this.app.workspace.openLinkText(oldPath, this.file.path, true));
                }
            }
        } catch (error) {
            if (reviewed === this.reviewed && this.commentTicket === ticket) {
                this.commentList.empty();
                this.commentList.createEl("p", {attr:{role:"alert"}, text:"无法读取审阅评论 · " + error.message});
            }
        }
    }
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
    async show(id, page="review") {
        const view = this.app.workspace.getActiveViewOfType(MarkdownView);
        if (view?.file && !view.file.path.startsWith(REVIEW_FOLDER) && this.idOf(view.file) === id) await view.save();
        if (id.startsWith("Standards/")) {
            const file=this.app.vault.getAbstractFileByPath(id);
            const raw=await this.app.vault.cachedRead(file);
            id=raw.match(/%% council-standard ([A-Za-z0-9_.-]+) [0-9a-f]{64} %%\s*$/u)?.[1];
            if (!id) throw new Error("找不到这条规范的标识");
        }
        const status = await runLocal(this.app, {action:"status", id});
        new StandardModal(this, status, page).open();
    }
    async contracts() {
        new ContractModal(this,await runLocal(this.app,{action:"projects"})).open();
    }
    async overview() { await this.app.workspace.openLinkText(BASE, "", false); }
    async displayReview(pane, page = "edit", refresh = false) {
        if (refresh && (!pane.token || pane.dirty || pane.loading)) return;
        const request = ++pane.request;
        pane.loading = true;
        const stillOpen = () => this.panes.get(pane.view) === pane && pane.view.file?.path === pane.path &&
            request === pane.request;
        try {
            const status = await runLocal(this.app, {action:"status", id:pane.id});
            if (!stillOpen() || (refresh && (pane.dirty || pane.token === status.token))) return;
            pane.page = page;
            pane.token = status.token;
            pane.dirty = false;
            pane.view.contentEl.addClass("council-review-open");
            pane.host.empty();
            const form = pane.host.createDiv({cls:"council-review-form"});
            new StandardForm(this, form, status, next => this.displayReview(pane, next || "edit"),
                dirty => { pane.dirty = dirty; }).render(page);
            const links = form.createDiv({cls:"council-note-links"});
            for (const [label, action, target] of [["工作稿", "open-draft", status.draft_path],
                ["确认原文", "open-snapshot", status.snapshot], ["规范总览", "overview", BASE]]) {
                if (target) button(links, label, action, () => this.app.workspace.openLinkText(target, pane.path, false));
            }
        } catch (error) {
            if (!stillOpen() || refresh) return;
            pane.view.contentEl.removeClass("council-review-open");
            pane.host.empty();
            pane.host.createSpan({text:error.message, attr:{role:"alert"}});
            button(pane.host, "重新打开表单", "retry", () => this.displayReview(pane, page));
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
            if (isProtocol(view.file?.path)) {
                if (!this.openingProtocols.has(view)) {
                    this.openingProtocols.add(view);
                    void view.leaf.setViewState({type:PROTOCOL_VIEW, state:{file:view.file.path}})
                        .catch(error => new Notice(error.message, 9000))
                        .finally(() => this.openingProtocols.delete(view));
                }
                continue;
            }
            const id = this.idOf(view.file);
            const contract = view.file?.path === CONTRACT_PAGE;
            if (!id && !contract) continue;
            const review = view.file.path.startsWith(REVIEW_FOLDER);
            const host = view.contentEl.createDiv({cls:review ? "council-review-panel" : "council-note-controls"});
            view.contentEl.prepend(host);
            const pane = {view, host, id, path:view.file.path, toolbar:[], page:"edit", request:0, token:null, dirty:false, loading:false};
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
                void this.displayReview(pane);
            } else {
                view.contentEl.addClass("council-working-open");
                button(host, "编辑规范", "open-editor", () => this.show(id, "edit"));
                button(host, "审阅修改", "open-review", () => this.show(id, "review"));
            }
        }
    }
    onload() {
        this.panes = new Map();
        this.openingProtocols = new WeakSet();
        const pluginFile = path.join(this.app.vault.adapter.getBasePath(), this.manifest.dir, "main.js");
        const pluginRequire = require("module").createRequire(pluginFile);
        const historyModule = pluginRequire.resolve("./protocol-history.cjs");
        delete pluginRequire.cache[historyModule];
        const historyTools = pluginRequire(historyModule);
        this.registerView(PROTOCOL_VIEW, leaf => new ProtocolReviewView(leaf, historyTools));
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
                if (pane.path === file.path && pane.path.startsWith(REVIEW_FOLDER))
                    void this.displayReview(pane, pane.page, true);
            }
        }));
        this.app.workspace.onLayoutReady(update);
    }
    onunload() {
        for (const pane of this.panes.values()) this.removePane(pane);
    }
};
