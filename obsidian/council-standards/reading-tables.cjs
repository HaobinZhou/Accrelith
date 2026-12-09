// Table interactions use the rendered rows. The source order also identifies quoted passages.
const originalRows = new WeakMap();
const collator = new Intl.Collator("zh-CN", {numeric:true, sensitivity:"base"});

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

function enableTable(table, setIcon) {
    const header = table.tHead?.rows[0];
    if (!header?.cells.length || !table.tBodies.length || originalRows.has(table.tBodies[0])) return;
    const labels = [...header.cells].map((cell, i) => cellText(cell) || "第 " + (i + 1) + " 列");
    const groups = [], all = [];
    for (const body of table.tBodies) {
        const rows = [...body.rows];
        originalRows.set(body, rows);
        let group = {body, rows:[]};
        groups.push(group);
        for (const row of rows) {
            const cells = [...row.cells], values = cells.map(cellText);
            const bold = cells[0]?.querySelector("strong,b");
            const isHeading = labels.length > 1 && values[0] && values.slice(1).every(v => !v) &&
                (cells[0].colSpan === labels.length || (bold && cellText(bold) === values[0]));
            if (isHeading) {
                group = {body, heading:row, rows:[]};
                groups.push(group);
            } else {
                const entry = {row, values};
                group.rows.push(entry);
                all.push(entry);
            }
        }
    }

    const status = table.ownerDocument.createElement("div");
    status.className = "council-table-tools council-table-status";
    status.hidden = true;
    table.after(status);
    const count = status.createSpan({attr:{"aria-live":"polite"}});
    const reset = status.createEl("button", {text:"重置本表", attr:{type:"button"}});
    const popup = table.ownerDocument.createElement("div");
    popup.className = "council-table-tools council-column-menu";
    popup.setAttribute("popover", "auto");
    popup.setAttribute("role", "dialog");
    status.after(popup);
    const filters = new Map(), triggers = [];
    let sort = null, active = -1, visible = all.length;

    function update(reorder = false) {
        visible = 0;
        for (const group of groups) {
            let matches = 0;
            for (const {row, values} of group.rows) {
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
                const ordered = sort ? group.rows.slice().sort((a, b) =>
                    compare(a.values[sort.i] || "", b.values[sort.i] || "", sort.direction)) : group.rows;
                if (group.heading) group.body.append(group.heading);
                for (const {row} of ordered) group.body.append(row);
            }
        }
        for (const [i, trigger] of triggers.entries()) {
            const direction = sort?.i === i ? sort.direction : 0;
            const filtered = filters.has(i);
            trigger.classList.toggle("is-active", !!direction || filtered);
            setIcon(trigger, direction ? (direction > 0 ? "arrow-up" : "arrow-down") : "list-filter");
            const title = labels[i] + " · 筛选与排序" +
                (filtered ? " · 已筛选" : "") + (direction ? (direction > 0 ? " · 升序" : " · 降序") : "");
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
        if (active === i && popup.matches(":popover-open")) { popup.hidePopover(); return; }
        active = i;
        popup.empty();
        popup.setAttribute("aria-label", labels[i] + "的筛选与排序");
        popup.createEl("strong", {text:labels[i]});
        const sorts = popup.createDiv({cls:"council-column-sorts"});
        for (const [direction, label] of [[1, "升序"], [-1, "降序"], [0, "原顺序"]]) {
            const action = sorts.createEl("button", {text:label, attr:{type:"button",
                "aria-pressed":String(direction ? sort?.i === i && direction === sort.direction : !sort)}});
            action.onclick = () => {
                sort = direction ? {i, direction} : null;
                update(true);
                popup.hidePopover();
                triggers[i].focus({preventScroll:true});
            };
        }
        const current = filters.get(i);
        const search = popup.createEl("input", {attr:{type:"search", placeholder:"输入关键词",
            "aria-label":"按本列关键词筛选"}});
        search.value = current?.text || "";
        const exact = popup.createEl("select", {attr:{"aria-label":"按本列值筛选"}});
        exact.createEl("option", {text:"全部值", attr:{value:"all"}});
        const values = [...new Set(all.map(r => r.values[i] || ""))].sort(collator.compare);
        for (const [index, value] of values.entries()) {
            const option = exact.createEl("option", {text:value || "（空白）", attr:{value:String(index)}});
            option.selected = current?.exact === value;
        }
        function filter() {
            const value = exact.value === "all" ? null : values[Number(exact.value)];
            const query = search.value.trim().toLocaleLowerCase();
            if (value === null && !query) filters.delete(i);
            else filters.set(i, {exact:value, query, text:search.value});
            update();
        }
        search.oninput = exact.onchange = filter;
        const footer = popup.createDiv({cls:"council-column-footer"});
        footer.createSpan({cls:"council-column-count", text:count.textContent, attr:{"aria-live":"polite"}});
        const clear = footer.createEl("button", {text:"清除此列筛选", attr:{type:"button"}});
        clear.onclick = () => { search.value = ""; exact.value = "all"; filter(); };
        if (!popup.matches(":popover-open")) popup.showPopover();
        triggers[i].setAttribute("aria-expanded", "true");
        const rect = triggers[i].getBoundingClientRect(), win = table.ownerDocument.defaultView;
        popup.style.left = Math.max(8, Math.min(rect.left, win.innerWidth - popup.offsetWidth - 8)) + "px";
        popup.style.top = (rect.bottom + 4 + popup.offsetHeight <= win.innerHeight - 8
            ? rect.bottom + 4 : Math.max(8, rect.top - popup.offsetHeight - 4)) + "px";
        search.focus({preventScroll:true});
    }

    for (const [i, cell] of [...header.cells].entries()) {
        const trigger = cell.createEl("button", {cls:"council-column-trigger", attr:{
            type:"button", "aria-haspopup":"dialog", "aria-expanded":"false"}});
        trigger.onclick = e => { e.stopPropagation(); open(i); };
        triggers.push(trigger);
    }
    popup.ontoggle = () => {
        for (const [i, trigger] of triggers.entries())
            trigger.setAttribute("aria-expanded", String(i === active && popup.matches(":popover-open")));
    };
    reset.onclick = () => { filters.clear(); sort = null; update(true); popup.hidePopover(); };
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
        for (const trigger of triggers) { trigger.parentElement?.removeAttribute("aria-sort"); trigger.remove(); }
        popup.remove();
        status.remove();
    };
}

function enableTables(root, setIcon) {
    const tables = root.matches("table") ? [root] : root.querySelectorAll("table");
    const cleanups = [...tables].map(t => enableTable(t, setIcon)).filter(Boolean);
    if (cleanups.length) return () => { for (const cleanup of cleanups) cleanup(); };
}

module.exports = {enableTables, originalRows};
