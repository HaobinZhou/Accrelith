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
    constructor(article, originalRows, sidebar) {
        this.article = article;
        this.originalRows = originalRows;
        this.sidebar = sidebar;
    }
    update(roots, draftHash = null) {
        const {article} = this;
        this.sidebar.marks.clear();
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
                mark.textContent = node.data.slice(a, b);
                mark.setAttribute("role", "button");
                const group = threads.map(r => r.id).join("/");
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
}

module.exports = {ProtocolAnnotations, selectedPassage, locate};
