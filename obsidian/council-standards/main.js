// Generated from plugin.cjs. Rebuild with npm run build in obsidian/.
var __getOwnPropNames = Object.getOwnPropertyNames;
var __commonJS = (cb, mod) => function __require() {
  try {
    return mod || (0, cb[__getOwnPropNames(cb)[0]])((mod = { exports: {} }).exports, mod), mod.exports;
  } catch (e) {
    throw mod = 0, e;
  }
};

// council-standards/controls.cjs
var require_controls = __commonJS({
  "council-standards/controls.cjs"(exports2, module2) {
    var { Notice: Notice2, getFrontMatterInfo, parseYaml, TFolder } = require("obsidian");
    function button2(parent, label, action, handler, cls) {
      const el = parent.createEl("button", { text: label, cls, attr: { "data-council-action": action, type: "button" } });
      el.onclick = async () => {
        el.disabled = true;
        try {
          await handler();
        } catch (error) {
          new Notice2(error.message, 9e3);
        } finally {
          el.disabled = false;
        }
      };
      return el;
    }
    function field2(parent, label, name, value = "", options = {}) {
      const wrap = parent.createEl("label", { cls: "council-field" });
      wrap.createEl("span", { text: label });
      const input = wrap.createEl(
        options.choices ? "select" : options.multiline ? "textarea" : "input",
        { attr: { "data-council-field": name } }
      );
      if (options.choices) {
        for (const [id, text] of Object.entries(options.choices)) input.createEl("option", { text, attr: { value: id } });
      }
      if (options.placeholder) input.placeholder = options.placeholder;
      if (options.multiline) input.rows = options.multiline;
      input.value = value || "";
      return input;
    }
    function readReviewNote2(source) {
      const info = getFrontMatterInfo(source);
      return { properties: info.exists ? parseYaml(info.frontmatter) || {} : {}, body: source.slice(info.contentStart) };
    }
    async function ensureFolder2(vault, folder) {
      let partial = "";
      for (const segment of folder.split("/")) {
        partial = partial ? partial + "/" + segment : segment;
        if (!(vault.getAbstractFileByPath(partial) instanceof TFolder)) {
          try {
            await vault.createFolder(partial);
          } catch (error) {
            if (!(vault.getAbstractFileByPath(partial) instanceof TFolder)) throw error;
          }
        }
      }
    }
    module2.exports = { button: button2, field: field2, readReviewNote: readReviewNote2, ensureFolder: ensureFolder2 };
  }
});

// council-standards/discussion-tools.cjs
var require_discussion_tools = __commonJS({
  "council-standards/discussion-tools.cjs"(exports2, module2) {
    var crypto2 = require("crypto");
    var HOME = "Discussions/讨论区.md";
    var digest = (text) => crypto2.createHash("sha256").update(text).digest("hex");
    function topic(path2) {
      const match = /^Discussions\/([^/]+)\/([^/]+)\/讨论稿\.md$/u.exec(path2);
      if (!match) return null;
      const [, project, title] = match;
      return { project, title, folder: "Discussions/" + project + "/" + title };
    }
    function draftPath(project, title) {
      for (const name of [project, title]) {
        if (!name || /(^[. ]|[. ]$|[\x00-\x1f\\/:*?"<>|#^\[\]])/u.test(name) || [...name].length > 64 || Buffer.byteLength(name) > 240)
          throw Error("请填写项目和议题。每项限 64 个字，请避开斜杠等文件名特殊字符。");
      }
      return "Discussions/" + project + "/" + title + "/讨论稿.md";
    }
    function prepareDraft(front, text) {
      if (!text.trim() || text.includes("\0")) throw Error("请填写讨论正文。");
      const raw = front + "\n\n" + text.replace(/\r\n/g, "\n").replace(/^\n+|\n+$/g, "") + "\n";
      if (Buffer.byteLength(raw) > 2 * 1024 * 1024) throw Error("讨论稿超过 2 MB，请拆成多个议题。");
      return raw;
    }
    function replaceDraft(raw, hash, text) {
      if (digest(raw) !== hash) throw Error("正文已更新，请先复制你的修改，再打开最新讨论稿。");
      const end = raw.match(/\r?\n---\r?\n/u);
      if (!end) throw Error("讨论稿属性不完整。");
      return prepareDraft(raw.slice(0, end.index) + "\n---", text);
    }
    function sectionKeys(sections) {
      const counts = /* @__PURE__ */ new Map();
      return sections.map((text) => {
        const hash = digest(text);
        const index = counts.get(hash) || 0;
        counts.set(hash, index + 1);
        return hash + "-" + index;
      });
    }
    function placeThreads(items, aligned, gap = 10) {
      const ordered = [...items].sort((a, b) => a.anchor - b.anchor || a.order - b.order);
      let end = 0;
      for (const item of ordered) {
        item.top = Math.max(end, aligned && Number.isFinite(item.anchor) ? item.anchor : 0);
        end = item.top + item.height + gap;
      }
      return { ordered, end };
    }
    module2.exports = { HOME, digest, topic, draftPath, prepareDraft, replaceDraft, sectionKeys, placeThreads };
  }
});

// council-standards/discussions.cjs
var require_discussions = __commonJS({
  "council-standards/discussions.cjs"(exports2, module2) {
    var { FileView: FileView2, Modal: Modal2, Notice: Notice2, TFolder, MarkdownRenderer: MarkdownRenderer2, Component: Component2, Scope: Scope2 } = require("obsidian");
    var crypto2 = require("crypto");
    var { button: button2, field: field2, ensureFolder: ensureFolder2, readReviewNote: readReviewNote2 } = require_controls();
    var { HOME, digest, topic, draftPath, prepareDraft, replaceDraft, sectionKeys } = require_discussion_tools();
    var HOME_VIEW = "accrelith-discussions";
    var VIEW = "accrelith-discussion";
    var welcome = "# 讨论区\n\n一个议题只保留一份讨论稿。选中原句可以评论，改稿后仍能查看和回复之前的意见。讨论内容不会自动写入正式方案或决策记忆。\n";
    async function openBoard(app) {
      const { vault, workspace } = app;
      let home = vault.getAbstractFileByPath(HOME);
      if (!home) {
        await ensureFolder2(vault, "Discussions");
        home = await vault.create(HOME, welcome);
      }
      await workspace.getLeaf().openFile(home);
    }
    var Board = class extends FileView2 {
      constructor(leaf) {
        super(leaf);
        this.scope = new Scope2(this.app.scope);
        this.scope.register(["Mod"], "f", () => {
          const search = this.contentEl.querySelector("input[type=search]");
          if (!search) return;
          search.focus();
          search.select();
          return false;
        });
      }
      getViewType() {
        return HOME_VIEW;
      }
      getDisplayText() {
        return "讨论区";
      }
      getIcon() {
        return "messages-square";
      }
      async onOpen() {
        this.contentEl.addClass("council-discussions");
        const refresh = (file, old) => {
          if (file.path.startsWith("Discussions/") || typeof old === "string" && old.startsWith("Discussions/"))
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
        const { vault } = this.app;
        const page = this.contentEl.createDiv({ cls: "council-discussion-index" });
        const intro = page.createDiv({ cls: "markdown-rendered" });
        this.renderer = this.addChild(new Component2());
        await MarkdownRenderer2.render(this.app, await vault.read(file), intro, file.path, this.renderer);
        if (!page.isConnected) return;
        const controls = page.createDiv({ cls: "council-actions" });
        const search = controls.createEl("input", { attr: { type: "search", placeholder: "按项目或议题查找", "aria-label": "查找讨论" } });
        button2(controls, "新建讨论", "new-discussion", () => new DraftModal(this.app).open(), "mod-cta");
        const list = page.createDiv({ cls: "council-discussion-list" });
        this.list = () => {
          const query = search.value.trim().toLowerCase();
          const items = [];
          for (const draft of vault.getMarkdownFiles()) {
            const info = topic(draft.path);
            if (!info || !(info.project + " " + info.title).toLowerCase().includes(query)) continue;
            const folder = vault.getAbstractFileByPath(info.folder + "/评论");
            const notes = (folder?.children || []).filter((f) => f.extension === "md");
            const updated = notes.reduce((t, n) => Math.max(t, n.stat.mtime), draft.stat.mtime);
            items.push({ ...info, draft, updated, count: notes.length });
          }
          list.empty();
          if (!items.length) list.createEl("p", { cls: "council-status", text: query ? "没有匹配的讨论。" : "还没有讨论。点击「新建讨论」，或告诉 Codex「把这几个选择写成一篇讨论稿」。" });
          for (const item of items.sort((a, b) => b.updated - a.updated)) {
            const row = list.createDiv({ cls: "council-discussion-row" });
            row.createEl("small", { text: item.project });
            button2(row, item.title, "open-discussion", () => this.leaf.openFile(item.draft));
            row.createEl("small", { text: item.count + " 条留言 · " + new Date(item.updated).toLocaleString() });
          }
        };
        search.oninput = this.list;
        this.list();
      }
    };
    var DraftModal = class extends Modal2 {
      constructor(app, reviewed = null, body = "") {
        super(app);
        this.reviewed = reviewed;
        this.body = body;
      }
      onOpen() {
        this.modalEl.addClass("council-draft-modal");
        const draft = this.reviewed;
        this.titleEl.setText(draft ? "编辑讨论稿 · " + draft.discussion.title : "新建讨论");
        const form = this.contentEl.createDiv({ cls: "council-fields" });
        const project = !draft && field2(form, "项目", "project", "", { placeholder: "例如，门诊随访研究" });
        const title = !draft && field2(form, "议题", "topic", "", { placeholder: "这次要讨论的决定" });
        const input = field2(form, "讨论正文（Markdown）", "body", this.body, {
          multiline: 14,
          placeholder: "先写要决定什么。用 ## 把长文分成一次能看完的小节。"
        });
        this.contentEl.createEl("p", { cls: "council-status", text: "保存会直接更新正文，保留评论和引用的原句。讨论区不保留历次全文。" });
        const actions = this.contentEl.createDiv({ cls: "council-actions" });
        button2(actions, draft ? "更新正文" : "开始讨论", "save-discussion", async () => {
          const { vault, workspace } = this.app;
          if (draft) {
            await checkDraft(vault, draft);
            await vault.process(draft.file, (raw) => replaceDraft(raw, draft.hash, input.value));
            this.close();
          } else {
            const path2 = draftPath(project.value.trim(), title.value.trim());
            const id = "d-" + crypto2.randomUUID().replaceAll("-", "");
            const raw = prepareDraft("---\ncouncil_discussion: " + id + "\n---", input.value);
            const folder = topic(path2).folder;
            if (vault.getAbstractFileByPath(folder)) throw Error("这个议题已存在，请打开原稿或换个名称。");
            await ensureFolder2(vault, folder);
            const file = await vault.create(path2, raw);
            this.close();
            await workspace.getLeaf().openFile(file);
          }
        }, "mod-cta");
        button2(actions, "取消", "cancel-discussion", () => this.close());
        (project || input).focus();
      }
      onClose() {
        this.contentEl.empty();
      }
    };
    async function checkDraft(vault, reviewed) {
      const { file, discussion } = reviewed;
      if (vault.getAbstractFileByPath(discussion.folder + "/讨论稿.md") !== file)
        throw Error("讨论稿已移动或丢弃，请重新打开。");
      const raw = await vault.read(file);
      if (readReviewNote2(raw).properties.council_discussion !== reviewed.id)
        throw Error("这份讨论稿已被替换，请重新打开。");
      return raw;
    }
    var progressKey = (reviewed) => "accrelith-discussion-" + reviewed.id;
    var DiscardModal = class extends Modal2 {
      constructor(view, reviewed) {
        super(view.app);
        this.reviewed = reviewed;
        this.view = view;
      }
      onOpen() {
        const { discussion, file, id, commentsPath, hash } = this.reviewed;
        const { vault } = this.app;
        const folder = file.parent;
        const comments = vault.getAbstractFileByPath(commentsPath);
        const notes = [...comments?.children || []];
        const times = notes.map((note) => note.stat?.mtime);
        this.titleEl.setText("丢弃这次讨论？");
        this.contentEl.createEl("p", { text: discussion.project + " · " + discussion.title });
        this.contentEl.createEl("p", { text: "正文和 " + notes.length + " 条留言将一起移入本库回收站。需要保留的结论请先另行整理。" });
        const actions = this.contentEl.createDiv({ cls: "council-actions" });
        const cancel = button2(actions, "取消", "cancel-discard", () => this.close());
        button2(actions, "移入回收站", "confirm-discard", async () => {
          if (folder.path !== discussion.folder || folder.children.some((f) => f !== file && f !== comments) || comments && !(comments instanceof TFolder)) throw Error("目录中还有其他文件，未丢弃讨论。");
          for (const note of notes) {
            if (note.extension !== "md" || readReviewNote2(await vault.read(note)).properties.council_discussion !== id)
              throw Error("评论目录中还有其他文件，未丢弃讨论。");
          }
          if (digest(await checkDraft(vault, this.reviewed)) !== hash || this.view.reviewed !== this.reviewed || vault.getAbstractFileByPath(commentsPath) !== comments || (comments?.children.length || 0) !== notes.length || notes.some((n, i) => !comments.children.includes(n) || n.stat.mtime !== times[i]))
            throw Error("这次讨论刚刚有更新，请重新查看后再丢弃。");
          await vault.trash(folder, false);
          window.localStorage.removeItem(progressKey(this.reviewed));
          this.close();
          new Notice2("讨论稿和留言已移入本库回收站");
        }, "mod-warning");
        cancel.focus();
      }
      onClose() {
        this.contentEl.empty();
      }
    };
    function readingProgress(controls, article, outline, reviewed, jump) {
      const headings = outline.filter((h) => h.tagName === "H2");
      if (!headings.length) headings.push(...outline.filter((h) => h.tagName === "H3"));
      if (!headings.length) return /* @__PURE__ */ new Map();
      const keys = sectionKeys(headings.map((heading, i) => {
        const range = article.ownerDocument.createRange();
        range.selectNodeContents(article);
        range.setStartBefore(heading);
        if (headings[i + 1]) range.setEndBefore(headings[i + 1]);
        return range.toString();
      }));
      const store = window.localStorage;
      const key = progressKey(reviewed);
      const checked = new Set((store.getItem(key) || "").split(",").filter((item) => keys.includes(item)));
      const buttons = [];
      const refresh = () => {
        next.setText(checked.size === keys.length ? "全部已读" : "继续阅读 " + checked.size + "/" + keys.length);
        next.disabled = checked.size === keys.length;
        buttons.forEach((b, i) => {
          b.setText(checked.has(keys[i]) ? "已读 ✓" : "标为已读");
          b.setAttribute("aria-pressed", String(checked.has(keys[i])));
        });
      };
      const next = button2(controls, "", "next-unread", () => {
        jump(headings[keys.findIndex((k) => !checked.has(k))]);
      });
      next.title = "跳到第一节未读或改写过的内容。已读只记录阅读进度。";
      return new Map(headings.map((h, i) => [h, (row) => {
        buttons[i] = button2(row, "", "read-section", () => {
          if (checked.has(keys[i])) checked.delete(keys[i]);
          else checked.add(keys[i]);
          store.setItem(key, [...checked].join(","));
          refresh();
        });
        if (i === keys.length - 1) refresh();
      }]));
    }
    module2.exports = { HOME, HOME_VIEW, VIEW, Board, DraftModal, DiscardModal, checkDraft, openBoard, readingProgress, topic };
  }
});

// council-standards/comment-sidebar.cjs
var require_comment_sidebar = __commonJS({
  "council-standards/comment-sidebar.cjs"(exports2, module2) {
    var { Notice: Notice2, setIcon: setIcon2 } = require("obsidian");
    var { button: button2 } = require_controls();
    var { placeThreads } = require_discussion_tools();
    function iconButton(parent, label, action, icon, handler) {
      const item = button2(parent, "", action, handler, "clickable-icon");
      setIcon2(item, icon);
      item.setAttribute("aria-label", label);
      item.title = label;
      return item;
    }
    var CommentSidebar2 = class {
      constructor(panel, controls, article, previous) {
        this.win = panel.ownerDocument.defaultView;
        this.layout = panel.createDiv({ cls: "council-discussion-layout" });
        this.reader = this.layout.createDiv({ cls: "council-discussion-reader" });
        this.reader.append(article);
        this.aside = this.layout.createEl("aside", { cls: "council-comment-sidebar", attr: { "aria-label": "评论区" } });
        this.toggle = button2(controls, "评论", "read-comments", () => this.open(this.aside.hidden));
        const header = this.aside.createDiv({ cls: "council-sidebar-header" });
        this.count = header.createEl("strong", { text: "评论" });
        this.mode = header.createEl("select", { attr: { "aria-label": "评论排列方式" } });
        this.mode.createEl("option", { text: "随文排列", attr: { value: "aligned" } });
        this.mode.createEl("option", { text: "全部列表", attr: { value: "list" } });
        this.mode.value = previous?.mode.value || "aligned";
        this.mode.onchange = () => {
          this.position();
          const item = this.items.find((it) => it.id === this.active);
          if (item) this.reveal(item);
          else if (!this.aligned) this.scroller.scrollTop = 0;
        };
        this.prev = iconButton(header, "上一条评论", "previous-thread", "chevron-up", () => this.step(-1));
        this.next = iconButton(header, "下一条评论", "next-thread", "chevron-down", () => this.step(1));
        iconButton(header, "收起评论区", "close-comments", "x", () => this.open(false));
        this.other = button2(this.aside, "", "other-comments", () => {
          this.mode.value = "list";
          this.position();
          this.select(this.items.find((it) => !Number.isFinite(it.anchor))?.id, false);
        });
        this.other.hidden = true;
        this.scroller = this.aside.createDiv({ cls: "council-comment-scroll", attr: { tabindex: "0" } });
        this.list = this.scroller.createDiv({ cls: "council-side-threads" });
        this.editor = previous?.editor || this.aside.createDiv({ cls: "council-side-editor" });
        if (previous) this.aside.append(this.editor);
        this.active = previous?.active;
        this.expanded = previous?.expanded;
        this.items = [];
        this.marks = /* @__PURE__ */ new Map();
        this.cards = /* @__PURE__ */ new Map();
        this.reader.onscroll = () => {
          this.browsing = false;
          this.follow();
        };
        this.scroller.onwheel = () => {
          this.browsing = true;
        };
        this.aside.onkeydown = (event) => {
          if (event.key === "Escape" && !event.isComposing && !this.editor.contains(event.target)) {
            event.preventDefault();
            this.open(false);
            this.toggle.focus({ preventScroll: true });
          }
        };
        this.resize = new this.win.ResizeObserver(() => this.schedule());
        for (const el of [this.layout, article, this.scroller]) this.resize.observe(el);
        this.changes = new this.win.MutationObserver((events) => {
          if (events.some((e) => e.target.matches?.("tr, tbody"))) this.schedule();
        });
        this.changes.observe(article, { subtree: true, childList: true, attributes: true, attributeFilter: ["class"] });
        this.position();
      }
      dispose() {
        this.resize.disconnect();
        this.changes.disconnect();
        this.win.cancelAnimationFrame(this.frame);
      }
      schedule() {
        if (this.frame) return;
        this.frame = this.win.requestAnimationFrame(() => {
          this.frame = null;
          this.position();
        });
      }
      open(expanded) {
        this.expanded = expanded;
        this.position();
        if (expanded && this.editor.firstChild) this.editor.querySelector("textarea")?.focus({ preventScroll: true });
      }
      compose(render) {
        this.open(true);
        const current = this.editor.querySelector("textarea");
        if (current?.value.trim()) {
          new Notice2("还有一条评论没写完，请先保存或取消。");
          current.focus({ preventScroll: true });
          return;
        }
        this.editor.empty();
        render(this.editor);
      }
      startRefresh() {
        const y = this.scroller.scrollTop;
        const item = this.items.find((it) => it.top + it.height > y);
        this.resume = item && (this.browsing || !this.aligned) ? { id: item.id, offset: item.top - y } : null;
        for (const card of this.cards.values()) this.resize.unobserve(card);
        this.marks.clear();
        this.cards.clear();
        this.items = [];
      }
      bindMark(mark, threads) {
        const ids = threads.map((t) => t.id);
        for (const id of ids) {
          if (!this.marks.has(id)) this.marks.set(id, []);
          this.marks.get(id).push(mark);
        }
        mark.title = ids.length > 1 ? "此处有 " + ids.length + " 条评论，点击依次查看" : "查看侧边评论";
        const choose = (keyboard) => {
          const id = ids[(ids.indexOf(this.active) + 1) % ids.length];
          const oldTop = mark.getBoundingClientRect().top;
          this.open(true);
          this.reader.scrollTop += mark.getBoundingClientRect().top - oldTop;
          this.select(id, false);
          if (keyboard) this.cards.get(id)?.focus({ preventScroll: true });
        };
        mark.onclick = (event) => {
          if (event.metaKey || event.ctrlKey || !mark.ownerDocument.getSelection().isCollapsed) return;
          event.preventDefault();
          choose(false);
        };
        mark.onkeydown = (event) => {
          if (event.key !== "Enter" && event.key !== " ") return;
          event.preventDefault();
          choose(true);
        };
        mark.onmouseenter = () => ids.forEach((id) => this.cards.get(id)?.addClass("is-linked"));
        mark.onmouseleave = () => ids.forEach((id) => this.cards.get(id)?.removeClass("is-linked"));
      }
      update(total) {
        this.toggle.setText("评论（" + total + "）");
        this.count.setText("评论 " + total);
        this.order = new Map([...this.marks.keys()].map((id, i) => [id, i]));
        for (const card of this.list.querySelectorAll(":scope > .council-protocol-comment")) {
          const id = card.dataset.commentId;
          this.cards.set(id, card);
          this.resize.observe(card);
          card.tabIndex = 0;
          card.onmouseenter = () => this.highlight(id, "is-linked", true);
          card.onmouseleave = () => this.highlight(id, "is-linked", false);
          card.onclick = (event) => {
            if (event.target.closest("button, a, textarea, select") || !card.ownerDocument.getSelection().isCollapsed)
              return;
            this.select(id, true);
          };
          card.onkeydown = (event) => {
            if (event.target !== card || event.key !== "Enter" && event.key !== " ") return;
            event.preventDefault();
            this.select(id, true);
          };
        }
        this.highlight(this.active, "is-current", true);
        this.position();
        if (this.resume) {
          const target = this.items.find((it) => it.id === this.resume.id);
          if (target) this.scroller.scrollTop = target.top - this.resume.offset;
          this.resume = null;
        }
        if (this.pending) this.saved(this.pending);
      }
      saved(messageId) {
        const note = [...this.list.querySelectorAll("[data-comment-id]")].find((el) => el.dataset.commentId === messageId);
        this.pending = note ? null : messageId;
        if (!note) return;
        const id = note.closest(".council-protocol-comment").dataset.commentId;
        if (!this.marks.has(id)) this.mode.value = "list";
        this.open(true);
        this.select(id, false);
        if (note.dataset.commentId !== id) note.scrollIntoView({ block: "nearest" });
      }
      highlight(id, cls, on) {
        this.cards.get(id)?.classList.toggle(cls, on);
        for (const mark of this.marks.get(id) || []) mark.classList.toggle(cls, on);
      }
      position() {
        const width = this.layout.clientWidth;
        this.narrow = width < 770;
        this.layout.classList.toggle("is-narrow", this.narrow);
        this.aside.hidden = !(this.expanded ?? !this.narrow);
        this.layout.classList.toggle("is-collapsed", this.aside.hidden);
        this.toggle.setAttribute("aria-expanded", String(!this.aside.hidden));
        if (!width || this.aside.hidden) return;
        const rows = [];
        for (const [id, card] of this.cards) {
          const mark = this.marks.get(id)?.find((el) => el.getClientRects().length);
          rows.push({ id, card, mark, y: mark?.getClientRects()[0].top });
        }
        const extras = rows.filter((row) => !row.mark).length;
        this.aligned = this.mode.value === "aligned" && extras < rows.length;
        this.mode.hidden = extras === rows.length;
        this.other.hidden = !this.aligned || !extras;
        if (!this.other.hidden) this.other.setText("全文及未定位评论（" + extras + "）");
        this.prev.disabled = this.next.disabled = !rows.length;
        for (const row of rows) row.card.hidden = this.aligned && !row.mark;
        const origin = this.list.getBoundingClientRect().top + this.scroller.scrollTop - this.reader.scrollTop;
        const visible = rows.filter((row) => !row.card.hidden);
        for (const row of visible) {
          row.anchor = row.mark ? Math.max(0, Math.round(row.y - origin)) : Infinity;
          row.order = this.order.get(row.id) ?? 0;
          row.height = row.card.offsetHeight;
        }
        const { ordered, end } = placeThreads(visible, this.aligned);
        this.items = ordered;
        for (const item of ordered) item.card.style.top = item.top + "px";
        const last = ordered.at(-1);
        const displacement = this.aligned && last ? last.top - last.anchor : 0;
        const travel = this.reader.scrollHeight - this.reader.clientHeight + this.scroller.clientHeight + displacement;
        this.list.style.height = ordered.length ? Math.max(end, this.aligned ? travel : 0) + "px" : "";
        if (!this.browsing) this.follow();
      }
      follow() {
        if (!this.aligned || this.aside.hidden || !this.items.length) return;
        const y = this.reader.scrollTop;
        const selected = this.items.find((it) => it.id === this.active);
        if (selected && selected.anchor >= y && selected.anchor < y + this.scroller.clientHeight)
          return this.reveal(selected);
        const first = this.items.find((it) => it.anchor >= y - 18) || this.items.at(-1);
        this.scroller.scrollTop = y + first.top - first.anchor;
      }
      reveal(item) {
        const h = this.scroller.clientHeight;
        const ideal = this.aligned ? item.anchor - this.reader.scrollTop : 12;
        this.scroller.scrollTop = item.top - Math.max(0, Math.min(ideal, h - item.height - 10));
      }
      select(id, locate, keepOpen = false) {
        const item = this.items.find((it) => it.id === id);
        if (!item) return;
        this.browsing = false;
        this.highlight(this.active, "is-current", false);
        this.active = id;
        this.highlight(id, "is-current", true);
        if (locate && item.mark) {
          const rect = item.mark.getClientRects()[0], box = this.reader.getBoundingClientRect();
          if (rect && (rect.top < box.top + 12 || rect.bottom > box.bottom - 12))
            item.mark.scrollIntoView({ block: "center", inline: "nearest" });
          if (this.narrow && !keepOpen) this.open(false);
        }
        this.reveal(item);
      }
      step(direction) {
        const n = this.items.length;
        if (!n) return;
        let i = this.items.findIndex((it) => it.id === this.active);
        if (i < 0) {
          const first = this.items.findIndex((it) => it.top + it.height > this.scroller.scrollTop);
          i = first === -1 ? direction > 0 ? n - 1 : 0 : direction > 0 ? first - 1 : first;
        }
        this.select(this.items[(i + direction + n) % n].id, true, true);
      }
    };
    module2.exports = { CommentSidebar: CommentSidebar2 };
  }
});

// council-standards/reader-find.cjs
var require_reader_find = __commonJS({
  "council-standards/reader-find.cjs"(exports2, module2) {
    var { setIcon: setIcon2 } = require("obsidian");
    var { button: button2 } = require_controls();
    var blocks = "p,li,th,td,pre,h1,h2,h3,h4,h5,h6,blockquote,summary,text,div,section";
    var exclude = "button,script,style,textarea,select,.council-table-tools,.council-table-filtered,[data-find-skip],.heading-collapse-indicator,.collapse-indicator,[hidden],[aria-hidden=true]";
    function matches(root, query) {
      const pattern = new RegExp(query.replace(/[.*+?^$()|[\]\\]/g, "\\$&").replace(/\s+/g, "\\s+"), "giu");
      const doc = root.ownerDocument;
      const walker = doc.createTreeWalker(root, doc.defaultView.NodeFilter.SHOW_TEXT);
      const results = [];
      let parent, text = "", pieces = [];
      function flush() {
        let i = 0;
        for (const match of text.matchAll(pattern)) {
          const start = match.index, end = start + match[0].length;
          while (pieces[i].end <= start) i++;
          const range = doc.createRange();
          range.setStart(pieces[i].node, start - pieces[i].start);
          while (pieces[i].end < end) i++;
          range.setEnd(pieces[i].node, end - pieces[i].start);
          results.push(range);
        }
        pieces = [];
        text = "";
      }
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        const el = node.parentElement;
        if (!node.length || el.closest(exclude)) continue;
        const closed = el.closest("details:not([open])");
        if (closed && !closed.querySelector(":scope > summary")?.contains(node)) continue;
        const block = el.closest(blocks);
        if (block !== parent) {
          flush();
          parent = block;
        }
        pieces.push({ node, start: text.length, end: text.length + node.length });
        text += node.data;
      }
      flush();
      return results;
    }
    function reveal(range, scroller) {
      const el = range.startContainer.parentElement;
      const table = el.closest("table,pre");
      if (table && table.scrollWidth > table.clientWidth) {
        const box2 = table.getBoundingClientRect(), rect2 = range.getBoundingClientRect();
        if (rect2.left < box2.left || rect2.right > box2.right) table.scrollLeft += rect2.left - box2.left - 16;
      }
      const rect = range.getBoundingClientRect(), box = scroller.getBoundingClientRect();
      const top = el.closest(".council-edition-pair")?.querySelector("h3")?.offsetHeight || 0;
      if (rect.top < box.top + top + 8 || rect.bottom > box.bottom - 8)
        scroller.scrollTop += rect.top - box.top - box.height * 0.35;
    }
    var ReaderFind2 = class {
      constructor(host, target, placeholder, close) {
        this.win = host.ownerDocument.defaultView;
        this.target = target;
        this.results = [];
        this.bar = host.createDiv({ cls: "council-find", attr: { role: "search" } });
        this.bar.hidden = true;
        this.input = this.bar.createEl("input", { attr: {
          type: "search",
          placeholder,
          "aria-label": placeholder,
          "data-council-field": "find",
          spellcheck: "false"
        } });
        this.count = this.bar.createSpan({ attr: { "aria-live": "polite" } });
        const icon = (title, action, name, handler) => {
          const item = button2(this.bar, "", action, handler, "clickable-icon");
          setIcon2(item, name);
          item.setAttribute("aria-label", title);
          item.title = title;
          return item;
        };
        this.prev = icon("上一处 · Shift + Enter", "find-previous", "chevron-up", () => this.step(-1));
        this.next = icon("下一处 · Enter", "find-next", "chevron-down", () => this.step(1));
        if (close) this.dismiss = icon("关闭查找 · Esc", "find-close", "x", close);
        this.input.oninput = (event) => {
          if (!event.isComposing) this.search();
        };
        this.input.oncompositionend = () => this.search();
        this.bar.onkeydown = (e) => {
          if (e.isComposing) return;
          if (e.key === "Enter" && e.target === this.input) this.step(e.shiftKey ? -1 : 1);
          else if (e.key === "Escape" && close) close();
          else return;
          e.preventDefault();
          e.stopPropagation();
        };
        this.observer = new this.win.MutationObserver((events) => {
          if (!events.some((e) => e.attributeName !== "class" || e.target.matches("tr"))) return;
          if (!this.frame) this.frame = this.win.requestAnimationFrame(() => {
            this.frame = null;
            this.search(true);
          });
        });
      }
      open(query) {
        this.bar.hidden = false;
        if (query !== void 0) this.input.value = query;
        this.input.focus({ preventScroll: true });
        this.input.select();
        this.search();
      }
      paint(name, ranges, add) {
        const registry = this.win.CSS.highlights;
        let set = registry.get(name);
        if (!set && add) {
          set = new this.win.Highlight();
          set.priority = name === "accrelith-current" ? 2 : 1;
          registry.set(name, set);
        }
        if (!set) return;
        for (const range of ranges) {
          if (add) set.add(range);
          else set.delete(range);
        }
        if (!set.size) registry.delete(name);
      }
      clear() {
        this.win.cancelAnimationFrame(this.frame);
        this.frame = null;
        this.observer.disconnect();
        this.paint("accrelith-found", this.results, false);
        if (this.results.length) this.paint("accrelith-current", [this.results[this.index]], false);
        this.results = [];
      }
      close() {
        this.clear();
        this.bar.hidden = true;
      }
      search(refresh = false) {
        const old = this.index;
        this.clear();
        if (this.bar.hidden) return;
        const term = this.input.value.trim();
        if (term) {
          const { root, scroller } = this.target();
          this.scroller = scroller;
          this.results = matches(root, term);
          this.paint("accrelith-found", this.results, true);
          this.observer.observe(root, {
            childList: true,
            subtree: true,
            characterData: true,
            attributes: true,
            attributeFilter: ["open", "hidden", "class"]
          });
        }
        this.prev.disabled = this.next.disabled = !this.results.length;
        this.onResults?.(this.results, term);
        this.index = -1;
        if (this.results.length) this.step(refresh ? Math.min(old + 1, this.results.length) : 1, !refresh);
        else this.count.setText(term ? "无匹配" : "");
      }
      step(direction, scroll = true) {
        const n = this.results.length;
        if (!n) return;
        if (this.index >= 0) this.paint("accrelith-current", [this.results[this.index]], false);
        this.index = (this.index + direction + n) % n;
        const range = this.results[this.index];
        this.paint("accrelith-current", [range], true);
        this.count.setText(this.index + 1 + " / " + n);
        if (scroll) reveal(range, this.scroller);
      }
    };
    module2.exports = { ReaderFind: ReaderFind2 };
  }
});

// council-standards/protocol-history.cjs
var require_protocol_history = __commonJS({
  "council-standards/protocol-history.cjs"(exports2, module2) {
    "use strict";
    function headingName(title) {
      return title.normalize("NFKC").trim().replace(/^(?:第[零〇一二三四五六七八九十百\d]+[章节]\s*|(?:\d+(?:\.\d+)*[.)、]?\s+))/u, "").replace(/[*_\x60]/g, "").trim().toLowerCase();
    }
    function outline(source, headings) {
      const sections = [], parents = [];
      function closeUntil(level, end) {
        while (parents.length && parents.at(-1).level >= level) {
          const section = parents.pop();
          section.body = source.slice(section.start, end).trim().replace(/\r\n/g, "\n");
        }
      }
      for (const [i, heading] of headings.entries()) {
        const { level, position } = heading;
        closeUntil(level, position.start.offset);
        if (i === 0 && level === 1) continue;
        const title = heading.heading.trim();
        const parent = parents.at(-1);
        const name = headingName(title);
        const section = {
          title,
          name,
          level,
          index: sections.length,
          start: position.end.offset,
          parent: parent?.key || "",
          key: JSON.stringify([...parent?.parts || [], name]),
          parts: [...parent?.parts || [], name],
          path: parent ? parent.path + " › " + title : title
        };
        sections.push(section);
        parents.push(section);
      }
      closeUntil(0, source.length);
      return sections;
    }
    function editionNumber(label) {
      const numbered = label.match(/(?:审阅稿|修订稿|edition|revision|draft)\s*[v.#]?\s*(\d+)/iu) || label.match(/第\s*(\d+)\s*[稿版]/u) || label.match(/^\s*v(\d+)\b/iu);
      if (numbered) return Number(numbered[1]);
      const chinese = label.match(/第([一二三四五六七八九十])(?:稿|版)/u);
      return chinese ? "一二三四五六七八九十".indexOf(chinese[1]) + 1 : null;
    }
    function orderEditions(current, records, parents, isArchive) {
      const chain = [current], seen = /* @__PURE__ */ new Set([current.hash]);
      let cursor = current.hash;
      while (Object.hasOwn(parents, cursor)) {
        const parent = parents[cursor];
        if (parent === null) return { versions: chain.reverse(), unordered: [] };
        if (seen.has(parent)) throw Error("版本关系成环，无法显示可信的章节历史。");
        const record = records.get(parent);
        if (!record) throw Error("上一版原稿尚未同步，请稍后再打开章节历史。");
        seen.add(parent);
        chain.push(record);
        cursor = parent;
      }
      chain.reverse();
      const legacy = [...records.values()].filter((v) => !seen.has(v.hash) && !Object.hasOwn(parents, v.hash));
      const oldest = editionNumber(chain[0].edition);
      const numbers = legacy.map((v) => editionNumber(v.edition));
      if (oldest !== null && numbers.every((n) => n !== null) && (/* @__PURE__ */ new Set([oldest, ...numbers])).size === numbers.length + 1) {
        const earlier = legacy.filter((v) => editionNumber(v.edition) < oldest).sort((a, b) => editionNumber(a.edition) - editionNumber(b.edition));
        return { versions: [...earlier, ...chain], unordered: [] };
      }
      if (!isArchive && legacy.length === 1) return { versions: [legacy[0], ...chain], unordered: [] };
      return { versions: chain, unordered: legacy };
    }
    function pairSections(before, after, keys = [(s) => s.key, (s) => s.key + "\n" + s.body, (s) => s.name, (s) => s.body]) {
      const previous = new Set(before), incoming = new Set(after), pairs = /* @__PURE__ */ new Map();
      function indexBy(items, keyOf) {
        const index = /* @__PURE__ */ new Map();
        for (const item of items) {
          const key = keyOf(item);
          if (key) index.set(key, index.has(key) ? null : item);
        }
        return index;
      }
      for (const keyOf of keys) {
        const older = indexBy(previous, keyOf), newer = indexBy(incoming, keyOf);
        for (const [key, next] of newer) {
          const prior = older.get(key);
          if (!prior || !next) continue;
          pairs.set(next, prior);
          previous.delete(prior);
          incoming.delete(next);
        }
      }
      return { pairs, removed: [...previous] };
    }
    function timeline({ versions, unordered }) {
      const histories = [];
      let active = /* @__PURE__ */ new Map(), previous = null;
      for (const version of versions) {
        const { pairs, removed } = pairSections(previous?.sections || [], version.sections);
        const inactive = new Map(histories.filter((h) => h.events.at(-1)?.kind === "删除").map((h) => [h.last, h]));
        const restored = pairSections(
          [...inactive.keys()],
          version.sections.filter((s) => !pairs.has(s)),
          [(s) => s.key, (s) => s.key + "\n" + s.body]
        ).pairs;
        const next = /* @__PURE__ */ new Map();
        for (const section of version.sections) {
          const prior = pairs.get(section);
          let history = active.get(prior) || inactive.get(restored.get(section));
          if (!history) {
            history = { events: [], last: section };
            histories.push(history);
          }
          const kind = restored.has(section) ? "恢复" : !prior ? !previous && unordered.length ? "本版记录" : "新增" : prior.name !== section.name ? "改名" : prior.parent !== section.parent ? "移动" : prior.body !== section.body ? "修改" : "";
          if (kind) history.events.push({ kind, previous, version, before: prior, after: section });
          history.last = section;
          next.set(section, history);
        }
        for (const section of removed) {
          active.get(section).events.push({ kind: "删除", previous, version, before: section });
        }
        active = next;
        previous = version;
      }
      const deleted = histories.filter((h) => h.events.at(-1).kind === "删除");
      for (const other of unordered) {
        const { pairs, removed } = pairSections(other.sections, previous.sections);
        for (const [section, prior] of pairs) {
          if (section.body !== prior.body || section.name !== prior.name)
            active.get(section).events.push({ kind: "版本对照", previous: other, version: previous, before: prior, after: section });
        }
        for (const section of removed) deleted.push({ last: section, events: [
          { kind: "旧稿可见", previous: other, version: previous, before: section }
        ] });
      }
      return { active, deleted, unordered: unordered.length > 0 };
    }
    function comparisonUnits(text) {
      const sentences = new Intl.Segmenter("zh", { granularity: "sentence" });
      const units = [];
      function add(start, end) {
        const key = text.slice(start, end).trim();
        if (key) units.push({ key, start, end });
      }
      let offset = 0, fence = null;
      for (const line of text.split("\n")) {
        const end = offset + line.length;
        const marker = line.match(/^ {0,3}(\x60{3,}|~{3,})(.*)$/u);
        if (fence) {
          if (marker && marker[1][0] === fence.char && marker[1].length >= fence.length && !marker[2].trim()) {
            add(fence.start, end);
            fence = null;
          }
        } else if (marker) {
          fence = { char: marker[1][0], length: marker[1].length, start: offset };
        } else if (/^\s*(?:\||[#>*-]|\d+[.)]\s|\[\^[^\]]+\]:)/u.test(line)) {
          add(offset, end);
        } else {
          const protectedLine = line.replace(
            /\[\^[^\]]+\]|\[\[[^\]]+\]\]|\[[^\]]*\]\([^)]*\)|\x60[^\x60]+\x60|\*\*.+?\*\*|__.+?__/gu,
            (match) => "字".repeat(match.length)
          );
          let used = 0;
          for (const part of sentences.segment(protectedLine)) {
            const start = Math.max(used, part.index);
            let stop = part.index + part.segment.length;
            if (stop <= start) continue;
            const citations = line.slice(stop).match(/^(?:[ \t]*\[\^[^\]]+\])+/u);
            if (citations) stop += citations[0].length;
            add(offset + start, offset + stop);
            used = stop;
          }
        }
        offset = end + 1;
      }
      if (fence) add(fence.start, text.length);
      return units;
    }
    function footnoteIndex(source, definitions, references) {
      const entries = /* @__PURE__ */ new Map(), numbers = /* @__PURE__ */ new Map();
      for (const ref of references) {
        if (!numbers.has(ref.id)) numbers.set(ref.id, numbers.size + 1);
      }
      for (const { id, position } of definitions) {
        if (!entries.has(id)) entries.set(id, {
          number: numbers.get(id),
          markdown: source.slice(position.start.offset, position.end.offset)
        });
      }
      return entries;
    }
    function withFootnotes(markdown, footnotes) {
      const definitions = /* @__PURE__ */ new Set();
      for (const ref of markdown.matchAll(/\[\^([^\]\n]+)\]/gu)) {
        const entry = footnotes.get(ref[1]);
        if (entry) definitions.add(entry.markdown);
      }
      return definitions.size ? markdown + "\n\n" + [...definitions].join("\n\n") : markdown;
    }
    function previewMarkdown(fragment, sectionBody, identifyContext = false) {
      const lines = fragment.split("\n"), sourceLines = sectionBody.split("\n");
      const divider = /^(?:\s*\|\s*:?-+:?\s*)+\|\s*$/u;
      const preview = [];
      let fence = "";
      for (let i = 0; i < lines.length; i++) {
        const line = lines[i];
        const marker = line.match(/^ {0,3}(\x60{3,}|~{3,})(.*)$/u);
        if (fence || marker) {
          preview.push(line);
          if (!fence) fence = marker[1];
          else if (marker && marker[1].startsWith(fence) && !marker[2].trim()) fence = "";
          continue;
        }
        if (line.startsWith("|") && !lines[i - 1]?.startsWith("|") && !divider.test(lines[i + 1] || "")) {
          const where = sourceLines.findIndex((l) => l.trim() === line);
          if (where >= 0 && sourceLines.findIndex((l, index) => index > where && l.trim() === line) === -1) {
            let first = where;
            while (first > 0 && sourceLines[first - 1].trim().startsWith("|")) first--;
            if (where > first + 1 && divider.test(sourceLines[first + 1])) {
              const header = sourceLines[first].trimEnd();
              preview.push("", identifyContext ? header.replace(
                /\|?$/u,
                ' <span class="council-column-context"></span> |'
              ) : header, sourceLines[first + 1]);
            }
          }
        }
        preview.push(line.replace(/^\[\^[^\]]+\]:\s*/u, "- "));
      }
      return preview.join("\n");
    }
    function changedRanges(a, b) {
      let start = 0, endA = a.length, endB = b.length;
      while (start < endA && start < endB && a[start].key === b[start].key) start++;
      while (endA > start && endB > start && a[endA - 1].key === b[endB - 1].key) {
        endA--;
        endB--;
      }
      const n = endA - start, m = endB - start;
      if (!n && !m) return [];
      if (!n || !m) return [{ before: [start, endA], after: [start, endB] }];
      if (n * m > 1e6) {
        const positions = /* @__PURE__ */ new Map(), middle = start + m / 2;
        for (let j3 = start; j3 < endB; j3++) {
          const prior = positions.get(b[j3].key);
          if (prior === void 0 || Math.abs(j3 - middle) < Math.abs(prior - middle)) positions.set(b[j3].key, j3);
        }
        let anchor, best = Infinity;
        for (let i3 = start; i3 < endA; i3++) {
          const j3 = positions.get(a[i3].key);
          if (j3 === void 0) continue;
          const distance = Math.abs((i3 - start) / n - 0.5) + Math.abs((j3 - start) / m - 0.5);
          if (distance < best) {
            best = distance;
            anchor = [i3, j3];
          }
        }
        if (!anchor) return [{ before: [start, endA], after: [start, endB] }];
        const [i2, j2] = anchor;
        const flank = (fromA, toA, fromB, toB) => changedRanges(a.slice(fromA, toA), b.slice(fromB, toB)).map((block) => ({
          before: block.before.map((k) => fromA + k),
          after: block.after.map((k) => fromB + k)
        }));
        return [...flank(start, i2, start, j2), ...flank(i2 + 1, endA, j2 + 1, endB)];
      }
      const lengths = Array.from({ length: n + 1 }, () => new Uint32Array(m + 1));
      for (let i2 = n - 1; i2 >= 0; i2--)
        for (let j2 = m - 1; j2 >= 0; j2--)
          lengths[i2][j2] = a[start + i2].key === b[start + j2].key ? lengths[i2 + 1][j2 + 1] + 1 : Math.max(lengths[i2 + 1][j2], lengths[i2][j2 + 1]);
      const blocks = [];
      let i = 0, j = 0, oldStart = 0, newStart = 0;
      function flush() {
        if (oldStart !== i || newStart !== j)
          blocks.push({ before: [start + oldStart, start + i], after: [start + newStart, start + j] });
      }
      while (i < n || j < m) {
        if (i < n && j < m && a[start + i].key === b[start + j].key) {
          flush();
          oldStart = ++i;
          newStart = ++j;
        } else if (i < n && (j === m || lengths[i + 1][j] >= lengths[i][j + 1])) {
          i++;
        } else {
          j++;
        }
      }
      flush();
      return blocks;
    }
    function changes(before, after) {
      const a = comparisonUnits(before), b = comparisonUnits(after);
      const excerpt = (text, units, [start, end]) => start === end ? "" : text.slice(units[start].start, units[end - 1].end).trim();
      return changedRanges(a, b).map((block) => ({
        before: excerpt(before, a, block.before),
        after: excerpt(after, b, block.after)
      }));
    }
    var words = new Intl.Segmenter("zh", { granularity: "word" });
    function renderedWords(body, footnotes) {
      const tokens = [], nodes = [];
      if (!body) return { tokens, nodes };
      const walker = body.ownerDocument.createTreeWalker(body, body.ownerDocument.defaultView.NodeFilter.SHOW_TEXT);
      let offset = 0, run = "", block, region, group = -1, link = "";
      function flush() {
        const base = offset - run.length;
        for (const { segment, index, isWordLike } of words.segment(run)) {
          if (segment.trim()) tokens.push({
            key: "text\0" + link + "\0" + segment,
            start: base + index,
            end: base + index + segment.length,
            group,
            weight: isWordLike ? segment.length : 0
          });
        }
        run = "";
      }
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        const el = node.parentElement;
        if (!node.length || el.closest(".footnotes,[hidden],[aria-hidden=true],.council-history-context,script,style,svg")) continue;
        const button2 = el.closest("button");
        if (button2 && !button2.dataset.footref) continue;
        const currentBlock = el.closest("p,li,td,th,pre,h1,h2,h3,h4,h5,h6,blockquote") || body;
        const currentRegion = el.closest("tr") || currentBlock;
        const currentLink = el.closest("a")?.getAttribute("href") || "";
        if (currentBlock !== block || currentRegion !== region || currentLink !== link || button2) flush();
        if (currentRegion !== region) {
          region = currentRegion;
          group++;
        }
        block = currentBlock;
        link = currentLink;
        nodes.push({ node, start: offset, end: offset + node.length });
        if (button2) {
          const id = button2.dataset.footref;
          tokens.push({
            key: "ref\0" + id + "\0" + (footnotes?.get(id)?.markdown || ""),
            start: offset,
            end: offset + node.length,
            group,
            weight: 1
          });
        } else run += node.data;
        offset += node.length;
      }
      flush();
      return { tokens, nodes };
    }
    function inlineRanges(old, updated) {
      const edits = changedRanges(old, updated);
      if (!edits.length || !old.length || !updated.length || old[0].group === old.at(-1).group && updated[0].group === updated.at(-1).group)
        return edits;
      const runs = [], pairs = /* @__PURE__ */ new Map(), bestOld = /* @__PURE__ */ new Map(), bestNew = /* @__PURE__ */ new Map();
      let i = 0, j = 0;
      for (const edit of [...edits, { before: [old.length, old.length], after: [updated.length, updated.length] }]) {
        while (i < edit.before[0]) {
          const a = old[i].group, b = updated[j].group, key = a + ":" + b;
          let pair = pairs.get(key);
          if (!pair) {
            pair = { a, b, weight: 0 };
            pairs.set(key, pair);
          }
          const start = i, next = j;
          let weight = 0;
          while (i < edit.before[0] && old[i].group === a && updated[j].group === b) {
            weight += old[i].weight;
            i++;
            j++;
          }
          pair.weight += weight;
          runs.push({ start, next, count: i - start, weight, pair });
        }
        i = edit.before[1];
        j = edit.after[1];
      }
      for (const pair of pairs.values()) {
        if (pair.weight > (bestOld.get(pair.a)?.weight || 0)) bestOld.set(pair.a, pair);
        if (pair.weight > (bestNew.get(pair.b)?.weight || 0)) bestNew.set(pair.b, pair);
      }
      const result = [];
      i = 0;
      j = 0;
      for (const { start, next, count, weight, pair } of runs) {
        const wholeBlock = weight > 0 && (old[start - 1]?.group !== pair.a && old[start + count]?.group !== pair.a || updated[next - 1]?.group !== pair.b && updated[next + count]?.group !== pair.b);
        if ((bestOld.get(pair.a) !== pair || bestNew.get(pair.b) !== pair) && (count < 2 || weight < 8) && !wholeBlock) continue;
        if (i < start || j < next) result.push({ before: [i, start], after: [j, next] });
        i = start + count;
        j = next + count;
      }
      if (i < old.length || j < updated.length) result.push({ before: [i, old.length], after: [j, updated.length] });
      return result;
    }
    function markRuns({ nodes, tokens }, blocks, side, tag, cls) {
      const ranges = [];
      for (const block of blocks) {
        const [first, end] = block[side];
        if (first !== end) ranges.push({ start: tokens[first].start, end: tokens[end - 1].end });
      }
      let index = 0;
      for (const { node, start, end } of nodes) {
        while (index < ranges.length && ranges[index].end <= start) index++;
        if (index === ranges.length) break;
        if (ranges[index].start >= end || !node.data.trim()) continue;
        const fragment = node.ownerDocument.createDocumentFragment();
        let cursor = 0;
        for (let i = index; i < ranges.length && ranges[i].start < end; i++) {
          const left = Math.max(start, ranges[i].start) - start;
          const right = Math.min(end, ranges[i].end) - start;
          if (cursor < left) fragment.append(node.data.slice(cursor, left));
          const mark = node.ownerDocument.createElement(tag);
          mark.className = cls;
          mark.textContent = node.data.slice(left, right);
          fragment.append(mark);
          cursor = right;
        }
        if (cursor < node.length) fragment.append(node.data.slice(cursor));
        node.replaceWith(fragment);
      }
    }
    function markRevisions(before, after, oldFootnotes, newFootnotes) {
      const old = renderedWords(before, oldFootnotes), updated = renderedWords(after, newFootnotes);
      const blocks = inlineRanges(old.tokens, updated.tokens);
      markRuns(old, blocks, "before", "del", "council-revision-removed");
      markRuns(updated, blocks, "after", "mark", "council-revision-added");
    }
    module2.exports = {
      headingName,
      outline,
      orderEditions,
      pairSections,
      timeline,
      changes,
      previewMarkdown,
      footnoteIndex,
      withFootnotes,
      inlineRanges,
      markRevisions
    };
  }
});

// council-standards/edition-browser.cjs
var require_edition_browser = __commonJS({
  "council-standards/edition-browser.cjs"(exports2, module2) {
    var { Modal: Modal2 } = require("obsidian");
    var { button: button2 } = require_controls();
    var { ReaderFind: ReaderFind2 } = require_reader_find();
    var { changes, markRevisions } = require_protocol_history();
    function excerpt(part, source) {
      const body = part.createDiv({ cls: "council-value" });
      let rows;
      for (const line of source.split("\n")) {
        const text = line.trim().replace(/\*\*([^*]+)\*\*/gu, "$1").replace(/<br\s*\/?>/giu, " ");
        if (/^\|.*\|$/u.test(text)) {
          if (/^\|(?:\s*:?-+:?\s*\|)+$/u.test(text)) continue;
          if (!rows) rows = body.createEl("table").createEl("tbody");
          const row = rows.createEl("tr");
          for (const cell of text.slice(1, -1).split(/(?<!\\)\|/u))
            row.createEl("td", { text: cell.trim().replaceAll("\\|", "|") });
          continue;
        }
        rows = null;
        if (!text) continue;
        if (/^#{1,6}\s/u.test(text)) body.createEl("strong", { text: text.replace(/^#{1,6}\s+/u, "") });
        else body.createEl("p", { text: text.replace(/^\*([^*]+)\*$/u, "$1").replace(/^>\s+/u, "") });
      }
      return body;
    }
    var EditionBrowser2 = class extends Modal2 {
      constructor(view, query) {
        super(view.app);
        this.view = view;
        this.reviewed = view.reviewed;
        this.query = query;
        this.scope.register(["Mod"], "f", () => {
          this.find?.open();
          return false;
        });
      }
      async onOpen() {
        this.modalEl.addClass("council-editions");
        this.titleEl.setText("历史版本");
        this.contentEl.createEl("p", { cls: "council-status", text: "正在读取各版原稿…" });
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
      render({ versions, unordered, current }) {
        this.contentEl.empty();
        const layout = this.contentEl.createDiv({ cls: "council-edition-layout" });
        const nav = layout.createEl("nav", { attr: { "aria-label": "各版全文" } });
        const panel = layout.createDiv({ cls: "council-edition-panel" });
        const scroller = panel.createDiv({ cls: "council-edition-scroll", attr: { tabindex: "0" } });
        this.find = new ReaderFind2(panel, () => ({ root: scroller, scroller }), "查找版本变更，含已删除的文字");
        panel.prepend(this.find.bar);
        const message = panel.createDiv({ cls: "council-status" });
        this.find.bar.after(message);
        const pairs = [];
        let selected = null;
        const select = (pair) => {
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
        const all = button2(nav, "全部版本变更", "all-changes", () => select(null));
        const add = (version, predecessor, uncertain = false) => {
          const row = nav.createDiv({ cls: "council-edition-row", attr: { "data-version": version.hash } });
          const here = this.reviewed.hash === version.hash;
          const label = [
            current?.hash === version.hash ? "最新版" : "",
            here ? "正在阅读" : "",
            uncertain ? "顺序未确定" : ""
          ].filter(Boolean);
          if (label.length) row.createEl("small", { text: label.join(" · ") });
          row.createEl("strong", { text: version.edition });
          const actions = row.createDiv();
          button2(actions, here ? "返回全文" : "打开全文", "open-edition", async () => {
            if (here && this.reviewed === this.view.reviewed) return this.close();
            const leaf = await this.view.openEdition(version);
            this.close();
            this.app.workspace.setActiveLeaf(leaf, { focus: true });
          });
          const older = uncertain ? version : predecessor;
          const revised = uncertain ? current : version;
          if (!older || !revised) return;
          const group = scroller.createEl("section", { cls: "council-edition-pair" });
          const pair = { group };
          pairs.push(pair);
          pair.button = button2(actions, uncertain ? "对照最新版" : "与上版对比", "edition-changes", () => select(pair));
          group.createEl("h3", { text: older.edition + (uncertain ? " 与 " : " → ") + revised.edition, attr: { "data-find-skip": "" } });
          const blocks = changes(older.body, revised.body);
          if (!blocks.length) group.createEl("p", { cls: "council-status", text: "没有正文变更。", attr: { "data-find-skip": "" } });
          for (const block of blocks) {
            const card = group.createDiv({ cls: "council-edition-change" });
            const side = (text, name, label2) => {
              if (!text) return null;
              const part = card.createDiv({ cls: "council-edition-" + name });
              part.createEl("small", { text: label2, attr: { "data-find-skip": "" } });
              return excerpt(part, text);
            };
            const before = side(block.before, "before", block.after ? "原文" : "删除");
            const after = side(block.after, "after", block.before ? "修订后" : "新增");
            if (before && after && block.before.length + block.after.length < 1200)
              markRevisions(before, after);
          }
        };
        for (let i = versions.length - 1; i >= 0; i--) add(versions[i], versions[i - 1]);
        for (const version of unordered) add(version, null, true);
        this.find.onResults = (ranges, query) => {
          const hits = new Set(ranges.map((r) => r.startContainer.parentElement.closest(".council-edition-change")));
          for (const pair of pairs) {
            let count = 0;
            for (const card of pair.group.querySelectorAll(".council-edition-change")) {
              card.toggleAttribute("data-no-hit", !!query && !hits.has(card));
              if (hits.has(card)) count++;
            }
            pair.group.toggleAttribute("data-no-hit", !!query && !count);
          }
          message.setText(!pairs.length ? "目前只有这一版，暂无可对照的变更。" : query && !hits.size ? selected ? "这两版没有匹配的变更，可切换到全部版本。" : "历次变更中没有匹配的文字。" : "");
          message.hidden = !message.textContent;
        };
        this.find.input.value = this.query;
        select(null);
      }
    };
    module2.exports = { EditionBrowser: EditionBrowser2 };
  }
});

// council-standards/protocol-annotations.cjs
var require_protocol_annotations = __commonJS({
  "council-standards/protocol-annotations.cjs"(exports2, module2) {
    var compact = (text) => text.replace(/\s/g, "");
    var headers = "h1,h2,h3,h4,h5,h6";
    var svgNamespace = "http://www.w3.org/2000/svg";
    function passageIndex(article, originalRows) {
      const pending = [article];
      const parts = [];
      let text = "", heading = null;
      while (pending.length) {
        const node = pending.pop();
        if (node.nodeType !== 3) {
          if (node.matches?.("button,script,style,[hidden],.council-table-tools,.heading-collapse-indicator,.collapse-indicator"))
            continue;
          const children = originalRows?.get(node) || node.childNodes;
          for (let i = children.length - 1; i >= 0; i--) pending.push(children[i]);
          continue;
        }
        const parent = node.parentElement;
        const value = compact(node.data);
        if (!value.length) continue;
        const title = parent.closest(headers);
        if (title) heading = title;
        parts.push({ node, start: text.length, end: text.length + value.length, heading, title });
        text += value;
      }
      return { text, parts };
    }
    function selectedPassage(article, originalRows, whole = "整篇方案") {
      const selection = article.ownerDocument.getSelection();
      if (!selection?.rangeCount || selection.isCollapsed) return {};
      const range = selection.getRangeAt(0);
      if (!article.contains(range.commonAncestorContainer)) return {};
      const index = passageIndex(article, originalRows);
      const pieces = [];
      for (const part of index.parts) {
        const { node } = part;
        if (!range.intersectsNode(node) || node.parentElement.closest(".council-table-filtered")) continue;
        const from = range.startContainer === node ? range.startOffset : 0;
        const to = range.endContainer === node ? range.endOffset : node.length;
        const piece = node.data.slice(from, to);
        if (piece) pieces.push({
          node,
          piece,
          heading: part.heading,
          start: part.start + compact(node.data.slice(0, from)).length
        });
      }
      pieces.sort((a, b) => a.node.compareDocumentPosition(b.node) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1);
      const ranges = [];
      for (const { start, piece } of pieces) {
        const end = start + compact(piece).length;
        if (end === start) continue;
        if (ranges.at(-1)?.[1] === start) ranges.at(-1)[1] = end;
        else ranges.push([start, end]);
      }
      if (!ranges.length) return {};
      const rendered = selection.toString().trim(), joined = pieces.map((p) => p.piece).join("").trim();
      const anchor = {
        section: pieces[0].heading?.textContent || whole,
        quote_start: ranges[0][0],
        quote: compact(rendered) === compact(joined) ? rendered : joined,
        ...ranges.length > 1 ? { quote_ranges: ranges } : {}
      };
      if (whole === "整篇讨论" && !locate(index, anchor, true)) anchor.quote_ambiguous = true;
      return anchor;
    }
    function locate(index, props, earlierDraft = false) {
      if (earlierDraft && (props.quote_ranges || props.quote_ambiguous)) return null;
      const whole = props.section === "整篇方案" || props.section === "整篇讨论";
      const quote = compact(props.quote || "");
      if (!quote) {
        if (whole) return null;
        const title = index.parts.filter((p) => p.title && p.title.textContent === props.section);
        if (!title.length || title[0].title !== title.at(-1).title) return null;
        return { start: title[0].start, end: title.at(-1).end };
      }
      const inSection = (start) => whole || index.parts.find((p) => p.end > start)?.heading?.textContent === props.section;
      const offset = earlierDraft ? null : props.quote_start;
      if (Number.isSafeInteger(offset) && offset >= 0 && index.text.startsWith(quote, offset) && inSection(offset))
        return { start: offset, end: offset + quote.length };
      let found;
      for (let at = index.text.indexOf(quote); at !== -1; at = index.text.indexOf(quote, at + 1)) {
        if (!inSection(at)) continue;
        if (found !== void 0) return null;
        found = at;
      }
      return found === void 0 ? null : { start: found, end: found + quote.length };
    }
    var ProtocolAnnotations = class {
      constructor(article, originalRows, sidebar) {
        this.article = article;
        this.originalRows = originalRows;
        this.sidebar = sidebar;
      }
      update(roots, draftHash = null) {
        const { article } = this;
        this.sidebar.marks.clear();
        const parents = /* @__PURE__ */ new Set();
        for (const mark of article.querySelectorAll(".council-comment-anchor")) {
          parents.add(mark.parentNode);
          mark.replaceWith(...mark.childNodes);
        }
        for (const parent of parents) parent.normalize();
        const index = passageIndex(article, this.originalRows);
        const ranges = [];
        for (const root of roots) {
          const earlier = draftHash !== null && root.properties.content_sha256 !== draftHash;
          const pieces = !earlier && root.properties.quote_ranges;
          if (Array.isArray(pieces) && pieces.length && pieces.every((p) => Array.isArray(p) && p.length === 2 && p.every(Number.isSafeInteger) && p[0] >= 0 && p[0] < p[1] && p[1] <= index.text.length) && pieces.map(([a, b]) => index.text.slice(a, b)).join("") === compact(root.properties.quote || "")) {
            for (const [start, end] of pieces) ranges.push({ start, end, root });
            continue;
          }
          const range = locate(index, root.properties, earlier);
          if (range) ranges.push({ ...range, root });
        }
        const focusable = /* @__PURE__ */ new Set();
        for (const { node, start, end } of index.parts) {
          const hits = ranges.filter((r) => r.start < end && r.end > start);
          if (!hits.length) continue;
          const cuts = /* @__PURE__ */ new Set([start, end]);
          for (const hit of hits) {
            cuts.add(Math.max(start, hit.start));
            cuts.add(Math.min(end, hit.end));
          }
          const boundaries = [...cuts].sort((a, b) => a - b);
          const offsets = [];
          for (let i = 0; i < node.length; i++) if (/\S/.test(node.data[i])) offsets.push(i);
          const fragment = node.ownerDocument.createDocumentFragment();
          let raw = 0;
          for (let i = 1; i < boundaries.length; i++) {
            const from = boundaries[i - 1], to = boundaries[i];
            const threads = hits.filter((r) => r.start <= from && r.end >= to).map((r) => r.root);
            if (!threads.length) continue;
            const a = offsets[from - start], b = offsets[to - start - 1] + 1;
            fragment.append(node.data.slice(raw, a));
            const mark = node.parentElement.namespaceURI === svgNamespace ? node.ownerDocument.createElementNS(svgNamespace, "tspan") : node.ownerDocument.createElement("span");
            mark.setAttribute("class", "council-comment-anchor");
            mark.textContent = node.data.slice(a, b);
            mark.setAttribute("role", "button");
            const group = threads.map((r) => r.id).join("/");
            mark.tabIndex = focusable.has(group) ? -1 : 0;
            focusable.add(group);
            this.sidebar.bindMark(mark, threads);
            fragment.append(mark);
            raw = b;
          }
          fragment.append(node.data.slice(raw));
          node.replaceWith(fragment);
        }
      }
    };
    module2.exports = { ProtocolAnnotations, selectedPassage, locate };
  }
});

// council-standards/reading-tables.cjs
var require_reading_tables = __commonJS({
  "council-standards/reading-tables.cjs"(exports2, module2) {
    var originalRows = /* @__PURE__ */ new WeakMap();
    var collator = new Intl.Collator("zh-CN", { numeric: true, sensitivity: "base" });
    function cellText(cell) {
      if (!cell) return "";
      const copy = cell.cloneNode(true);
      for (const br of copy.querySelectorAll("br")) br.replaceWith(" ");
      return copy.textContent.replace(/\s+/g, " ").trim();
    }
    function numeric(text) {
      if (!/^[+-]?(?:(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?%?$/i.test(text)) return NaN;
      return Number(text.replace(/[,％%]/g, "")) / (text.endsWith("%") ? 100 : 1);
    }
    function compare(left, right, direction) {
      if (!left || !right) return Number(!left) - Number(!right);
      const a = numeric(left), b = numeric(right);
      if (Number.isFinite(a) && Number.isFinite(b)) return direction * (a - b);
      if (Number.isFinite(a) !== Number.isFinite(b)) return direction * (Number.isFinite(a) ? -1 : 1);
      return direction * collator.compare(left, right);
    }
    function enableTable(table, setIcon2) {
      const header = table.tHead?.rows[0];
      if (!header?.cells.length || !table.tBodies.length || originalRows.has(table.tBodies[0])) return;
      const labels = [...header.cells].map((cell, i) => cellText(cell) || "第 " + (i + 1) + " 列");
      const groups = [], all = [];
      for (const body of table.tBodies) {
        const rows = [...body.rows];
        originalRows.set(body, rows);
        let group = { body, rows: [] };
        groups.push(group);
        for (const row of rows) {
          const cells = [...row.cells], values = cells.map(cellText);
          const bold = cells[0]?.querySelector("strong,b");
          const isHeading = labels.length > 1 && values[0] && values.slice(1).every((v) => !v) && (cells[0].colSpan === labels.length || bold && cellText(bold) === values[0]);
          if (isHeading) {
            group = { body, heading: row, rows: [] };
            groups.push(group);
          } else {
            const entry = { row, values };
            group.rows.push(entry);
            all.push(entry);
          }
        }
      }
      const status = table.ownerDocument.createElement("div");
      status.className = "council-table-tools council-table-status";
      status.hidden = true;
      table.after(status);
      const count = status.createSpan({ attr: { "aria-live": "polite" } });
      const reset = status.createEl("button", { text: "重置本表", attr: { type: "button" } });
      const popup = table.ownerDocument.createElement("div");
      popup.className = "council-table-tools council-column-menu";
      popup.setAttribute("popover", "auto");
      popup.setAttribute("role", "dialog");
      status.after(popup);
      const filters = /* @__PURE__ */ new Map(), triggers = [];
      let sort = null, active = -1, visible = all.length;
      function update(reorder = false) {
        visible = 0;
        for (const group of groups) {
          let matches = 0;
          for (const { row, values } of group.rows) {
            const show = [...filters].every(([i, f]) => {
              const value = values[i] || "";
              return (f.exact === null || value === f.exact) && value.toLocaleLowerCase().includes(f.query);
            });
            row.classList.toggle("council-table-filtered", !show);
            if (show) matches++;
          }
          if (group.heading) group.heading.classList.toggle("council-table-filtered", filters.size > 0 && !matches);
          visible += matches;
          if (reorder) {
            const ordered = sort ? group.rows.slice().sort((a, b) => compare(a.values[sort.i] || "", b.values[sort.i] || "", sort.direction)) : group.rows;
            if (group.heading) group.body.append(group.heading);
            for (const { row } of ordered) group.body.append(row);
          }
        }
        for (const [i, trigger] of triggers.entries()) {
          const direction = sort?.i === i ? sort.direction : 0;
          const filtered = filters.has(i);
          trigger.classList.toggle("is-active", !!direction || filtered);
          setIcon2(trigger, direction ? direction > 0 ? "arrow-up" : "arrow-down" : "list-filter");
          const title = labels[i] + " · 筛选与排序" + (filtered ? " · 已筛选" : "") + (direction ? direction > 0 ? " · 升序" : " · 降序" : "");
          trigger.title = title;
          trigger.setAttribute("aria-label", title);
          if (direction) header.cells[i].setAttribute("aria-sort", direction > 0 ? "ascending" : "descending");
          else header.cells[i].removeAttribute("aria-sort");
        }
        status.hidden = !filters.size && !sort;
        count.textContent = "显示 " + visible + " / " + all.length + " 行";
        const feedback = popup.querySelector(".council-column-count");
        if (feedback) feedback.textContent = count.textContent;
      }
      function open(i) {
        if (active === i && popup.matches(":popover-open")) {
          popup.hidePopover();
          return;
        }
        active = i;
        popup.empty();
        popup.setAttribute("aria-label", labels[i] + "的筛选与排序");
        popup.createEl("strong", { text: labels[i] });
        const sorts = popup.createDiv({ cls: "council-column-sorts" });
        for (const [direction, label] of [[1, "升序"], [-1, "降序"], [0, "原顺序"]]) {
          const action = sorts.createEl("button", { text: label, attr: {
            type: "button",
            "aria-pressed": String(direction ? sort?.i === i && direction === sort.direction : !sort)
          } });
          action.onclick = () => {
            sort = direction ? { i, direction } : null;
            update(true);
            popup.hidePopover();
            triggers[i].focus({ preventScroll: true });
          };
        }
        const current = filters.get(i);
        const search = popup.createEl("input", { attr: {
          type: "search",
          placeholder: "输入关键词",
          "aria-label": "按本列关键词筛选"
        } });
        search.value = current?.text || "";
        const exact = popup.createEl("select", { attr: { "aria-label": "按本列值筛选" } });
        exact.createEl("option", { text: "全部值", attr: { value: "all" } });
        const values = [...new Set(all.map((r) => r.values[i] || ""))].sort(collator.compare);
        for (const [index, value] of values.entries()) {
          const option = exact.createEl("option", { text: value || "（空白）", attr: { value: String(index) } });
          option.selected = current?.exact === value;
        }
        function filter() {
          const value = exact.value === "all" ? null : values[Number(exact.value)];
          const query = search.value.trim().toLocaleLowerCase();
          if (value === null && !query) filters.delete(i);
          else filters.set(i, { exact: value, query, text: search.value });
          update();
        }
        search.oninput = exact.onchange = filter;
        const footer = popup.createDiv({ cls: "council-column-footer" });
        footer.createSpan({ cls: "council-column-count", text: count.textContent, attr: { "aria-live": "polite" } });
        const clear = footer.createEl("button", { text: "清除此列筛选", attr: { type: "button" } });
        clear.onclick = () => {
          search.value = "";
          exact.value = "all";
          filter();
        };
        if (!popup.matches(":popover-open")) popup.showPopover();
        triggers[i].setAttribute("aria-expanded", "true");
        const rect = triggers[i].getBoundingClientRect(), win = table.ownerDocument.defaultView;
        popup.style.left = Math.max(8, Math.min(rect.left, win.innerWidth - popup.offsetWidth - 8)) + "px";
        popup.style.top = (rect.bottom + 4 + popup.offsetHeight <= win.innerHeight - 8 ? rect.bottom + 4 : Math.max(8, rect.top - popup.offsetHeight - 4)) + "px";
        search.focus({ preventScroll: true });
      }
      for (const [i, cell] of [...header.cells].entries()) {
        const trigger = cell.createEl("button", { cls: "council-column-trigger", attr: {
          type: "button",
          "aria-haspopup": "dialog",
          "aria-expanded": "false"
        } });
        trigger.onclick = (e) => {
          e.stopPropagation();
          open(i);
        };
        triggers.push(trigger);
      }
      popup.ontoggle = () => {
        for (const [i, trigger] of triggers.entries())
          trigger.setAttribute("aria-expanded", String(i === active && popup.matches(":popover-open")));
      };
      reset.onclick = () => {
        filters.clear();
        sort = null;
        update(true);
        popup.hidePopover();
      };
      update();
      return () => {
        for (const body of table.tBodies) {
          const rows = originalRows.get(body);
          if (rows) for (const row of rows) {
            row.classList.remove("council-table-filtered");
            if (sort) body.append(row);
          }
          originalRows.delete(body);
        }
        for (const trigger of triggers) {
          trigger.parentElement?.removeAttribute("aria-sort");
          trigger.remove();
        }
        popup.remove();
        status.remove();
      };
    }
    function enableTables(root, setIcon2) {
      const tables = root.matches("table") ? [root] : root.querySelectorAll("table");
      const cleanups = [...tables].map((t) => enableTable(t, setIcon2)).filter(Boolean);
      if (cleanups.length) return () => {
        for (const cleanup of cleanups) cleanup();
      };
    }
    module2.exports = { enableTables, originalRows };
  }
});

// council-standards/plugin.cjs
var {
  Plugin,
  Modal,
  Notice,
  MarkdownView,
  FileView,
  Component,
  MarkdownRenderer,
  Scope,
  stringifyYaml,
  MarkdownRenderChild,
  setIcon
} = require("obsidian");
var { spawn } = require("child_process");
var fs = require("fs");
var os = require("os");
var net = require("net");
var crypto = require("crypto");
var path = require("path");
var { button, field, readReviewNote, ensureFolder } = require_controls();
var discussions = require_discussions();
var { CommentSidebar } = require_comment_sidebar();
var { ReaderFind } = require_reader_find();
var { EditionBrowser } = require_edition_browser();
var historyTools = require_protocol_history();
var annotationTools = require_protocol_annotations();
var tableTools = require_reading_tables();
var BASE = "Standards/规范总览.base";
var REVIEW_FOLDER = "Standards/维护资料/审阅/";
var CONTRACT_PAGE = "Standards/三级 · 项目证据契约/查看项目证据契约.md";
var PROTOCOL_VIEW = "council-protocol-review";
var PROTOCOL_COMMENTS = "Protocols/维护资料/评论";
var PROTOCOL_HISTORY = "Protocols/维护资料/历史版本";
var LEVELS = { required: "强制", default: "默认偏好", advisory: "建议" };
var CATEGORIES = ["通用科研规范", "通用科研规范/数值一致性", "展示与写作规范", "展示与写作规范/表格格式", "通用工作规范"];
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
      const digest = crypto.createHash("sha256").update(vault).digest("hex").slice(0, 16);
      address = path.join("/tmp", "council-" + process.getuid() + "-" + digest, "editor.sock");
    }
    return new Promise((resolve, reject) => {
      const socket = net.createConnection(address);
      let buffer = "";
      socket.setEncoding("utf8");
      socket.setTimeout(12e3, () => socket.destroy(new Error("本地 Accrelith 编辑服务响应超时")));
      socket.on("error", (error) => reject(new Error("本地 Accrelith 编辑服务 · " + error.message)));
      socket.on("connect", () => socket.write(JSON.stringify({ vault, request }) + "\n"));
      socket.on("data", (chunk) => {
        buffer += chunk;
      });
      socket.on("end", () => {
        try {
          const reply = JSON.parse(buffer);
          if (reply.error) throw new Error(reply.error);
          resolve(reply.result);
        } catch (error) {
          reject(error);
        }
      });
    });
  }
  const pluginSkill = path.join(os.homedir(), ".codex", "skills", "accrelith");
  const root = process.env.ACCRELITH_DIRECTORY || process.env.OPPEN_COUNCIL_DIRECTORY || path.resolve(fs.realpathSync(pluginSkill), "../..");
  const python = path.join(root, "council", ".venv", ...process.platform === "win32" ? ["Scripts", "python.exe"] : ["bin", "python"]);
  const helper = path.join(root, "skills", "accrelith", "scripts", "accrelith.py");
  return new Promise((resolve, reject) => {
    const worker = spawn(
      python,
      [helper, "standards", "vault-action", "--in-vault", app.vault.adapter.getBasePath()],
      { stdio: ["pipe", "pipe", "pipe"], windowsHide: true }
    );
    let stdout = "", stderr = "";
    worker.on("error", reject);
    worker.stdin.on("error", reject);
    worker.stdout.setEncoding("utf8").on("data", (chunk) => {
      stdout += chunk;
    });
    worker.stderr.setEncoding("utf8").on("data", (chunk) => {
      stderr += chunk;
    });
    worker.on("close", (code) => {
      if (code !== 0) return reject(new Error(stderr.trim() || "Accrelith 操作失败"));
      try {
        resolve(JSON.parse(stdout));
      } catch (error) {
        reject(error);
      }
    });
    worker.stdin.end(JSON.stringify(request));
  });
}
var StandardForm = class {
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
    this.contentEl.createEl("h2", { text: status.title });
    const version = status.effective_version ? "当前生效 v" + status.effective_version : status.version ? "最近确认 v" + status.version : "";
    this.contentEl.createEl("p", { cls: "council-status", text: [status.level_name, status.state, version].filter(Boolean).join(" · ") });
    if (status.problem) this.contentEl.createEl("p", { text: status.problem });
    if (page === "auto") page = pendingReview(status) ? "review" : "edit";
    if (page === "edit" && !status.problem && status.state !== "已合并") this.editor();
    else if (page === "retire" && status.current?.state === "active") this.retirement();
    else this.review();
  }
  async act(request, message, next) {
    try {
      await runLocal(this.plugin.app, { id: this.status.id, ...request });
    } catch (error) {
      const checking = request.action === "confirm";
      if (checking) new Notice(error.message, 9e3);
      let alert = this.contentEl.querySelector(".council-form-error");
      if (!alert) alert = this.contentEl.createDiv({ cls: "council-form-error", attr: { role: "alert" } });
      alert.empty();
      alert.createSpan({ text: error.message });
      button(
        alert,
        checking ? "重新审阅" : "重新载入工作稿",
        "reload",
        () => this.navigate(checking ? "review" : "edit")
      );
      return;
    }
    new Notice(message);
    await this.navigate(next);
  }
  confirmation(review, saveOpenNote) {
    const scope = review.draft.when || {};
    const level = scope.project ? 3 : scope.methods?.length ? 2 : 1;
    if (Math.min(this.status.level, level) < 3) {
      this.contentEl.createEl("h4", { text: "全局规范变更" });
      this.contentEl.createEl("p", { text: "本次适用层级 L" + level + " · " + review.scope.join("；") });
      if (review.proposal_review) {
        this.contentEl.createEl("p", { text: "现行规范的缺口 · " + review.proposal_review.gap });
        this.contentEl.createEl("p", { text: "对其他项目的影响 · " + review.proposal_review.impact });
      }
    }
    const actions = this.contentEl.createDiv({ cls: "council-confirm-actions" });
    const label = review.enabled ? "确认生效" : "确认停用";
    button(actions, label, "confirm", async () => {
      if (saveOpenNote) await saveOpenNote();
      await this.act(
        { action: "confirm", token: review.token },
        review.enabled ? "规范已生效" : "规范已停用"
      );
    }, review.enabled ? "mod-cta" : "mod-warning");
    actions.createSpan({ text: "确认后为 v" + review.next_version });
  }
  editor() {
    const { body, review, current, category, token } = this.status;
    const root = this.contentEl.createDiv({ cls: "council-fields" });
    const toggleRow = root.createDiv({ cls: "council-toggle-row" });
    const toggle = toggleRow.createEl("label", { cls: "council-toggle" });
    const active = toggle.createEl("input", { attr: { type: "checkbox", "data-council-field": "enabled" } });
    const effective = current?.state === "active";
    active.checked = review?.enabled ?? effective;
    toggle.createSpan({ text: "启用" });
    const enableHint = toggleRow.createSpan({ cls: "council-toggle-hint", attr: { "aria-live": "polite" } });
    const requirement = field(root, "文字描述", "requirement", body.requirement, { multiline: 5 });
    const strength = field(root, "强度", "strength", body.strength, { choices: LEVELS });
    const subject = field(root, "领域", "category", review?.category || category, { placeholder: "通用科研规范/数值一致性" });
    const options = root.createEl("datalist", { attr: { id: "council-subjects-" + crypto.randomUUID() } });
    for (const text of /* @__PURE__ */ new Set([category, ...CATEGORIES])) options.createEl("option", { attr: { value: text } });
    subject.setAttr("list", options.id);
    const actions = this.contentEl.createDiv({ cls: "council-actions" });
    button(actions, "保存工作稿", "save-draft", () => this.act({
      action: "save-human",
      token,
      controls: {
        enabled: active.checked,
        requirement: requirement.value,
        strength: strength.value,
        category: subject.value.trim()
      }
    }, "已保存工作稿", "review"), "mod-cta");
    const saved = review?.modified && button(actions, "审阅已保存的修改", "review-saved", () => this.navigate("review"));
    const initial = { enabled: active.checked, requirement: requirement.value, strength: strength.value, category: subject.value };
    const changed = () => {
      const dirty = active.checked !== initial.enabled || requirement.value !== initial.requirement || strength.value !== initial.strength || subject.value !== initial.category;
      this.onDirty?.(dirty);
      if (saved) saved.disabled = dirty;
      enableHint.textContent = active.checked === effective ? "" : active.checked ? "保存并确认后启用" : "保存并确认后停用";
    };
    changed();
    root.addEventListener("input", changed);
  }
  review() {
    const status = this.status, review = pendingReview(status);
    if (review) {
      this.confirmation(review);
      this.contentEl.createEl("p", { text: status.scope.join(" · "), cls: "council-status" });
      const current = status.current;
      const original = current?.body || {};
      const diffs = [
        ["文字描述", original.requirement, review.draft.requirement],
        ["启用", current ? current.state === "active" ? "启用" : "停用" : null, review.enabled ? "启用" : "停用"],
        ["强度", LEVELS[original.strength], LEVELS[review.draft.strength]],
        ["领域", review.confirmed_category, review.category]
      ];
      let count = 0;
      for (const [label, old, next] of diffs) {
        if (old === next) continue;
        count++;
        this.contentEl.createEl("h4", { text: label });
        if (old != null) this.contentEl.createEl("p", { text: "上次确认\n" + old, cls: "council-value" });
        this.contentEl.createEl("p", { text: current ? "本次工作稿\n" + next : next, cls: "council-value" });
      }
      if (!count) this.contentEl.createEl("p", { text: "Codex 更新了这条规范的执行设置。" });
      if (status.execution.mode === "required_check") this.contentEl.createEl("p", { text: "交付时须运行此规范已登记的核查工具。" });
    } else if (status.body.requirement) this.contentEl.createEl("p", { text: status.body.requirement });
    const actions = this.contentEl.createDiv({ cls: "council-actions" });
    if (status.state === "工作稿缺失") button(actions, "恢复工作稿", "restore", () => this.act({ action: "restore", token: status.token }, "已恢复上次确认的工作稿", "review"));
    if (!status.problem && status.state !== "已合并") button(actions, "编辑规范", "edit", () => this.navigate("edit"));
    if (status.current?.state === "active" && (!status.problem || status.state === "工作稿缺失"))
      button(actions, "停用规范", "review-retire", () => this.navigate("retire"));
  }
  retirement() {
    this.contentEl.createEl("p", { text: "确认后，Codex 在新任务中停止匹配这条规范。历次确认仍可在总览的「已停用」中查看。" });
    button(this.contentEl, "确认停用", "retire", () => this.act({ action: "retire", token: this.status.token }, "规范已停用"), "mod-warning");
  }
};
var StandardModal = class extends Modal {
  constructor(plugin, status, page) {
    super(plugin.app);
    this.plugin = plugin;
    this.status = status;
    this.page = page;
  }
  onOpen() {
    this.modalEl.addClass("council-standard-modal");
    new StandardForm(this.plugin, this.contentEl, this.status, async (page) => {
      this.close();
      if (page) await this.plugin.show(this.status.id, page);
    }).render(this.page);
  }
  onClose() {
    this.contentEl.empty();
  }
};
var ContractModal = class extends Modal {
  constructor(plugin, projects) {
    super(plugin.app);
    this.projects = projects;
  }
  onOpen() {
    this.contentEl.createEl("h2", { text: "项目证据契约" });
    const choose = field(this.contentEl, "项目", "contract-project", "", { choices: { "": "选择项目", ...Object.fromEntries(this.projects.map((p) => [p.id, p.name])) } });
    const rows = this.contentEl.createDiv(), detail = this.contentEl.createDiv();
    choose.onchange = async () => {
      rows.empty();
      detail.empty();
      const project = choose.value;
      if (!project) return;
      try {
        const refs = await runLocal(this.app, { action: "contracts", project_id: project });
        if (project !== choose.value) return;
        if (!refs.length) rows.createEl("p", { text: "此项目尚未关联已确认的项目契约或产物规格。" });
        for (const ref of refs) button(rows, ref.role + " · " + ref.owner + " · " + ref.question_id + " v" + ref.version, "read-contract", async () => {
          const record = await runLocal(this.app, { action: "contract", project_id: project, binding: ref });
          if (project !== choose.value) return;
          detail.empty();
          detail.createEl("h3", { text: record.title });
          detail.createEl("p", { text: record.text, cls: "council-value" });
          detail.createEl("small", { text: "已确认 v" + record.number + " · " + (record.sha256 || record.text_sha256) });
        });
      } catch (error) {
        new Notice(error.message, 9e3);
      }
    };
  }
  onClose() {
    this.contentEl.empty();
  }
};
function isProtocol(filePath) {
  return typeof filePath === "string" && filePath.startsWith("Protocols/") && (!filePath.startsWith("Protocols/维护资料/") || filePath.startsWith("Protocols/维护资料/历史版本/")) && filePath.endsWith(".md");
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
  const created = (/* @__PURE__ */ new Date()).toISOString();
  const identity = reviewed.discussion ? { council_discussion: reviewed.id } : { council_protocol: reviewed.id, protocol_edition: reviewed.edition };
  const metadata = {
    ...identity,
    content_sha256: reviewed.hash,
    created,
    section: anchor.section,
    quote: anchor.quote,
    author: "researcher"
  };
  if (Number.isSafeInteger(anchor.quote_start)) metadata.quote_start = anchor.quote_start;
  if (anchor.quote_ranges) metadata.quote_ranges = anchor.quote_ranges;
  if (anchor.quote_ambiguous) metadata.quote_ambiguous = true;
  if (parent) metadata.reply_to = parent.id;
  const raw = "---\n" + stringifyYaml(metadata).trimEnd() + "\n---\n\n" + comment + "\n";
  if (Buffer.byteLength(raw) > 2 * 1024 * 1024) throw Error("评论和引文超过 2 MB，请缩短后重试。");
  return vault.create(folder + "/" + created.replace(/[:.]/g, "-") + "-" + crypto.randomUUID() + ".md", raw);
}
function commentForm(host, vault, reviewed, headings, anchor, parent, close) {
  const { quote, section } = anchor;
  if (!reviewed.discussion) host.createEl("p", {
    cls: "council-editor-edition",
    text: "留言归属 · " + reviewed.edition,
    attr: { "data-edition": reviewed.edition, "data-hash": reviewed.hash }
  });
  let scope;
  if (parent) {
    host.createEl("blockquote", { cls: "council-value", text: parent.body.trim() });
  } else {
    const choices = Object.fromEntries([reviewed.whole, ...headings].map((item) => [item, item]));
    scope = field(host, "评论位置", "section", section, { choices });
    if (quote) {
      scope.disabled = true;
      host.createEl("blockquote", { cls: "council-value", text: quote });
    }
  }
  const input = field(host, parent ? "你的回复" : "你的评论", "comment", "", { multiline: 4 });
  const actions = host.createDiv({ cls: "council-actions" });
  const save = button(actions, parent ? "保存回复" : "保存评论", "save-comment", async () => {
    const message = input.value.trim();
    if (!message) return;
    const location = { ...anchor, section: scope?.value ?? section };
    const file = await saveReviewComment(vault, reviewed, location, message, parent);
    close(file.basename);
    const messageType = parent ? "回复" : "评论";
    new Notice(messageType + "已保存" + (reviewed.discussion ? "" : "至 " + reviewed.edition));
  }, "mod-cta");
  save.disabled = true;
  input.addEventListener("input", () => {
    save.disabled = !input.value.trim();
  });
  input.onkeydown = (event) => {
    if (!event.isComposing && (event.metaKey || event.ctrlKey) && event.key === "Enter") {
      event.preventDefault();
      save.click();
    }
  };
  button(actions, "取消", "cancel-comment", () => close());
  input.focus({ preventScroll: true });
}
var DeleteCommentModal = class extends Modal {
  constructor(app, commentsPath, note) {
    super(app);
    this.commentsPath = commentsPath;
    this.note = note;
  }
  onOpen() {
    this.titleEl.setText("删除这条评论？");
    this.contentEl.createEl("blockquote", { cls: "council-value", text: this.note.body.trim() });
    this.contentEl.createEl("p", { text: "这条评论将移入当前库的回收站。已有回复会保留。" });
    const actions = this.contentEl.createDiv({ cls: "council-actions" });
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
  onClose() {
    this.contentEl.empty();
  }
};
var SectionHistoryModal = class extends Modal {
  constructor(view, timeline, section) {
    super(view.app);
    this.historyTools = view.historyTools;
    this.tableTools = view.tableTools;
    this.timeline = timeline;
    this.section = section;
    this.renderer = new Component();
    this.scope.register(["Mod"], "f", () => {
      this.find.open();
      return false;
    });
  }
  onOpen() {
    this.modalEl.addClass("council-section-modal");
    this.find = new ReaderFind(
      this.modalEl,
      () => ({ root: this.contentEl, scroller: this.contentEl }),
      "查找已展开的章节和修改",
      () => this.find.close()
    );
    this.contentEl.before(this.find.bar);
    this.renderer.load();
    if (this.section) this.showSection(this.section);
    else this.showDeleted();
  }
  onClose() {
    this.find.close();
    this.renderer.unload();
    this.contentEl.empty();
  }
  async renderPassage(parent, text, section, version, comparison = false) {
    const body = parent.createDiv({ cls: "markdown-rendered council-history-text" });
    try {
      const fragment = this.historyTools.previewMarkdown(text, section.body, comparison);
      const markdown = this.historyTools.withFootnotes(fragment, version.footnotes);
      await MarkdownRenderer.render(this.app, markdown, body, version.path, this.renderer);
      if (!body.textContent.trim()) body.createDiv({ cls: "council-value", text: text || "此版只有章节标题。" });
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
    } catch (error) {
      body.setText(error.message);
      return null;
    }
  }
  async renderChange(parent, block, event) {
    const hunk = parent.createDiv({ cls: "council-section-change" });
    const renderSide = (side, label, section, version) => {
      if (!block[side]) return null;
      const part = hunk.createDiv({ cls: "council-change-" + side });
      part.createEl("small", { text: label });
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
    const items = new Map([...list.querySelectorAll(":scope > ol > li[id]")].map((li) => [li.id, li]));
    const references = [];
    for (const link of body.querySelectorAll("sup.footnote-ref a[data-footref]")) {
      const id = link.dataset.footref;
      const note = items.get(link.getAttribute("href")?.slice(1));
      if (!note) continue;
      const number = footnotes.get(id)?.number || Number(note.getAttribute("value")) || references.length + 1;
      const button2 = body.ownerDocument.createElement("button");
      button2.className = "council-history-footnote";
      button2.type = "button";
      button2.textContent = "[" + number + "]";
      button2.dataset.councilAction = "history-footnote";
      button2.dataset.footref = id;
      button2.setAttribute("aria-label", "查看第 " + number + " 条出处");
      button2.setAttribute("aria-expanded", "false");
      button2.setAttribute("aria-controls", note.id);
      note.value = number;
      link.replaceWith(button2);
      references.push({ button: button2, note });
    }
    if (!references.length) return;
    list.addClass("council-history-citations");
    list.hidden = true;
    for (const { button: button2, note } of references) {
      button2.onclick = () => {
        const show = button2.getAttribute("aria-expanded") !== "true";
        for (const ref of references) ref.button.setAttribute("aria-expanded", "false");
        button2.setAttribute("aria-expanded", String(show));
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
      this.contentEl.createEl("p", { text: "截至所读版本，没有已删除章节。" });
    for (const history of this.timeline.deleted) {
      const event = history.events.at(-1);
      const row = this.contentEl.createDiv({ cls: "council-deleted-section" });
      button(row, history.last.path, "open-deleted-section", () => this.showSection(history, true));
      row.createEl("small", { text: event.kind === "删除" ? event.version.edition + " 删除" : "见于 " + event.previous.edition });
    }
  }
  showSection(history, fromDeleted = false) {
    this.contentEl.empty();
    this.titleEl.setText(history.last.title + " · 章节历史");
    if (fromDeleted) button(this.contentEl, "返回已删除章节", "back-to-deleted", () => this.showDeleted());
    if (this.timeline.unordered) this.contentEl.createEl("p", {
      cls: "council-status",
      text: "部分早期稿件没有版次顺序。「版本对照」直接比较标明的两稿。"
    });
    let newest = true;
    for (const event of [...history.events].reverse()) {
      const detail = this.contentEl.createEl("details", { cls: "council-history-edition" });
      const label = event.kind === "版本对照" ? event.previous.edition + " 与 " + event.version.edition : event.previous ? event.previous.edition + " → " + event.version.edition : event.version.edition;
      detail.createEl("summary", { text: event.kind + " · " + label });
      let filled = false;
      const populate = () => {
        if (filled) return;
        filled = true;
        if (event.kind === "改名" || event.kind === "移动") {
          const path2 = detail.createEl("p");
          const before = path2.createSpan({ text: event.before.path });
          path2.append(" → ");
          const after = path2.createSpan({ text: event.after.path });
          this.historyTools.markRevisions(before, after);
        }
        if (event.before && event.after) {
          const blocks = this.historyTools.changes(event.before.body, event.after.body);
          for (const block of blocks) void this.renderChange(detail, block, event);
          if (!blocks.length && event.kind === "修改")
            detail.createEl("p", { text: "此处调整了排版。可展开本版章节阅读。" });
        }
        const section = event.after || event.before;
        const version = event.after ? event.version : event.previous;
        const whole = detail.createEl("details");
        whole.createEl("summary", { text: event.after ? "阅读此版章节" : "阅读删除前的章节" });
        let rendered = false;
        whole.ontoggle = async () => {
          if (!whole.open || rendered) return;
          rendered = true;
          const body = await this.renderPassage(whole, section.body, section, version);
          if (event.kind === "删除") this.historyTools.markRevisions(body, null, version.footnotes);
          if (event.previous && (event.kind === "新增" || event.kind === "恢复"))
            this.historyTools.markRevisions(null, body, void 0, version.footnotes);
        };
        if (!event.before || !event.after) whole.open = true;
      };
      detail.ontoggle = () => {
        if (detail.open) populate();
      };
      if (newest) {
        detail.open = true;
        populate();
        newest = false;
      }
    }
  }
};
var ReviewView = class extends FileView {
  constructor(leaf, historyTools2, annotationTools2, tableTools2) {
    super(leaf);
    this.historyTools = historyTools2;
    this.annotationTools = annotationTools2;
    this.tableTools = tableTools2;
    this.scope = new Scope(this.app.scope);
    this.scope.register(["Mod"], "f", () => {
      if (!this.find) return;
      this.showFind();
      return false;
    });
  }
  getViewType() {
    return PROTOCOL_VIEW;
  }
  getDisplayText() {
    if (this.file?.path.startsWith(PROTOCOL_HISTORY + "/"))
      return "历史版本 · " + (this.reviewed?.edition || this.app.metadataCache.getFileCache(this.file)?.frontmatter?.protocol_edition || "科研方案");
    return this.file?.basename || "科研方案";
  }
  getIcon() {
    return "book-open";
  }
  async onOpen() {
    this.contentEl.addClass("council-protocol");
    const changed = (file) => this.refreshFile(file.path);
    for (const event of ["create", "modify", "delete"])
      this.registerEvent(this.app.vault.on(event, changed));
    this.registerEvent(this.app.vault.on("rename", (file, oldPath) => {
      this.refreshFile(oldPath);
      this.refreshFile(file.path);
    }));
    this.registerEvent(this.app.metadataCache.on("changed", (file) => {
      if (file.path === this.file?.path || this.reviewed && file.path.startsWith(PROTOCOL_HISTORY + "/" + this.reviewed.id + "/")) this.historyTask = null;
    }));
  }
  refreshFile(filePath) {
    if (this.reviewed && filePath.startsWith(PROTOCOL_HISTORY + "/" + this.reviewed.id + "/"))
      this.historyTask = null;
    if (filePath === this.file?.path) void this.display(this.file);
    else if (this.reviewed && filePath.startsWith(this.reviewed.commentsPath + "/"))
      void this.loadComments();
  }
  async onLoadFile(file) {
    await this.display(file);
  }
  async onUnloadFile() {
    this.find?.close();
    this.find = null;
    this.sidebar?.dispose();
    this.sidebar = null;
    this.annotations = null;
    this.renderTicket = null;
    this.reviewed = null;
    this.historyTask = null;
    if (this.renderer) {
      this.removeChild(this.renderer);
      this.renderer = null;
    }
    this.contentEl.empty();
  }
  async display(file) {
    const ticket = this.renderTicket = /* @__PURE__ */ Symbol();
    try {
      const source = await this.app.vault.read(file);
      if (this.renderTicket !== ticket) return;
      const { properties, body } = readReviewNote(source);
      const discussion = discussions.topic(file.path);
      const id = discussion ? properties.council_discussion : properties.council_protocol;
      const edition = discussion ? "讨论稿 · " + discussion.title : properties.protocol_edition;
      if (discussion) {
        if (typeof id !== "string" || !/^d-[0-9a-f]{32}$/.test(id))
          throw Error("这份讨论稿缺少有效的讨论编号。");
      } else if (typeof id !== "string" || !/^[a-z0-9][a-z0-9_-]{0,95}$/.test(id) || typeof edition !== "string" || !edition.trim())
        throw Error("此方案缺少可用于关联评论的方案编号或审阅版本。");
      if (this.renderer) this.removeChild(this.renderer);
      this.renderer = this.addChild(new Component());
      const previous = this.reviewed?.id === id && this.reviewed.file === file ? this.sidebar : null;
      const scrollTop = previous?.reader.scrollTop || 0;
      const editorFocused = previous?.editor.contains(this.contentEl.ownerDocument.activeElement);
      this.sidebar?.dispose();
      this.sidebar = null;
      const reviewed = this.reviewed = {
        id,
        edition,
        discussion,
        file,
        commentsPath: discussion ? discussion.folder + "/评论" : PROTOCOL_COMMENTS + "/" + id,
        whole: discussion ? "整篇讨论" : "整篇方案",
        hash: crypto.createHash("sha256").update(source).digest("hex")
      };
      this.historyTask = null;
      this.annotations = null;
      this.contentEl.empty();
      const controls = this.contentEl.createDiv({ cls: "council-protocol-controls" });
      if (discussion) {
        button(controls, "讨论区", "discussions", () => discussions.openBoard(this.app));
        controls.createSpan({ cls: "council-status", text: discussion.project + " · 讨论稿" });
      } else controls.createSpan({
        cls: "council-status",
        text: (file.path.startsWith(PROTOCOL_HISTORY + "/") ? "历史版本 · " : "") + edition + " · 只读"
      });
      const article = this.contentEl.createEl("article", { cls: "council-protocol-article markdown-rendered" });
      const search = button(controls, "查找", "find", () => this.showFind());
      search.title = "查找 · " + (process.platform === "darwin" ? "⌘F" : "Ctrl+F");
      search.onmousedown = (event) => event.preventDefault();
      const headingNodes = () => Array.from(article.querySelectorAll("h1,h2,h3,h4,h5,h6"));
      const add = button(controls, "添加评论", "add-comment", () => {
        const headings2 = headingNodes();
        const passage = this.annotationTools.selectedPassage(article, this.tableTools.originalRows, reviewed.whole);
        const anchor = { quote: "", section: reviewed.whole, ...passage };
        this.writeComment(reviewed, headings2.map((h) => h.textContent), anchor);
      }, "mod-cta");
      add.onmousedown = (event) => event.preventDefault();
      const jump = (target) => target?.scrollIntoView();
      this.sidebar = new CommentSidebar(this.contentEl, controls, article, previous);
      this.commentList = this.sidebar.list;
      this.setupFind(article, search);
      const origin = this.sidebar.editor.querySelector(".council-editor-edition");
      if (origin) {
        const changed = origin.dataset.hash !== reviewed.hash;
        origin.setText((changed ? "正文已更新，留言仍归属 · " : "留言归属 · ") + origin.dataset.edition);
        origin.classList.toggle("is-earlier", changed);
      }
      if (editorFocused) this.sidebar.editor.querySelector("textarea")?.focus({ preventScroll: true });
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
        const title = article.createEl("h1", { text: discussion.title });
        article.prepend(title);
      }
      for (const input of article.querySelectorAll("input, textarea, select")) input.disabled = true;
      for (const editable of article.querySelectorAll("[contenteditable]")) editable.contentEditable = "false";
      const headings = headingNodes().filter((h) => h.tagName === "H2" || h.tagName === "H3");
      if (headings.length) {
        const select = controls.createEl("select", { attr: { "aria-label": "跳转章节" } });
        select.createEl("option", { text: "跳转章节", attr: { value: "" } });
        headings.forEach((h, index) => select.createEl("option", { text: h.textContent, attr: { value: String(index) } }));
        select.onchange = () => {
          jump(headings[select.value]);
          select.value = "";
        };
      }
      const occurrences = /* @__PURE__ */ new Map();
      const outline = headingNodes().filter((h) => !h.closest(".internal-embed"));
      const progress = discussion && discussions.readingProgress(controls, article, outline, reviewed, jump);
      for (const [index, h] of outline.entries()) {
        if (index === 0 && h.tagName === "H1") continue;
        const row = h.ownerDocument.createElement("div");
        row.className = "council-section-heading";
        h.before(row);
        row.append(h);
        button(row, "评论本节", "comment-section", () => {
          const anchor = { quote: "", section: h.textContent };
          this.writeComment(reviewed, headingNodes().map((n) => n.textContent), anchor);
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
          const section = [...history.active.keys()].filter((s) => s.level === level && s.name === name)[occurrence];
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
      this.contentEl.createEl("p", { text: error.message, attr: { role: "alert" } });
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
          restore = { mode: side.mode.value, expanded: side.expanded };
          side.mode.value = "list";
          side.expanded = true;
          side.position();
        }
        return { root: side.list, scroller: side.scroller };
      }
      return { root: article, scroller: side.reader };
    }, "查找文字", () => {
      find.close();
      reset();
      where.value = "article";
      trigger.focus({ preventScroll: true });
    });
    this.renderer.register(() => {
      find.close();
      if (this.find === find) this.find = null;
    });
    const where = find.bar.createEl("select", { attr: { "aria-label": "查找范围" } });
    where.createEl("option", { text: "正文", attr: { value: "article" } });
    where.createEl("option", { text: "评论", attr: { value: "comments" } });
    where.onchange = () => {
      reset();
      find.open();
    };
    find.bar.prepend(where);
    if (!this.reviewed.discussion) {
      const versions = button(
        find.bar,
        "查找版本变更",
        "find-changes",
        () => new EditionBrowser(this, find.input.value).open()
      );
      find.dismiss.before(versions);
    }
    side.layout.before(find.bar);
  }
  showFind() {
    const selection = this.contentEl.ownerDocument.getSelection();
    const selected = selection && !selection.isCollapsed && this.contentEl.contains(selection.anchorNode) && !this.find.bar.contains(selection.anchorNode) ? selection.toString().trim() : "";
    if (selected && this.find.bar.hidden && this.sidebar.list.contains(selection.anchorNode))
      this.find.bar.querySelector("select").value = "comments";
    this.find.open(selected && selected.length <= 200 ? selected : void 0);
  }
  async openEdition(version) {
    const { workspace, vault } = this.app;
    const file = vault.getAbstractFileByPath(version.path);
    if (!file || crypto.createHash("sha256").update(await vault.read(file)).digest("hex") !== version.hash)
      throw Error("稿件已经更新，请重新打开历史版本。");
    const existing = workspace.getLeavesOfType(PROTOCOL_VIEW).find((l) => l.view.file === file);
    if (existing) {
      await workspace.revealLeaf(existing);
      return existing;
    }
    const leaf = workspace.getLeaf("tab");
    await leaf.setViewState({ type: PROTOCOL_VIEW, state: { file: file.path }, active: true });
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
    const { vault, metadataCache } = this.app;
    const { file } = reviewed;
    const directory = PROTOCOL_HISTORY + "/" + reviewed.id;
    let head = file;
    if (browse && file.path.startsWith(directory + "/")) {
      const live = vault.getMarkdownFiles().filter((note) => /^Protocols\/[^/]+\/[^/]+\.md$/.test(note.path) && !note.path.startsWith("Protocols/维护资料/") && metadataCache.getFileCache(note)?.frontmatter?.council_protocol === reviewed.id);
      if (live.length === 1) head = live[0];
    }
    const folder = vault.getAbstractFileByPath(directory);
    const oldFiles = (folder?.children || []).filter((f) => f.extension === "md" && /^[a-f0-9]{64}$/.test(f.basename));
    const path2 = directory + "/版本关系.json";
    const parents = await vault.adapter.exists(path2) ? JSON.parse(await vault.adapter.read(path2)) : {};
    if (parents === null || Array.isArray(parents) || typeof parents !== "object" || Object.entries(parents).some(([k, v]) => !/^[0-9a-f]{64}$/.test(k) || v !== null && !/^[0-9a-f]{64}$/.test(v)))
      throw Error("版本关系文件尚未完整同步。");
    const records = await Promise.all([.../* @__PURE__ */ new Set([head, file, ...oldFiles])].map(async (note) => {
      const raw = await vault.read(note);
      const hash = crypto.createHash("sha256").update(raw).digest("hex");
      if (note === file && reviewed.hash !== hash || note.path.startsWith(directory + "/") && note.basename !== hash)
        throw Error("版本原文正在同步或已经改变，请重新打开审阅稿。");
      const { properties, body } = readReviewNote(raw);
      if (properties.council_protocol !== reviewed.id || typeof properties.protocol_edition !== "string")
        throw Error("历史原稿的方案编号或版次不一致。");
      if (browse) return { hash, path: note.path, edition: properties.protocol_edition, body };
      let cache = metadataCache.getFileCache(note);
      const indexed = () => cache?.frontmatter?.council_protocol === reviewed.id && cache.frontmatter.protocol_edition === properties.protocol_edition;
      for (let attempt = 0; !indexed() && attempt < 40; attempt++) {
        await new Promise((resolve) => setTimeout(resolve, 50));
        cache = metadataCache.getFileCache(note);
      }
      if (!indexed()) throw Error("Obsidian 正在索引历史原稿，请稍后重试。");
      return {
        hash,
        path: note.path,
        edition: properties.protocol_edition,
        footnotes: this.historyTools.footnoteIndex(raw, cache.footnotes || [], cache.footnoteRefs || []),
        sections: this.historyTools.outline(raw, cache.headings || [])
      };
    }));
    const byHash = new Map(records.map((record) => [record.hash, record]));
    const archived = head.path.startsWith(directory + "/");
    const ordered = this.historyTools.orderEditions(records[0], byHash, parents, archived);
    return { ...ordered, current: archived ? null : records[0] };
  }
  writeComment(reviewed, headings, anchor, parent = null) {
    this.sidebar.compose((host) => {
      commentForm(host, this.app.vault, reviewed, headings, anchor, parent, (saved) => {
        host.empty();
        if (saved && this.sidebar?.editor === host && (reviewed.discussion || this.reviewed.hash === reviewed.hash))
          this.sidebar.saved(saved);
      });
    });
  }
  renderComment(container, reviewed, note, nested) {
    const { properties, body } = note;
    const entry = container.createDiv({
      cls: nested ? "council-protocol-reply" : "council-protocol-comment",
      attr: { "data-comment-id": note.id }
    });
    if (!nested) {
      const earlier = properties.content_sha256 !== reviewed.hash;
      const origin = reviewed.discussion ? earlier ? "此前的讨论稿" : "" : properties.protocol_edition;
      entry.createEl("strong", { text: [origin, properties.section].filter(Boolean).join(" · ") });
      const mark = this.sidebar.marks.get(note.id)?.[0];
      if (mark) button(entry, "定位原文", "locate-comment", () => {
        this.sidebar.select(note.id, true);
        mark.focus({ preventScroll: true });
      });
      else if (properties.quote || properties.section !== reviewed.whole)
        entry.createEl("small", { cls: "council-status", text: "原文已改或无法唯一定位" });
      if (properties.reply_to) entry.createEl("small", { cls: "council-status", text: "原评论暂不可用" });
      if (properties.quote) entry.createEl("blockquote", { cls: "council-value", text: properties.quote });
    }
    const author = properties.author === "codex" ? "Codex" : "研究者";
    const created = new Date(properties.created);
    entry.createEl("small", { cls: "council-comment-author", text: Number.isFinite(created.getTime()) ? author + " · " + created.toLocaleString() : author });
    entry.createEl("p", { cls: "council-value", text: body.trim() });
    const actions = entry.createDiv({ cls: "council-actions" });
    button(actions, "回复", "reply-comment", () => {
      const edition = { ...reviewed, hash: properties.content_sha256 };
      this.writeComment(edition, [], properties, note);
    });
    button(actions, "删除", "delete-comment", () => new DeleteCommentModal(this.app, reviewed.commentsPath, note).open());
    return entry;
  }
  async loadComments() {
    const reviewed = this.reviewed;
    if (!reviewed || !this.annotations) return;
    const ticket = this.commentTicket = /* @__PURE__ */ Symbol();
    const folder = this.app.vault.getAbstractFileByPath(reviewed.commentsPath);
    const files = (folder?.children || []).filter((file) => file.extension === "md");
    try {
      const all = await Promise.all(files.map(async (file) => ({
        file,
        id: file.basename,
        ...readReviewNote(await this.app.vault.read(file))
      })));
      if (reviewed !== this.reviewed || this.commentTicket !== ticket) return;
      const notes = all.filter(({ properties: p }) => reviewed.discussion ? p.council_discussion === reviewed.id : p.council_protocol === reviewed.id && p.protocol_edition === reviewed.edition && p.content_sha256 === reviewed.hash);
      this.sidebar.startRefresh();
      this.commentList.empty();
      if (!notes.length) this.commentList.createEl("p", { cls: "council-status", text: "选中原句后可添加评论，也可以对" + reviewed.whole + "或一个章节留言。" });
      notes.sort((a, b) => new Date(a.properties.created) - new Date(b.properties.created) || a.id.localeCompare(b.id));
      const children = new Map(notes.map((note) => [note.id, []]));
      const roots = [];
      for (const note of notes) (children.get(note.properties.reply_to) || roots).push(note);
      this.annotations.update(roots, reviewed.discussion ? reviewed.hash : null);
      const pending = roots.map((note) => ({ note, parent: this.commentList })).reverse();
      let count = 0;
      while (pending.length) {
        const { note, parent } = pending.pop();
        const entry = this.renderComment(parent, reviewed, note, parent !== this.commentList);
        count++;
        const replies = children.get(note.id);
        for (let i = replies.length - 1; i >= 0; i--) pending.push({ note: replies[i], parent: entry });
      }
      if (count !== notes.length)
        this.commentList.createEl("p", { attr: { role: "alert" }, text: "部分评论存在循环回复关系，无法显示。" });
      this.sidebar.update(notes.length);
    } catch (error) {
      if (reviewed === this.reviewed && this.commentTicket === ticket) {
        this.sidebar?.startRefresh();
        this.commentList.empty();
        this.commentList.createEl("p", { attr: { role: "alert" }, text: "无法读取审阅评论 · " + error.message });
        this.sidebar?.update(0);
      }
    }
  }
};
var DiscussionView = class extends ReviewView {
  getViewType() {
    return discussions.VIEW;
  }
  getDisplayText() {
    return discussions.topic(this.file?.path)?.title || "讨论稿";
  }
  getIcon() {
    return "messages-square";
  }
};
module.exports = class CouncilStandards extends Plugin {
  idOf(file) {
    if (!file || !file.path.startsWith("Standards/") || file.extension !== "md") return null;
    if (file.path.startsWith("Standards/维护资料/") && !file.path.startsWith(REVIEW_FOLDER) && !file.path.startsWith("Standards/维护资料/已停用工作稿/")) return null;
    const props = this.app.metadataCache.getFileCache(file)?.frontmatter;
    return props?.["规范编号"] || props?.council_id || file.basename.match(/（([A-Za-z0-9_.-]+)）$/u)?.[1] || (props && Object.hasOwn(props, "启用") ? file.path : null);
  }
  async standardId(id) {
    if (id.startsWith("Standards/")) {
      const file = this.app.vault.getAbstractFileByPath(id);
      const raw = await this.app.vault.cachedRead(file);
      id = raw.match(/%% council-standard ([A-Za-z0-9_.-]+) [0-9a-f]{64} %%\s*$/u)?.[1];
      if (!id) throw new Error("找不到这条规范的标识");
    }
    return id;
  }
  async show(id, page = "review") {
    const view = this.app.workspace.getActiveViewOfType(MarkdownView);
    if (view?.file && !view.file.path.startsWith(REVIEW_FOLDER) && this.idOf(view.file) === id) await view.save();
    const status = await runLocal(this.app, { action: "status", id: await this.standardId(id) });
    new StandardModal(this, status, page).open();
  }
  async contracts() {
    new ContractModal(this, await runLocal(this.app, { action: "projects" })).open();
  }
  async overview() {
    await this.app.workspace.openLinkText(BASE, "", false);
  }
  async displayStandard(pane, page = "auto", refresh = false) {
    if (refresh && (pane.dirty || pane.loading)) return;
    const request = ++pane.request;
    pane.loading = true;
    const stillOpen = () => this.panes.get(pane.view) === pane && pane.view.file?.path === pane.path && request === pane.request;
    try {
      const status = await runLocal(this.app, { action: "status", id: await this.standardId(pane.id) });
      if (!stillOpen() || refresh && (pane.dirty || pane.token === status.token)) return;
      pane.page = page;
      pane.token = status.token;
      pane.reviewPath = status.review_path;
      pane.dirty = false;
      if (pane.workingActions) {
        pane.workingActions.empty();
        const review = pendingReview(status);
        if (review) {
          const form2 = new StandardForm(this, pane.workingActions, status, () => this.displayStandard(pane));
          form2.confirmation(review, () => pane.view.save());
        }
        return;
      }
      pane.view.contentEl.addClass("council-review-open");
      pane.host.empty();
      const form = pane.host.createDiv({ cls: "council-review-form" });
      new StandardForm(
        this,
        form,
        status,
        (next) => this.displayStandard(pane, next),
        (dirty) => {
          pane.dirty = dirty;
        }
      ).render(page);
      const links = form.createDiv({ cls: "council-note-links" });
      for (const [label, action, target] of [
        ["工作稿", "open-draft", status.draft_path],
        ["确认原文", "open-snapshot", status.snapshot],
        ["规范总览", "overview", BASE]
      ]) {
        if (target) button(links, label, action, () => this.app.workspace.openLinkText(target, pane.path, false));
      }
    } catch (error) {
      if (!stillOpen() || refresh || pane.workingActions) return;
      pane.view.contentEl.removeClass("council-review-open");
      pane.host.empty();
      pane.host.createSpan({ text: error.message, attr: { role: "alert" } });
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
    const views = new Set(this.app.workspace.getLeavesOfType("markdown").map((leaf) => leaf.view));
    for (const pane of this.panes.values()) {
      if (!views.has(pane.view) || pane.view.file?.path !== pane.path || pane.host.parentElement !== pane.view.contentEl)
        this.removePane(pane);
    }
    for (const view of views) {
      if (!(view instanceof MarkdownView) || this.panes.has(view)) continue;
      const path2 = view.file?.path;
      const type = path2 === discussions.HOME ? discussions.HOME_VIEW : discussions.topic(path2) ? discussions.VIEW : isProtocol(path2) ? PROTOCOL_VIEW : null;
      if (type) {
        if (!this.openingReviews.has(view)) {
          this.openingReviews.add(view);
          void view.leaf.setViewState({ type, state: { file: path2 } }).catch((error) => new Notice(error.message, 9e3)).finally(() => this.openingReviews.delete(view));
        }
        continue;
      }
      const id = this.idOf(view.file);
      const contract = view.file?.path === CONTRACT_PAGE;
      if (!id && !contract) continue;
      const review = view.file.path.startsWith(REVIEW_FOLDER);
      const host = view.contentEl.createDiv({ cls: review ? "council-review-panel" : "council-note-controls" });
      view.contentEl.prepend(host);
      const pane = { view, host, id, path: view.file.path, toolbar: [], page: "auto", request: 0, token: null, dirty: false, loading: false };
      this.panes.set(view, pane);
      if (contract) {
        pane.toolbar.push(view.addAction("folder-search", "查看项目证据契约", () => this.contracts().catch((e) => new Notice(e.message))));
        button(host, "查看项目证据契约", "projects", () => this.contracts());
        view.contentEl.addClass("council-working-open");
        continue;
      }
      for (const [page, icon, label] of [["edit", "sliders-horizontal", "可视化编辑规范"], ["review", "list-checks", "审阅、停用或恢复规范"]]) {
        pane.toolbar.push(view.addAction(icon, label, () => this.show(id, page).catch((error) => new Notice(error.message))));
      }
      if (review) {
        host.setText("正在载入规范…");
      } else {
        view.contentEl.addClass("council-working-open");
        pane.workingActions = host.createDiv({ cls: "council-working-confirm" });
        button(host, "编辑规范", "open-editor", () => this.show(id, "edit"));
        button(host, "审阅修改", "open-review", () => this.show(id, "review"));
      }
      void this.displayStandard(pane);
    }
  }
  onload() {
    this.panes = /* @__PURE__ */ new Map();
    this.openingReviews = /* @__PURE__ */ new WeakSet();
    this.registerView(discussions.HOME_VIEW, (leaf) => new discussions.Board(leaf));
    this.registerView(discussions.VIEW, (leaf) => new DiscussionView(leaf, historyTools, annotationTools, tableTools));
    this.registerView(PROTOCOL_VIEW, (leaf) => new ReviewView(leaf, historyTools, annotationTools, tableTools));
    this.registerMarkdownPostProcessor((el, ctx) => {
      if (el.closest(".council-protocol-article,.council-history-text,.cm-editor")) return;
      const cleanup = tableTools.enableTables(el, setIcon);
      if (cleanup) {
        const child = new MarkdownRenderChild(el);
        child.register(cleanup);
        ctx.addChild(child);
      }
    });
    const openDiscussions = () => discussions.openBoard(this.app).catch((e) => new Notice(e.message, 9e3));
    this.addRibbonIcon("messages-square", "Accrelith 讨论区", openDiscussions);
    this.addCommand({ id: "discussions", name: "打开讨论区", callback: openDiscussions });
    this.addCommand({ id: "new-discussion", name: "新建讨论", callback: () => new discussions.DraftModal(this.app).open() });
    this.addRibbonIcon("table-2", "Accrelith 规范总览", () => this.overview());
    this.addCommand({ id: "contracts", name: "查看项目证据契约", callback: () => this.contracts().catch((e) => new Notice(e.message)) });
    this.addCommand({ id: "overview", name: "打开规范总览", callback: () => this.overview() });
    for (const [page, name] of [["edit", "可视化编辑当前规范"], ["review", "审阅当前规范、停用或恢复"]])
      this.addCommand({ id: page, name, checkCallback: (checking) => {
        const id = this.idOf(this.app.workspace.getActiveFile());
        if (!id) return false;
        if (!checking) this.show(id, page).catch((err) => new Notice(err.message, 9e3));
        return true;
      } });
    this.registerEvent(this.app.workspace.on("file-menu", (menu, file) => {
      const id = this.idOf(file);
      if (id) for (const [page, name] of [["edit", "Accrelith · 可视化编辑"], ["review", "Accrelith · 审阅或停用"]])
        menu.addItem((item) => item.setTitle(name).onClick(() => this.show(id, page).catch((err) => new Notice(err.message))));
    }));
    const update = () => this.updatePanes();
    this.registerEvent(this.app.workspace.on("file-open", update));
    this.registerEvent(this.app.workspace.on("layout-change", update));
    this.registerEvent(this.app.metadataCache.on("changed", (file) => {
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
