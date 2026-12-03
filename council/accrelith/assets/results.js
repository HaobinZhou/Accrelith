(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const api = "/api/projects/" + document.body.dataset.project + "/results";
  let csrf, reviewed, generation = 0;
  let plan, planGeneration = 0;
  function add(parent, tag, value) {
    const node = document.createElement(tag);
    node.textContent = value;
    parent.append(node);
    return node;
  }
  function fileWithSources(list, path, record) {
    const item = add(list, "li", path);
    for (const [series, source] of Object.entries(record.fit_sources?.[path] || {})) {
      add(item, "p", series + " · 取数 " + source.run + " / " + source.fit + " · " + source.file);
    }
    return item;
  }
  async function request(url, options = {}) {
    const response = await fetch(url, {credentials:"same-origin", cache:"no-store", ...options});
    if (response.status === 401) { location.reload(); throw Error("请重新登录"); }
    const data = await response.json();
    if (!response.ok) throw Error(data.error || "读取失败");
    return data;
  }
  function reset() {
    generation++;
    reviewed = null;
    byId("candidate").hidden = true;
    byId("confirm").hidden = true;
    byId("status").textContent = "";
  }
  async function load() {
    const data = await request(api);
    csrf = data.csrf;
    byId("plans").hidden = !data.scopes.length;
    byId("scope").replaceChildren();
    data.scopes.forEach(scope => byId("scope").add(new Option(scope === "main" ? "主研究方案" : scope, scope)));
    byId("protocol").textContent = data.protocol ? "当前研究方案 · " + data.protocol.edition : "研究方案等待确认";
    const current = byId("current");
    current.replaceChildren();
    if (!Object.keys(data.current).length) add(current, "p", "尚未采纳正式结果");
    for (const [purpose, value] of Object.entries(data.current)) {
      const item = add(current, "article", "");
      add(item, "strong", purpose + " · " + value.run);
      add(item, "p", value.state === "adopted" ? "已采纳" : "待复核 · " + value.reason);
      const list = add(item, "ul", "");
      value.files.forEach(path => fileWithSources(list, path, value));
    }
    const select = byId("run");
    select.replaceChildren();
    for (const run of data.runs.filter(r => r.scope === "main" && r.status === "complete")) {
      select.add(new Option(run.id + " · Protocol " + run.protocol.edition, run.id));
    }
    byId("preview").disabled = !select.options.length;
  }
  function resetPlan() {
    planGeneration++; plan = null;
    byId("manuscript").replaceChildren(); byId("approve-plan").hidden = true;
  }
  byId("scope").addEventListener("change", resetPlan);
  byId("read-plan").addEventListener("click", async () => {
    resetPlan(); const version = planGeneration;
    try {
      const data = await request(api + "/protocol?" + new URLSearchParams({scope:byId("scope").value}));
      if (version !== planGeneration) return;
      for (const [label, item] of [["生效版", data.effective], ["候选版", data.candidate]]) {
        if (!item) continue;
        const panel = add(byId("manuscript"), "details", ""); panel.open = label === "候选版" || !data.candidate;
        add(panel, "summary", label + " · " + item.edition); add(panel, "pre", item.text);
      }
      plan = data.candidate; byId("approve-plan").hidden = !plan;
    } catch (error) { byId("status").textContent = error.message; }
  });
  byId("approve-plan").addEventListener("click", async () => {
    if (!plan) return;
    const reviewedPlan = plan; byId("approve-plan").disabled = true;
    try {
      await request("/api/projects/" + document.body.dataset.project + "/questions/" + plan.question_id + "/change", {
        method:"POST", headers:{"Content-Type":"application/json","X-Freeze-CSRF":csrf},
        body:JSON.stringify({operation:"definition_approve", value:plan.token, expected_revision:plan.revision,
          request_id:"web-protocol-" + plan.question_id + "-" + plan.revision + "-" + plan.token.slice(0,30)})});
      resetPlan(); await load(); byId("status").textContent = "已采用方案 " + reviewedPlan.edition;
    } catch (error) { resetPlan(); byId("status").textContent = error.message; }
    finally { byId("approve-plan").disabled = false; }
  });
  byId("review-form").addEventListener("input", reset);
  byId("review-form").addEventListener("submit", async event => {
    event.preventDefault(); reset();
    const version = generation;
    try {
      const query = new URLSearchParams({run:byId("run").value, purpose:byId("purpose").value});
      byId("files").value.split(/\r?\n/).map(p => p.trim()).filter(Boolean).forEach(p => query.append("output", p));
      const view = await request(api + "/review?" + query);
      if (generation !== version) return;
      const panel = byId("candidate");
      panel.replaceChildren(); panel.hidden = false;
      add(panel, "h3", view.candidate.purpose + " · " + view.candidate.run);
      add(panel, "p", view.previous ? "当前采用 " + view.previous.run : "首次采纳");
      if (view.previous) {
        const removed = view.previous.files.filter(path => !view.candidate.files.includes(path));
        if (removed.length) add(panel, "p", "本次采纳后将移出该用途的文件 · " + removed.join("、"));
      }
      add(panel, "p", "方案 " + view.protocol.edition + " · " + view.directory);
      if (view.note) add(panel, "p", view.note);
      const list = add(panel, "ul", "");
      view.candidate.files.forEach(path => {
        const item = fileWithSources(list, path, view);
        if (!view.fit_sources[path]) {
          const fits = view.output_fits[path] || (Object.keys(view.fits).length === 1 ? Object.keys(view.fits) : []);
          if (fits.length) add(item, "p", "运行登记的 Fit · " + fits.join("、"));
        }
      });
      for (const file of view.comparison) {
        const details = add(panel, "details", "");
        const unchanged = file.previous && file.previous.sha256 === file.candidate.sha256;
        add(details, "summary", file.path + (unchanged ? " · 与现版一致" : " · 查看核对信息"));
        for (const [title, item] of [["候选", file.candidate], ["现版", file.previous]]) {
          if (!item) continue;
          add(details, "strong", title);
          if (item.text !== undefined) add(details, "pre", item.text + (item.truncated ? "\n（仅显示开头）" : ""));
          else if (item.figure_run) {
            const img = document.createElement("img");
            img.alt = title + " · " + file.path;
            img.loading = "lazy";
            img.src = api + "/figure?" + new URLSearchParams({run:item.figure_run, path:file.path, sha256:item.sha256});
            img.addEventListener("error", () => img.replaceWith(document.createTextNode("无法预览图形，请核对运行目录中的原文件。")));
            details.append(img);
          }
          else add(details, "p", item.bytes + " bytes · SHA-256 " + item.sha256);
        }
      }
      const labels = {passed:"通过", failed:"失败", inconclusive:"未能判定"};
      view.validation.filter(v => !v.targets?.length || v.targets.some(p => view.candidate.files.includes(p)))
        .forEach(v => add(panel, "p", [v.name, labels[v.status], (v.targets || []).join("、") || "整次运行", v.evidence].join(" · ")));
      view.issues.forEach(issue => add(panel, "p", issue));
      reviewed = view; byId("confirm").hidden = view.issues.length > 0;
      byId("confirm").textContent = view.previous ? "确认替换当前正式结果" : "确认首次采纳";
    } catch (error) { if (generation === version) byId("status").textContent = error.message; }
  });
  byId("confirm").addEventListener("click", async () => {
    if (!reviewed) return;
    const {candidate, token} = reviewed;
    byId("confirm").disabled = true;
    try {
      await request(api + "/adopt", {method:"POST", headers:{"Content-Type":"application/json","X-Freeze-CSRF":csrf},
        body:JSON.stringify({purpose:candidate.purpose, run:candidate.run, files:candidate.files, token})});
      reset(); await load();
      byId("status").textContent = candidate.purpose + " 已采用 " + candidate.run;
    } catch (error) { reset(); byId("status").textContent = error.message; }
    finally { byId("confirm").disabled = false; }
  });
  load().catch(error => { byId("status").textContent = error.message; });
})();
