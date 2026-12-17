const {setIcon} = require("obsidian");
const {button} = require("./controls.cjs");

const blocks = "p,li,th,td,pre,h1,h2,h3,h4,h5,h6,blockquote,summary,text,div,section";
const exclude = "button,script,style,textarea,select,.council-table-tools,.council-table-filtered,[data-find-skip]," +
    ".heading-collapse-indicator,.collapse-indicator,[hidden],[aria-hidden=true]";

// Keep Markdown emphasis, links and the spans used by comments in a single search run.
// A DOM Range can highlight across those boundaries without editing the article.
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
        if (block !== parent) { flush(); parent = block; }
        pieces.push({node, start:text.length, end:text.length + node.length});
        text += node.data;
    }
    flush();
    return results;
}

function reveal(range, scroller) {
    const el = range.startContainer.parentElement;
    const table = el.closest("table,pre");
    if (table && table.scrollWidth > table.clientWidth) {
        const box = table.getBoundingClientRect(), rect = range.getBoundingClientRect();
        if (rect.left < box.left || rect.right > box.right) table.scrollLeft += rect.left - box.left - 16;
    }
    const rect = range.getBoundingClientRect(), box = scroller.getBoundingClientRect();
    const top = el.closest(".council-edition-pair")?.querySelector("h3")?.offsetHeight || 0;
    if (rect.top < box.top + top + 8 || rect.bottom > box.bottom - 8)
        scroller.scrollTop += rect.top - box.top - box.height * .35;
}

// Each window's highlight registry is shared by all its tabs and modal dialogs.
// Own only our ranges so closing one search never clears another pane's results.
class ReaderFind {
    constructor(host, target, placeholder, close) {
        this.win = host.ownerDocument.defaultView;
        this.target = target;
        this.results = [];
        this.bar = host.createDiv({cls:"council-find", attr:{role:"search"}});
        this.bar.hidden = true;
        this.input = this.bar.createEl("input", {attr:{type:"search", placeholder,
            "aria-label":placeholder, "data-council-field":"find", spellcheck:"false"}});
        this.count = this.bar.createSpan({attr:{"aria-live":"polite"}});
        const icon = (title, action, name, handler) => {
            const item = button(this.bar, "", action, handler, "clickable-icon");
            setIcon(item, name);
            item.setAttribute("aria-label", title);
            item.title = title;
            return item;
        };
        this.prev = icon("上一处 · Shift + Enter", "find-previous", "chevron-up", () => this.step(-1));
        this.next = icon("下一处 · Enter", "find-next", "chevron-down", () => this.step(1));
        if (close) this.dismiss = icon("关闭查找 · Esc", "find-close", "x", close);
        this.input.oninput = event => { if (!event.isComposing) this.search(); };
        this.input.oncompositionend = () => this.search();
        this.bar.onkeydown = e => {
            if (e.isComposing) return;
            if (e.key === "Enter" && e.target === this.input) this.step(e.shiftKey ? -1 : 1);
            else if (e.key === "Escape" && close) close();
            else return;
            e.preventDefault();
            e.stopPropagation();
        };
        this.observer = new this.win.MutationObserver(events => {
            if (!events.some(e => e.attributeName !== "class" || e.target.matches("tr"))) return;
            if (!this.frame) this.frame = this.win.requestAnimationFrame(() => {
                this.frame = null;
                this.search(true);
            });
        });
    }
    open(query) {
        this.bar.hidden = false;
        if (query !== undefined) this.input.value = query;
        this.input.focus({preventScroll:true});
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
            const {root, scroller} = this.target();
            this.scroller = scroller;
            this.results = matches(root, term);
            this.paint("accrelith-found", this.results, true);
            this.observer.observe(root, {childList:true, subtree:true, characterData:true,
                attributes:true, attributeFilter:["open","hidden","class"]});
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
        this.count.setText((this.index + 1) + " / " + n);
        if (scroll) reveal(range, this.scroller);
    }
}

module.exports = {ReaderFind};
