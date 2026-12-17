// Index rendered text so ranges can span Markdown emphasis, links, table cells and paragraphs.
// Whitespace inserted by the renderer or by copying a selection is not part of an anchor offset.
const compact = text => text.replace(/\s/g, "");
const headers = "h1,h2,h3,h4,h5,h6";
const svgNamespace = "http://www.w3.org/2000/svg";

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
            for (let i = children.length-1; i >= 0; i--) pending.push(children[i]);
            continue;
        }
        const parent = node.parentElement;
        const value = compact(node.data);
        if (!value.length) continue;
        const title = parent.closest(headers);
        if (title) heading = title;
        parts.push({node, start:text.length, end:text.length + value.length, heading, title});
        text += value;
    }
    return {text, parts};
}

function selectedPassage(article, originalRows, whole = "整篇方案") {
    const selection = article.ownerDocument.getSelection();
    if (!selection?.rangeCount || selection.isCollapsed) return {};
    const range = selection.getRangeAt(0);
    if (!article.contains(range.commonAncestorContainer)) return {};
    const index = passageIndex(article, originalRows);
    const pieces = [];
    for (const part of index.parts) {
        const {node} = part;
        if (!range.intersectsNode(node) || node.parentElement.closest(".council-table-filtered")) continue;
        const from = range.startContainer === node ? range.startOffset : 0;
        const to = range.endContainer === node ? range.endOffset : node.length;
        const piece = node.data.slice(from, to);
        if (piece) pieces.push({node, piece, heading:part.heading,
            start:part.start + compact(node.data.slice(0, from)).length});
    }
    // A selection across filtered or sorted rows can cover several separate original ranges.
    pieces.sort((a,b) => a.node.compareDocumentPosition(b.node) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1);
    const ranges = [];
    for (const {start, piece} of pieces) {
        const end = start + compact(piece).length;
        if (end === start) continue;
        if (ranges.at(-1)?.[1] === start) ranges.at(-1)[1] = end;
        else ranges.push([start, end]);
    }
    if (!ranges.length) return {};
    const rendered = selection.toString().trim(), joined = pieces.map(p => p.piece).join("").trim();
    const anchor = {section:pieces[0].heading?.textContent || whole, quote_start:ranges[0][0],
        quote:compact(rendered) === compact(joined) ? rendered : joined,
        ...(ranges.length > 1 ? {quote_ranges:ranges} : {})};
    if (whole === "整篇讨论" && !locate(index, anchor, true)) anchor.quote_ambiguous = true;
    return anchor;
}

function locate(index, props, earlierDraft = false) {
    // Offsets only identify the exact draft read, never a later use of the same words.
    if (earlierDraft && (props.quote_ranges || props.quote_ambiguous)) return null;
    const whole = props.section === "整篇方案" || props.section === "整篇讨论";
    const quote = compact(props.quote || "");
    if (!quote) {
        if (whole) return null;
        const title = index.parts.filter(p => p.title && p.title.textContent === props.section);
        if (!title.length || title[0].title !== title.at(-1).title) return null;
        return {start:title[0].start, end:title.at(-1).end};
    }
    const inSection = start => whole ||
        index.parts.find(p => p.end > start)?.heading?.textContent === props.section;
    const offset = earlierDraft ? null : props.quote_start;
    if (Number.isSafeInteger(offset) && offset >= 0 && index.text.startsWith(quote, offset) && inSection(offset))
        return {start:offset, end:offset + quote.length};
    // Older notes have only a section and quote. Mark a passage only if it can be identified.
    let found;
    for (let at = index.text.indexOf(quote); at !== -1; at = index.text.indexOf(quote, at + 1)) {
        if (!inSection(at)) continue;
        if (found !== undefined) return null;
        found = at;
    }
    return found === undefined ? null : {start:found, end:found + quote.length};
}

class ProtocolAnnotations {
    constructor(article, originalRows, sidebar = null) {
        this.article = article;
        this.originalRows = originalRows;
        this.sidebar = sidebar;
        if (sidebar) return;
        const popup = this.popup = article.ownerDocument.createElement("div");
        popup.className = "council-thread-popup";
        popup.setAttribute("popover", "auto");
        popup.setAttribute("role", "dialog");
        popup.setAttribute("aria-label", "原文评论");
        article.after(popup);
        popup.onmouseenter = () => clearTimeout(this.timer);
        popup.onmouseleave = () => this.leave();
        popup.ontoggle = () => { if (!popup.matches(":popover-open")) popup.empty(); };
        popup.addEventListener("click", e => {
            if (e.target.closest(".council-actions button")) popup.hidePopover();
        }, true);
        this.onScroll = () => popup.hidePopover();
        article.parentElement.addEventListener("scroll", this.onScroll);
    }
    dispose() {
        if (this.sidebar) return;
        clearTimeout(this.timer);
        this.article.parentElement?.removeEventListener("scroll", this.onScroll);
        this.popup.remove();
    }
    leave() {
        clearTimeout(this.timer);
        if (!this.pinned) this.timer = setTimeout(() => this.popup.hidePopover(), 220);
    }
    show(mark, roots, start, pinned, event) {
        clearTimeout(this.timer);
        const popup = this.popup;
        if (popup.matches(":popover-open") && this.pinned && !pinned) return;
        this.openStart = start;
        this.pinned = pinned;
        this.openIds = roots.map(root => root.id);
        popup.empty();
        const close = popup.createEl("button", {text:"关闭", cls:"council-thread-close"});
        close.onclick = () => { popup.hidePopover(); mark.focus({preventScroll:true}); };
        this.render(popup, roots);
        if (!popup.matches(":popover-open")) popup.showPopover();
        const window = mark.ownerDocument.defaultView;
        const rects = Array.from(mark.getClientRects());
        const rect = rects.find(r => event && event.clientY >= r.top && event.clientY <= r.bottom)
            || mark.getBoundingClientRect();
        const gap = 4, margin = 8;
        const left = Math.max(margin, Math.min(rect.left, window.innerWidth - popup.offsetWidth - margin));
        const top = rect.bottom + gap + popup.offsetHeight <= window.innerHeight - margin
            ? rect.bottom + gap : Math.max(margin, rect.top - popup.offsetHeight - gap);
        popup.style.left = left + "px";
        popup.style.top = top + "px";
        if (event?.type === "keydown") close.focus({preventScroll:true});
    }
    update(roots, render, draftHash = null) {
        const {article, popup} = this;
        this.marks = new Map();
        this.render = render;
        const openIds = popup?.matches(":popover-open") ? this.openIds : null;
        clearTimeout(this.timer);
        const parents = new Set();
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
            if (Array.isArray(pieces) && pieces.length && pieces.every(p => Array.isArray(p) && p.length === 2 &&
                p.every(Number.isSafeInteger) && p[0] >= 0 && p[0] < p[1] && p[1] <= index.text.length) &&
                pieces.map(([a,b]) => index.text.slice(a,b)).join("") === compact(root.properties.quote || "")) {
                for (const [start,end] of pieces) ranges.push({start, end, root});
                continue;
            }
            const range = locate(index, root.properties, earlier);
            if (range) ranges.push({...range, root});
        }
        const focusable = new Set();
        let reopen;
        for (const {node, start, end} of index.parts) {
            const hits = ranges.filter(r => r.start < end && r.end > start);
            if (!hits.length) continue;
            const cuts = new Set([start, end]);
            for (const hit of hits) {
                cuts.add(Math.max(start, hit.start));
                cuts.add(Math.min(end, hit.end));
            }
            const boundaries = [...cuts].sort((a,b) => a-b);
            const offsets = [];
            for (let i = 0; i < node.length; i++) if (/\S/.test(node.data[i])) offsets.push(i);
            const fragment = node.ownerDocument.createDocumentFragment();
            let raw = 0;
            for (let i = 1; i < boundaries.length; i++) {
                const from = boundaries[i-1], to = boundaries[i];
                const threads = hits.filter(r => r.start <= from && r.end >= to).map(r => r.root);
                if (!threads.length) continue;
                const a = offsets[from-start], b = offsets[to-start-1]+1;
                fragment.append(node.data.slice(raw, a));
                // SVG text ignores HTML spans. Mermaid can also use HTML labels inside foreignObject.
                const mark = node.parentElement.namespaceURI === svgNamespace
                    ? node.ownerDocument.createElementNS(svgNamespace, "tspan")
                    : node.ownerDocument.createElement("span");
                mark.setAttribute("class", "council-comment-anchor");
                for (const thread of threads) if (!this.marks.has(thread.id)) this.marks.set(thread.id, mark);
                mark.textContent = node.data.slice(a, b);
                mark.setAttribute("role", "button");
                const group = threads.map(r => r.id).join("/");
                mark.tabIndex = focusable.has(group) ? -1 : 0;
                focusable.add(group);
                const show = (pinned, event) => this.show(mark, threads, from, pinned, event);
                if (this.sidebar) {
                    this.sidebar.bindMark(mark, threads);
                    fragment.append(mark);
                    raw = b;
                    continue;
                }
                mark.setAttribute("aria-haspopup", "dialog");
                mark.onmouseenter = e => { if (!e.buttons) show(false, e); };
                mark.onmouseleave = () => this.leave();
                mark.onclick = e => {
                    if (e.metaKey || e.ctrlKey || !mark.ownerDocument.getSelection().isCollapsed) return;
                    e.preventDefault();
                    show(true, e);
                };
                mark.onkeydown = e => {
                    if (e.key !== "Enter" && e.key !== " ") return;
                    e.preventDefault();
                    show(true, e);
                };
                if (openIds && from <= this.openStart && this.openStart < to && threads.some(r => openIds.includes(r.id)))
                    reopen = show;
                fragment.append(mark);
                raw = b;
            }
            fragment.append(node.data.slice(raw));
            node.replaceWith(fragment);
        }
        if (reopen) reopen(this.pinned);
        else if (openIds) popup.hidePopover();
    }
}

module.exports = {ProtocolAnnotations, selectedPassage, locate};
