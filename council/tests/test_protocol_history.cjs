"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {outline, orderEditions, timeline, changes, previewMarkdown, footnoteIndex, withFootnotes, inlineRanges} =
    require("../../obsidian/council-standards/protocol-history.cjs");

// Model the native heading offsets that the separate desktop test obtains from Obsidian.
function edition(label, markdown) {
    const headings = Array.from(markdown.matchAll(/^(#{1,6}) (.+)$/gm), match => ({
        level:match[1].length, heading:match[2], position:{
            start:{offset:match.index}, end:{offset:match.index + match[0].length}
        }
    }));
    return {hash:label, edition:label, sections:outline(markdown, headings)};
}

function historyOf(result, path) {
    return [...result.active.values()].find(history => history.last.path === path);
}

test("a chapter only records changes to its text and its own subsections", () => {
    const source = "# 方案\n## 6. 模型\n文字相同。\n### 6.2 窗口\n60 月。\n### 原则\n按月计算。\n## 结局\n既定结局。";
    const second = source.replace("60 月。", "60 月和 120 月。");
    const third = second.replace("既定结局。", "结局修订。");
    const versions = [edition("第一稿", source), edition("第二稿", second), edition("第三稿", third)];
    const result = timeline({versions, unordered:[]});
    const window = historyOf(result, "6. 模型 › 6.2 窗口");
    assert.deepEqual(window.events.map(e => e.version.edition), ["第一稿", "第二稿"]);
    assert.deepEqual(changes(window.events[1].before.body, window.events[1].after.body),
        [{before:"60 月。", after:"60 月和 120 月。"}]);
    assert.equal(historyOf(result, "6. 模型").events.length, 2);
    assert.equal(historyOf(result, "6. 模型 › 原则").events.length, 1);
    assert.equal(historyOf(result, "结局").events.at(-1).version.edition, "第三稿");
    assert.equal(result.active.size, 4);
});

test("deletion retains the chapter and a later restoration removes it from the deleted menu", () => {
    const first = edition("第一稿", "# 方案\n## 入组\n内容。\n## 退出\n旧条件。");
    const second = edition("第二稿", "# 方案\n## 入组\n新内容。");
    const third = edition("第三稿", "# 方案\n## 入组\n新内容。\n## 退出\n新条件。");
    const removed = timeline({versions:[first, second], unordered:[]}).deleted[0];
    assert.equal(removed.last.path, "退出");
    assert.equal(removed.events.at(-1).before.body, "旧条件。");
    const restored = timeline({versions:[first, second, third], unordered:[]});
    assert.deepEqual(restored.deleted, []);
    assert.deepEqual(historyOf(restored, "退出").events.map(e => e.kind), ["新增", "删除", "恢复"]);
});

test("renumbering, renaming and moving retain an identifiable chapter without merging duplicate titles", () => {
    const first = edition("第一稿", "# 方案\n## 1. 入组\n### 1.1 窗口\n甲窗口。\n## 2. 随访\n### 2.1 窗口\n乙窗口。\n### 期限\n只在此处。");
    const second = edition("第二稿", "# 方案\n## 2. 入组\n### 2.1 窗口\n甲窗口。\n### 期限\n只在此处。\n## 3. 随访\n### 3.1 观察窗口\n乙窗口。");
    const result = timeline({versions:[first, second], unordered:[]});
    assert.deepEqual(historyOf(result, "2. 入组 › 2.1 窗口").events.map(e => e.kind), ["新增"]);
    assert.equal(historyOf(result, "2. 入组 › 期限").events.at(-1).kind, "移动");
    const renamed = historyOf(result, "3. 随访 › 3.1 观察窗口").events.at(-1);
    assert.equal(renamed.kind, "改名");
    assert.equal(renamed.before.path, "2. 随访 › 2.1 窗口");
    assert.deepEqual(result.deleted, []);
});

test("explicit predecessors ignore unrelated editions and opening an archive stops at its own head", () => {
    const names = ["草稿", "初审", "复审", "未发布的分支"];
    const records = new Map(names.map(label => [label, edition(label, "## 方法\n" + label)]));
    const parents = {"草稿":null, "初审":"草稿", "复审":"初审", "未发布的分支":"草稿"};
    const ordered = current => orderEditions(records.get(current), records, parents, current === "初审").versions.map(v => v.edition);
    assert.deepEqual(ordered("复审"), ["草稿", "初审", "复审"]);
    assert.deepEqual(ordered("初审"), ["草稿", "初审"]);
    assert.throws(() => orderEditions(records.get("复审"), records, {"复审":"缺少的原稿"}, false));
    assert.throws(() => orderEditions(records.get("复审"), records, {"复审":"初审", "初审":"复审"}, false));
});

test("older unlinked numbered editions stay readable and uncertain order is explicitly flagged", () => {
    const recorded = ["V9 审阅稿 2（12 月）", "V9 审阅稿 1（12 月）", "V9 审阅稿 3（12 月）"];
    const records = new Map(recorded.map(label => [label, edition(label, "## 模型\n" + label)]));
    const legacy = orderEditions(records.get(recorded[0]), records, {}, true);
    assert.deepEqual(legacy.versions.map(v => v.edition), [recorded[1], recorded[0]]);
    assert.deepEqual(legacy.unordered, []);
    const entries = ["开始", "更改", "本次"].map((label, i) => edition(label, "## 项目\n正文 " + i));
    const unknown = orderEditions(entries[2], new Map(entries.map(e => [e.hash,e])), {}, false);
    const result = timeline(unknown);
    assert.equal(result.unordered, true);
    assert.deepEqual(historyOf(result, "项目").events.map(e => e.kind), ["本版记录", "版本对照", "版本对照"]);
});

test("changed passages omit unchanged sentences and never split a Markdown table row", () => {
    const old = "相同。旧句。相同的中段。\n| 旧值 | 1 |\n末句。";
    const updated = "相同。新句。相同的中段。\n| 新值 | 2 |\n末句。";
    assert.deepEqual(changes(old, updated), [
        {before:"旧句。", after:"新句。"}, {before:"| 旧值 | 1 |", after:"| 新值 | 2 |"}
    ]);
    assert.deepEqual(changes("甲。\n乙。", "甲。\n\n乙。"), []);
});

test("long editions retain unchanged text between revisions at opposite ends", () => {
    const stable = Array.from({length:1100}, (_, index) => "观察项目 " + index + "。").join("\n");
    assert.deepEqual(changes("开始甲。\n" + stable + "\n结束甲。", "开始乙。\n" + stable + "\n结束乙。"), [
        {before:"开始甲。", after:"开始乙。"}, {before:"结束甲。", after:"结束乙。"}
    ]);
});

test("a new paragraph is marked as a unit even when it repeats a few words from other paragraphs", () => {
    const tokens = paragraphs => paragraphs.flatMap((words, group) => words.split(" ").map(key => ({
        key, group, weight:/^\p{P}+$/u.test(key) ? 0 : key.length
    })));
    const before = tokens(["旧段 。", "阴性对照 采用 住院 主诊断 ， 解释 限于 该 结局 的 偏倚 。"]);
    const after = tokens(["阴性对照 用于 核查 住院 主诊断 。", "新论文 的 病例 限于 首次 诊断 。"]);
    const ranges = inlineRanges(before, after);
    assert.ok(after.every((token, index) => token.group !== 1 ||
        ranges.some(r => r.after[0] <= index && index < r.after[1])));
    assert.deepEqual(inlineRanges(tokens(["每月 复查 。 照常 。"]), tokens(["每月 复查 。", "照常 。"])), []);
});

test("renders a changed row with its true headers and deleted footnotes as readable references", () => {
    const source = "| 报告时点 | 窗口 |\n| --- | --- |\n| 5 年 | 60 月 |\n| 10 年 | 120 月 |";
    const row = "| 10 年 | 120 月 |";
    assert.equal(previewMarkdown(row, source).trim(), "| 报告时点 | 窗口 |\n| --- | --- |\n" + row);
    assert.equal(previewMarkdown(source, source), source);
    const citation = "[^研究]: Author. My study. [DOI](https://doi.org/example)";
    assert.equal(previewMarkdown(citation, citation), "- Author. My study. [DOI](https://doi.org/example)");
    assert.equal(changes("", citation)[0].after, citation);
    const code = "~~~markdown\n" + citation + "\n~~~";
    assert.equal(previewMarkdown(code, code), code);
});

test("excerpt boundaries preserve paragraphs, inline footnotes and fenced Markdown", () => {
    const original = "同段。按月合并。[^endpoints] 不变。";
    const updated = "同段。按月合并。[^study] 不变。";
    assert.deepEqual(changes(original, updated), [{before:"按月合并。[^endpoints]", after:"按月合并。[^study]"}]);
    const p = "随访。[^r][^s] 规则生效。\n\n**阴性对照**用于核查。";
    assert.deepEqual(changes("", p), [{before:"", after:p}]);
    assert.deepEqual(changes("~~~r\nf(1)\n~~~", "~~~r\nf(2)\n~~~"),
        [{before:"~~~r\nf(1)\n~~~", after:"~~~r\nf(2)\n~~~"}]);
});

test("each edition supplies only referenced footnotes with its original numbering and full Markdown", () => {
    const source = "[^a]: First.\n\n[^b]: Second.\n    Continuation with [article](https://example.org/).";
    const at = source.indexOf("[^b]");
    const cache = [{id:"a", position:{start:{offset:0}, end:{offset:at-2}}},
        {id:"b", position:{start:{offset:at}, end:{offset:source.length}}}];
    const current = footnoteIndex(source, cache, [{id:"a"},{id:"a"},{id:"b"}]);
    const old = footnoteIndex("[^b]: Old.", [{id:"b",position:{start:{offset:0},end:{offset:10}}}], [{id:"b"}]);
    assert.equal(current.get("b").number, 2);
    assert.equal(old.get("b").number, 1);
    assert.equal(withFootnotes("结论。[^b][^b]", current), "结论。[^b][^b]\n\n" + source.slice(at));
    assert.equal(withFootnotes("结论。[^b]", old), "结论。[^b]\n\n[^b]: Old.");
});
