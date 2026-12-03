/* Section history is derived from Obsidian's Markdown outline and the published text. */
"use strict";

function headingName(title) {
    return title.normalize("NFKC").trim().replace(/^(?:第[零〇一二三四五六七八九十百\d]+[章节]\s*|(?:\d+(?:\.\d+)*[.)、]?\s+))/u, "")
        .replace(/[*_\x60]/g, "").trim().toLowerCase();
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
        const {level, position} = heading;
        closeUntil(level, position.start.offset);
        if (i === 0 && level === 1) continue;
        const title = heading.heading.trim();
        const parent = parents.at(-1);
        const name = headingName(title);
        const section = {title, name, level, index:sections.length, start:position.end.offset,
            parent:parent?.key || "", key:JSON.stringify([...(parent?.parts || []), name]),
            parts:[...(parent?.parts || []), name], path:parent ? parent.path + " › " + title : title};
        sections.push(section);
        parents.push(section);
    }
    closeUntil(0, source.length);
    return sections;
}

function editionNumber(label) {
    const numbered = label.match(/(?:审阅稿|修订稿|edition|revision|draft)\s*[v.#]?\s*(\d+)/iu) ||
        label.match(/第\s*(\d+)\s*[稿版]/u) || label.match(/^\s*v(\d+)\b/iu);
    if (numbered) return Number(numbered[1]);
    const chinese = label.match(/第([一二三四五六七八九十])(?:稿|版)/u);
    return chinese ? "一二三四五六七八九十".indexOf(chinese[1]) + 1 : null;
}

function orderEditions(current, records, parents, isArchive) {
    const chain = [current], seen = new Set([current.hash]);
    let cursor = current.hash;
    while (Object.hasOwn(parents, cursor)) {
        const parent = parents[cursor];
        if (parent === null) return {versions:chain.reverse(), unordered:[]};
        if (seen.has(parent)) throw Error("版本关系成环，无法显示可信的章节历史。");
        const record = records.get(parent);
        if (!record) throw Error("上一版原稿尚未同步，请稍后再打开章节历史。");
        seen.add(parent);
        chain.push(record);
        cursor = parent;
    }
    chain.reverse();
    // Editions from before the predecessor record was introduced still have immutable originals.
    const legacy = [...records.values()].filter(v => !seen.has(v.hash) && !Object.hasOwn(parents, v.hash));
    const oldest = editionNumber(chain[0].edition);
    const numbers = legacy.map(v => editionNumber(v.edition));
    if (oldest !== null && numbers.every(n => n !== null) && new Set([oldest, ...numbers]).size === numbers.length + 1) {
        const earlier = legacy.filter(v => editionNumber(v.edition) < oldest)
            .sort((a,b) => editionNumber(a.edition) - editionNumber(b.edition));
        return {versions:[...earlier, ...chain], unordered:[]};
    }
    if (!isArchive && legacy.length === 1) return {versions:[legacy[0], ...chain], unordered:[]};
    return {versions:chain, unordered:legacy};
}

function pairSections(before, after, keys = [s => s.key, s => s.key + "\n" + s.body, s => s.name, s => s.body]) {
    const previous = new Set(before), incoming = new Set(after), pairs = new Map();
    function indexBy(items, keyOf) {
        const index = new Map();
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
    return {pairs, removed:[...previous]};
}

function timeline({versions, unordered}) {
    const histories = [];
    let active = new Map(), previous = null;
    for (const version of versions) {
        const {pairs, removed} = pairSections(previous?.sections || [], version.sections);
        const inactive = new Map(histories.filter(h => h.events.at(-1)?.kind === "删除").map(h => [h.last, h]));
        const restored = pairSections([...inactive.keys()], version.sections.filter(s => !pairs.has(s)),
            [s => s.key, s => s.key + "\n" + s.body]).pairs;
        const next = new Map();
        for (const section of version.sections) {
            const prior = pairs.get(section);
            let history = active.get(prior) || inactive.get(restored.get(section));
            if (!history) { history = {events:[], last:section}; histories.push(history); }
            const kind = restored.has(section) ? "恢复" : !prior ? (!previous && unordered.length ? "本版记录" : "新增") : prior.name !== section.name ? "改名" :
                prior.parent !== section.parent ? "移动" : prior.body !== section.body ? "修改" : "";
            if (kind) history.events.push({kind, previous, version, before:prior, after:section});
            history.last = section;
            next.set(section, history);
        }
        for (const section of removed) {
            active.get(section).events.push({kind:"删除", previous, version, before:section});
        }
        active = next;
        previous = version;
    }
    const deleted = histories.filter(h => h.events.at(-1).kind === "删除");
    // With unnumbered older manuscripts we can still show exact comparisons without inferring their order.
    for (const other of unordered) {
        const {pairs, removed} = pairSections(other.sections, previous.sections);
        for (const [section, prior] of pairs) {
            if (section.body !== prior.body || section.name !== prior.name)
                active.get(section).events.push({kind:"版本对照", previous:other, version:previous, before:prior, after:section});
        }
        for (const section of removed) deleted.push({last:section, events:[
            {kind:"旧稿可见", previous:other, version:previous, before:section}]});
    }
    return {active, deleted, unordered:unordered.length > 0};
}

function comparisonUnits(text) {
    const sentences = new Intl.Segmenter("zh", {granularity:"sentence"});
    const units = [];
    function add(start, end) {
        const key = text.slice(start, end).trim();
        if (key) units.push({key, start, end});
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
            fence = {char:marker[1][0], length:marker[1].length, start:offset};
        } else if (/^\s*(?:\||[#>*-]|\d+[.)]\s|\[\^[^\]]+\]:)/u.test(line)) {
            add(offset, end);
        } else {
            // Keep Markdown tokens intact when locating sentence boundaries in the original source.
            const protectedLine = line.replace(/\[\^[^\]]+\]|\[\[[^\]]+\]\]|\[[^\]]*\]\([^)]*\)|\x60[^\x60]+\x60|\*\*.+?\*\*|__.+?__/gu,
                match => "字".repeat(match.length));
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
    const entries = new Map(), numbers = new Map();
    for (const ref of references) {
        if (!numbers.has(ref.id)) numbers.set(ref.id, numbers.size + 1);
    }
    for (const {id, position} of definitions) {
        if (!entries.has(id)) entries.set(id, {
            number:numbers.get(id), markdown:source.slice(position.start.offset, position.end.offset)
        });
    }
    return entries;
}

function withFootnotes(markdown, footnotes) {
    const definitions = new Set();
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
        // A changed row remains legible with its original column headers.
        if (line.startsWith("|") && !lines[i - 1]?.startsWith("|") && !divider.test(lines[i + 1] || "")) {
            const where = sourceLines.findIndex(l => l.trim() === line);
            if (where >= 0 && sourceLines.findIndex((l, index) => index > where && l.trim() === line) === -1) {
                let first = where;
                while (first > 0 && sourceLines[first - 1].trim().startsWith("|")) first--;
                if (where > first + 1 && divider.test(sourceLines[first + 1])) {
                    const header = sourceLines[first].trimEnd();
                    preview.push("", identifyContext ? header.replace(/\|?$/u,
                        ' <span class="council-column-context"></span> |') : header, sourceLines[first + 1]);
                }
            }
        }
        // Obsidian suppresses unused footnote definitions in standalone excerpts.
        preview.push(line.replace(/^\[\^[^\]]+\]:\s*/u, "- "));
    }
    return preview.join("\n");
}

// Return half-open token ranges for each changed run. Both sentence and inline comparisons use these anchors.
function changedRanges(a, b) {
    let start = 0, endA = a.length, endB = b.length;
    while (start < endA && start < endB && a[start].key === b[start].key) start++;
    while (endA > start && endB > start && a[endA - 1].key === b[endB - 1].key) { endA--; endB--; }
    const n = endA - start, m = endB - start;
    if (!n && !m) return [];
    if (!n || !m) return [{before:[start, endA], after:[start, endB]}];
    if (n * m > 1000000) {
        // Split large passages on shared content before allocating the LCS table.
        const positions = new Map(), middle = start + m / 2;
        for (let j = start; j < endB; j++) {
            const prior = positions.get(b[j].key);
            if (prior === undefined || Math.abs(j - middle) < Math.abs(prior - middle)) positions.set(b[j].key, j);
        }
        let anchor, best = Infinity;
        for (let i = start; i < endA; i++) {
            const j = positions.get(a[i].key);
            if (j === undefined) continue;
            const distance = Math.abs((i-start)/n - .5) + Math.abs((j-start)/m - .5);
            if (distance < best) { best = distance; anchor = [i, j]; }
        }
        if (!anchor) return [{before:[start, endA], after:[start, endB]}];
        const [i, j] = anchor;
        const flank = (fromA, toA, fromB, toB) =>
            changedRanges(a.slice(fromA,toA), b.slice(fromB,toB)).map(block => ({
                before:block.before.map(k => fromA + k), after:block.after.map(k => fromB + k)
            }));
        return [...flank(start, i, start, j), ...flank(i+1, endA, j+1, endB)];
    }
    const lengths = Array.from({length:n + 1}, () => new Uint32Array(m + 1));
    for (let i = n - 1; i >= 0; i--)
        for (let j = m - 1; j >= 0; j--)
            lengths[i][j] = a[start+i].key === b[start+j].key ? lengths[i+1][j+1]+1 : Math.max(lengths[i+1][j], lengths[i][j+1]);
    const blocks = [];
    let i = 0, j = 0, oldStart = 0, newStart = 0;
    function flush() {
        if (oldStart !== i || newStart !== j)
            blocks.push({before:[start+oldStart, start+i], after:[start+newStart, start+j]});
    }
    while (i < n || j < m) {
        if (i < n && j < m && a[start+i].key === b[start+j].key) {
            flush();
            oldStart = ++i;
            newStart = ++j;
        } else if (i < n && (j === m || lengths[i+1][j] >= lengths[i][j+1])) {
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
    const excerpt = (text, units, [start, end]) =>
        start === end ? "" : text.slice(units[start].start, units[end - 1].end).trim();
    return changedRanges(a, b).map(block => ({
        before:excerpt(before, a, block.before), after:excerpt(after, b, block.after)
    }));
}

const words = new Intl.Segmenter("zh", {granularity:"word"});

function renderedWords(body, footnotes) {
    const tokens = [], nodes = [];
    if (!body) return {tokens, nodes};
    const walker = body.ownerDocument.createTreeWalker(body, body.ownerDocument.defaultView.NodeFilter.SHOW_TEXT);
    let offset = 0, run = "", block, region, group = -1, link = "";
    function flush() {
        const base = offset - run.length;
        for (const {segment, index, isWordLike} of words.segment(run)) {
            if (segment.trim()) tokens.push({key:"text\0" + link + "\0" + segment,
                start:base + index, end:base + index + segment.length, group, weight:isWordLike ? segment.length : 0});
        }
        run = "";
    }
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        const el = node.parentElement;
        if (!node.length || el.closest(".footnotes,[hidden],[aria-hidden=true],.council-history-context,script,style,svg")) continue;
        const button = el.closest("button");
        if (button && !button.dataset.footref) continue;
        const currentBlock = el.closest("p,li,td,th,pre,h1,h2,h3,h4,h5,h6,blockquote") || body;
        const currentRegion = el.closest("tr") || currentBlock;
        const currentLink = el.closest("a")?.getAttribute("href") || "";
        if (currentBlock !== block || currentRegion !== region || currentLink !== link || button) flush();
        if (currentRegion !== region) { region = currentRegion; group++; }
        block = currentBlock;
        link = currentLink;
        nodes.push({node, start:offset, end:offset + node.length});
        if (button) {
            const id = button.dataset.footref;
            tokens.push({key:"ref\0" + id + "\0" + (footnotes?.get(id)?.markdown || ""),
                start:offset, end:offset + node.length, group, weight:1});
        } else run += node.data;
        offset += node.length;
    }
    flush();
    return {tokens, nodes};
}

function inlineRanges(old, updated) {
    const edits = changedRanges(old, updated);
    if (!edits.length || !old.length || !updated.length ||
        (old[0].group === old.at(-1).group && updated[0].group === updated.at(-1).group))
        return edits;
    // Keep incidental words in one paragraph from aligning with a different, newly written paragraph.
    // A continuous shared phrase can still cross a paragraph split or merge.
    const runs = [], pairs = new Map(), bestOld = new Map(), bestNew = new Map();
    let i = 0, j = 0;
    for (const edit of [...edits, {before:[old.length, old.length], after:[updated.length, updated.length]}]) {
        while (i < edit.before[0]) {
            const a = old[i].group, b = updated[j].group, key = a + ":" + b;
            let pair = pairs.get(key);
            if (!pair) { pair = {a, b, weight:0}; pairs.set(key, pair); }
            const start = i, next = j;
            let weight = 0;
            while (i < edit.before[0] && old[i].group === a && updated[j].group === b) {
                weight += old[i].weight;
                i++; j++;
            }
            pair.weight += weight;
            runs.push({start, next, count:i-start, weight, pair});
        }
        i = edit.before[1]; j = edit.after[1];
    }
    for (const pair of pairs.values()) {
        if (pair.weight > (bestOld.get(pair.a)?.weight || 0)) bestOld.set(pair.a, pair);
        if (pair.weight > (bestNew.get(pair.b)?.weight || 0)) bestNew.set(pair.b, pair);
    }
    const result = [];
    i = 0; j = 0;
    for (const {start, next, count, weight, pair} of runs) {
        const wholeBlock = weight > 0 && (
            (old[start-1]?.group !== pair.a && old[start+count]?.group !== pair.a) ||
            (updated[next-1]?.group !== pair.b && updated[next+count]?.group !== pair.b));
        if ((bestOld.get(pair.a) !== pair || bestNew.get(pair.b) !== pair) &&
            (count < 2 || weight < 8) && !wholeBlock) continue;
        if (i < start || j < next) result.push({before:[i, start], after:[j, next]});
        i = start + count; j = next + count;
    }
    if (i < old.length || j < updated.length) result.push({before:[i, old.length], after:[j, updated.length]});
    return result;
}

function markRuns({nodes, tokens}, blocks, side, tag, cls) {
    const ranges = [];
    for (const block of blocks) {
        const [first, end] = block[side];
        if (first !== end) ranges.push({start:tokens[first].start, end:tokens[end - 1].end});
    }
    let index = 0;
    for (const {node, start, end} of nodes) {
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

module.exports = {headingName, outline, orderEditions, pairSections, timeline, changes, previewMarkdown,
    footnoteIndex, withFootnotes, inlineRanges, markRevisions};
