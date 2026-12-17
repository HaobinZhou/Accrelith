const crypto = require("crypto");

const HOME = "Discussions/讨论区.md";
const digest = text => crypto.createHash("sha256").update(text).digest("hex");

function topic(path) {
    const match = /^Discussions\/([^/]+)\/([^/]+)\/讨论稿\.md$/u.exec(path);
    if (!match) return null;
    const [, project, title] = match;
    return {project, title, folder:"Discussions/" + project + "/" + title};
}

function draftPath(project, title) {
    for (const name of [project, title]) {
        if (!name || /(^[. ]|[. ]$|[\x00-\x1f\\/:*?"<>|#^\[\]])/u.test(name) ||
            [...name].length > 64 || Buffer.byteLength(name) > 240)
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

// A check means "read this text", never acceptance. Only unchanged sections retain it.
function sectionKeys(sections) {
    const counts = new Map();
    return sections.map(text => {
        const hash = digest(text);
        const index = counts.get(hash) || 0;
        counts.set(hash, index + 1);
        return hash + "-" + index;
    });
}

// Keep the page fixed. Only the margin notes are displaced when several share a line.
function placeThreads(items, aligned, gap = 10) {
    const ordered = [...items].sort((a, b) => a.anchor - b.anchor || a.order - b.order);
    let end = 0;
    for (const item of ordered) {
        item.top = Math.max(end, aligned && Number.isFinite(item.anchor) ? item.anchor : 0);
        end = item.top + item.height + gap;
    }
    return {ordered, end};
}

module.exports = {HOME, digest, topic, draftPath, prepareDraft, replaceDraft, sectionKeys, placeThreads};
