"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {topic, draftPath, prepareDraft, replaceDraft, digest, sectionKeys} =
    require("../../obsidian/council-standards/discussion-tools.cjs");
const {locate} = require("../../obsidian/council-standards/protocol-annotations.cjs");

test("only the intended discussion file opens in the review pane", () => {
    const path = draftPath("门诊", "随访时间");
    assert.deepEqual(topic(path), {project:"门诊", title:"随访时间", folder:"Discussions/门诊/随访时间"});
    for (const p of [undefined, "Discussions/讨论区.md", "Protocols/门诊/讨论稿.md",
        "Discussions/门诊/随访时间/评论/讨论稿.md", "Discussions/门诊/随访时间/其他.md"]) assert.equal(topic(p), null);
    for (const invalid of ["..", "x/abc", "a\\b", ".hide", "", "x.", "a".repeat(65), "x|y"])
        assert.throws(() => draftPath("门诊", invalid));
});

test("an edit preserves properties and refuses to overwrite a concurrent revision", () => {
    const front = "---\ncouncil_discussion: d-0123456789\ntags: [abc]\n---";
    const source = prepareDraft(front, "## 章节\n原文");
    assert.equal(replaceDraft(source, digest(source), "新正文"), front + "\n\n新正文\n");
    assert.throws(() => replaceDraft(source + "x", digest(source), "新正文"));
    for (const text of ["  ", "x\0x", "文".repeat(800000)]) assert.throws(() => prepareDraft(front, text));
});

test("an earlier quote needs a unique match in its own section regardless of its stale offset", () => {
    const h1 = {textContent:"范围"}, h2 = {textContent:"其他"};
    const index = {text:"旧值旧值新值新值", parts:[{end:6, heading:h1}, {end:8, heading:h2}]};
    const anchor = {section:"范围", quote:"旧值", quote_start:2};
    assert.deepEqual(locate(index, anchor), {start:2,end:4});
    assert.equal(locate(index, anchor, true), null);
    assert.equal(locate(index, {...anchor, quote:"不存在"}, true), null);
    const moved = {...anchor, quote:"新值"};
    assert.deepEqual(locate(index, moved, true), {start:4,end:6});
    assert.equal(locate(index, {...moved, quote_ranges:[[4,6]]}, true), null);
    assert.equal(locate(index, {...moved, quote_ambiguous:true}, true), null);
    assert.equal(locate(index, {section:"整篇讨论",quote:""}, true), null);
});

test("only changed sections lose their read status after a rewrite or reorder", () => {
    const old = sectionKeys(["甲", "乙", "丙", "丙"]);
    const next = sectionKeys(["乙", "甲改", "丙", "丙"]);
    assert.equal(old[1], next[0]);
    assert.notEqual(old[0], next[1]);
    assert.notEqual(old[2], next[3]);
    assert.deepEqual(old.slice(2), next.slice(2));
});

const {placeThreads} = require("../../obsidian/council-standards/discussion-tools.cjs");

test("margin notes share paragraph positions without overlapping, compact mode removes gaps", () => {
    const items = [
        {anchor:500, height:50, order:4}, {anchor:24, height:80, order:2},
        {anchor:30, height:50, order:3}, {anchor:24, height:100, order:1}
    ];
    const aligned = placeThreads(items, true);
    assert.deepEqual(aligned.ordered.map(i => i.order), [1,2,3,4]);
    assert.deepEqual(aligned.ordered.map(i => i.top), [24,134,224,500]);
    assert.equal(aligned.end, 560);
    const list = placeThreads([...items, {anchor:Infinity, height:30, order:0}], false);
    assert.deepEqual(list.ordered.map(i => i.top), [0,110,200,260,320]);
    assert.equal(list.end, 360);
    assert.deepEqual(placeThreads([], true), {ordered:[],end:0});
});
