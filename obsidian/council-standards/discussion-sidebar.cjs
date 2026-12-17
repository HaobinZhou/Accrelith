const {Notice, setIcon} = require("obsidian");
const {button} = require("./controls.cjs");
const {placeThreads} = require("./discussion-tools.cjs");

function iconButton(parent, label, action, icon, handler) {
    const item = button(parent, "", action, handler, "clickable-icon");
    setIcon(item, icon);
    item.setAttribute("aria-label", label);
    item.title = label;
    return item;
}

// The document and its margin have separate scroll ranges. Crowded conversations
// may be taller than the text. Reading the margin must never drag the page along.
class DiscussionSidebar {
    constructor(panel, controls, article, previous) {
        this.win = panel.ownerDocument.defaultView;
        this.layout = panel.createDiv({cls:"council-discussion-layout"});
        this.reader = this.layout.createDiv({cls:"council-discussion-reader"});
        this.reader.append(article);
        this.aside = this.layout.createEl("aside", {cls:"council-comment-sidebar", attr:{"aria-label":"讨论稿评论区"}});
        this.toggle = button(controls, "评论", "read-comments", () => this.open(this.aside.hidden));
        const header = this.aside.createDiv({cls:"council-sidebar-header"});
        this.count = header.createEl("strong", {text:"评论"});
        this.mode = header.createEl("select", {attr:{"aria-label":"评论排列方式"}});
        this.mode.createEl("option", {text:"随文排列", attr:{value:"aligned"}});
        this.mode.createEl("option", {text:"全部列表", attr:{value:"list"}});
        this.mode.value = previous?.mode.value || "aligned";
        this.mode.onchange = () => {
            this.position();
            const item = this.items.find(it => it.id === this.active);
            if (item) this.reveal(item);
            else if (!this.aligned) this.scroller.scrollTop = 0;
        };
        this.prev = iconButton(header, "上一条评论", "previous-thread", "chevron-up", () => this.step(-1));
        this.next = iconButton(header, "下一条评论", "next-thread", "chevron-down", () => this.step(1));
        iconButton(header, "收起评论区", "close-comments", "x", () => this.open(false));
        this.other = button(this.aside, "", "other-comments", () => {
            this.mode.value = "list";
            this.position();
            this.select(this.items.find(it => !Number.isFinite(it.anchor))?.id, false);
        });
        this.other.hidden = true;
        this.scroller = this.aside.createDiv({cls:"council-comment-scroll", attr:{tabindex:"0"}});
        this.list = this.scroller.createDiv({cls:"council-side-threads"});
        this.editor = previous?.editor || this.aside.createDiv({cls:"council-side-editor"});
        if (previous) this.aside.append(this.editor);
        this.active = previous?.active;
        this.expanded = previous?.expanded;
        this.items = [];
        this.marks = new Map();
        this.cards = new Map();
        this.reader.onscroll = () => {
            this.browsing = false;
            this.follow();
        };
        this.scroller.onwheel = () => { this.browsing = true; };
        this.aside.onkeydown = event => {
            if (event.key === "Escape" && !event.isComposing && !this.editor.contains(event.target)) {
                event.preventDefault();
                this.open(false);
                this.toggle.focus({preventScroll:true});
            }
        };
        this.resize = new this.win.ResizeObserver(() => this.schedule());
        for (const el of [this.layout, article, this.scroller]) this.resize.observe(el);
        // Filtering and sorting tables also move quotes without changing the total article height.
        this.changes = new this.win.MutationObserver(events => {
            if (events.some(e => e.target.matches?.("tr, tbody"))) this.schedule();
        });
        this.changes.observe(article, {subtree:true, childList:true, attributes:true, attributeFilter:["class"]});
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
        if (expanded && this.editor.firstChild) this.editor.querySelector("textarea")?.focus({preventScroll:true});
    }
    compose(render) {
        this.open(true);
        const current = this.editor.querySelector("textarea");
        if (current?.value.trim()) {
            new Notice("还有一条评论没写完，请先保存或取消。");
            current.focus({preventScroll:true});
            return;
        }
        this.editor.empty();
        render(this.editor);
    }
    startRefresh() {
        // If the reader is in a long conversation, keep that part of the margin in place
        // when a message arrives further up the page.
        const y = this.scroller.scrollTop;
        const item = this.items.find(it => it.top + it.height > y);
        this.resume = item && (this.browsing || !this.aligned) ? {id:item.id, offset:item.top - y} : null;
        for (const card of this.cards.values()) this.resize.unobserve(card);
        this.marks.clear();
        this.cards.clear();
        this.items = [];
    }
    bindMark(mark, threads) {
        const ids = threads.map(t => t.id);
        for (const id of ids) {
            if (!this.marks.has(id)) this.marks.set(id, []);
            this.marks.get(id).push(mark);
        }
        mark.title = ids.length > 1 ? "此处有 " + ids.length + " 条评论，点击依次查看" : "查看侧边评论";
        const choose = keyboard => {
            const id = ids[(ids.indexOf(this.active) + 1) % ids.length];
            const oldTop = mark.getBoundingClientRect().top;
            this.open(true);
            // Expanding the margin reflows long paragraphs in the article.
            this.reader.scrollTop += mark.getBoundingClientRect().top - oldTop;
            this.select(id, false);
            if (keyboard) this.cards.get(id)?.focus({preventScroll:true});
        };
        mark.onclick = event => {
            if (event.metaKey || event.ctrlKey || !mark.ownerDocument.getSelection().isCollapsed) return;
            event.preventDefault();
            choose(false);
        };
        mark.onkeydown = event => {
            if (event.key !== "Enter" && event.key !== " ") return;
            event.preventDefault();
            choose(true);
        };
        mark.onmouseenter = () => ids.forEach(id => this.cards.get(id)?.addClass("is-linked"));
        mark.onmouseleave = () => ids.forEach(id => this.cards.get(id)?.removeClass("is-linked"));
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
            card.onclick = event => {
                if (event.target.closest("button, a, textarea, select") || !card.ownerDocument.getSelection().isCollapsed)
                    return;
                this.select(id, true);
            };
            card.onkeydown = event => {
                if (event.target !== card || (event.key !== "Enter" && event.key !== " ")) return;
                event.preventDefault();
                this.select(id, true);
            };
        }
        this.highlight(this.active, "is-current", true);
        this.position();
        if (this.resume) {
            const target = this.items.find(it => it.id === this.resume.id);
            if (target) this.scroller.scrollTop = target.top - this.resume.offset;
            this.resume = null;
        }
        if (this.pending) this.saved(this.pending);
    }
    saved(messageId) {
        const note = [...this.list.querySelectorAll("[data-comment-id]")].find(el => el.dataset.commentId === messageId);
        this.pending = note ? null : messageId;
        if (!note) return;
        const id = note.closest(".council-protocol-comment").dataset.commentId;
        if (!this.marks.has(id)) this.mode.value = "list";
        this.open(true);
        this.select(id, false);
        if (note.dataset.commentId !== id) note.scrollIntoView({block:"nearest"});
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

        // Read geometry before positioning any card. Ties follow the original reading order.
        const rows = [];
        for (const [id, card] of this.cards) {
            const mark = this.marks.get(id)?.find(el => el.getClientRects().length);
            rows.push({id, card, mark, y:mark?.getClientRects()[0].top});
        }
        const extras = rows.filter(row => !row.mark).length;
        this.aligned = this.mode.value === "aligned" && extras < rows.length;
        this.mode.hidden = extras === rows.length;
        this.other.hidden = !this.aligned || !extras;
        if (!this.other.hidden) this.other.setText("全文及未定位评论（" + extras + "）");
        this.prev.disabled = this.next.disabled = !rows.length;
        for (const row of rows) row.card.hidden = this.aligned && !row.mark;
        const origin = this.list.getBoundingClientRect().top + this.scroller.scrollTop - this.reader.scrollTop;
        const visible = rows.filter(row => !row.card.hidden);
        for (const row of visible) {
            row.anchor = row.mark ? Math.max(0, Math.round(row.y - origin)) : Infinity;
            row.order = this.order.get(row.id) ?? 0;
            row.height = row.card.offsetHeight;
        }
        const {ordered, end} = placeThreads(visible, this.aligned);
        this.items = ordered;
        for (const item of ordered) item.card.style.top = item.top + "px";
        // The final card may be pushed below its line by a long thread above. Keep
        // the remaining page height after it so both columns can still align at the end.
        const last = ordered.at(-1);
        const displacement = this.aligned && last ? last.top - last.anchor : 0;
        const travel = this.reader.scrollHeight - this.reader.clientHeight + this.scroller.clientHeight + displacement;
        this.list.style.height = ordered.length ? Math.max(end, this.aligned ? travel : 0) + "px" : "";
        if (!this.browsing) this.follow();
    }
    follow() {
        if (!this.aligned || this.aside.hidden || !this.items.length) return;
        const y = this.reader.scrollTop;
        const selected = this.items.find(it => it.id === this.active);
        if (selected && selected.anchor >= y && selected.anchor < y + this.scroller.clientHeight)
            return this.reveal(selected);
        // Shift only the comment column to compensate for threads displaced by their neighbours.
        const first = this.items.find(it => it.anchor >= y - 18) || this.items.at(-1);
        this.scroller.scrollTop = y + first.top - first.anchor;
    }
    reveal(item) {
        const h = this.scroller.clientHeight;
        const ideal = this.aligned ? item.anchor - this.reader.scrollTop : 12;
        this.scroller.scrollTop = item.top - Math.max(0, Math.min(ideal, h - item.height - 10));
    }
    select(id, locate, keepOpen = false) {
        const item = this.items.find(it => it.id === id);
        if (!item) return;
        this.browsing = false;
        this.highlight(this.active, "is-current", false);
        this.active = id;
        this.highlight(id, "is-current", true);
        if (locate && item.mark) {
            const rect = item.mark.getClientRects()[0], box = this.reader.getBoundingClientRect();
            if (rect && (rect.top < box.top + 12 || rect.bottom > box.bottom - 12))
                item.mark.scrollIntoView({block:"center", inline:"nearest"});
            if (this.narrow && !keepOpen) this.open(false);
        }
        this.reveal(item);
    }
    step(direction) {
        const n = this.items.length;
        if (!n) return;
        let i = this.items.findIndex(it => it.id === this.active);
        if (i < 0) {
            const first = this.items.findIndex(it => it.top + it.height > this.scroller.scrollTop);
            i = first === -1 ? (direction > 0 ? n - 1 : 0) : direction > 0 ? first - 1 : first;
        }
        this.select(this.items[(i + direction + n) % n].id, true, true);
    }
}

module.exports = {DiscussionSidebar};
