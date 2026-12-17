const {Notice, getFrontMatterInfo, parseYaml, TFolder} = require("obsidian");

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

function readReviewNote(source) {
    const info = getFrontMatterInfo(source);
    return {properties: info.exists ? parseYaml(info.frontmatter) || {} : {}, body: source.slice(info.contentStart)};
}

async function ensureFolder(vault, folder) {
    let partial = "";
    for (const segment of folder.split("/")) {
        partial = partial ? partial + "/" + segment : segment;
        if (!(vault.getAbstractFileByPath(partial) instanceof TFolder)) {
            try { await vault.createFolder(partial); }
            catch (error) { if (!(vault.getAbstractFileByPath(partial) instanceof TFolder)) throw error; }
        }
    }
}

module.exports = {button, field, readReviewNote, ensureFolder};
