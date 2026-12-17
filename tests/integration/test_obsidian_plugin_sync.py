"""Start the installed plugin using only the files Obsidian Sync sends to a second desktop."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = Path(".obsidian/plugins/council-standards")
SYNCED_FILES = ("manifest.json", "main.js", "styles.css")


def test_plugin_starts_after_sync(tmp_path):
    source_vault = tmp_path / "First vault"
    (source_vault / ".obsidian").mkdir(parents=True)
    checkout = tmp_path / "checkout"
    scripts = checkout / "scripts"
    scripts.mkdir(parents=True)
    install = scripts / "install_obsidian_standards.py"
    shutil.copy2(ROOT / "scripts" / install.name, install)
    assets = checkout / "obsidian/council-standards"
    assets.mkdir(parents=True)
    for file in (ROOT / "obsidian/council-standards").iterdir():
        if file.is_file():
            shutil.copy2(file, assets / file.name)
    config = checkout / "Standards/vault.local.json"
    config.parent.mkdir()
    config.write_text(json.dumps({"vault": str(source_vault)}))
    subprocess.run([sys.executable, str(install), str(source_vault)], check=True)
    assert {p.name for p in (source_vault / PLUGIN).iterdir()} == set(SYNCED_FILES)

    target_vault = tmp_path / "Second vault"
    target = target_vault / PLUGIN
    target.mkdir(parents=True)
    for filename in SYNCED_FILES:
        shutil.copy2(source_vault / PLUGIN / filename, target / filename)

    # Supply the host API; every relative dependency must come from the synced plugin itself.
    api = target_vault / "node_modules/obsidian"
    api.mkdir(parents=True)
    (api / "index.js").write_text("""
        module.exports = new Proxy({
            FileView: class { constructor(leaf) { this.app = leaf.app; } },
            Scope: class { register(modifiers, key) { this.binding = [modifiers, key]; } }
        }, {get(api, key) { return api[key] || class {}; }});
    """)
    subprocess.run(["node", "-e", """
        const assert = require("node:assert/strict");
        const pluginDir = ".obsidian/plugins/council-standards";
        const Plugin = require("./" + pluginDir + "/main.js");
        const plugin = new Plugin();
        let makeView;
        plugin.registerView = (_, create) => { makeView = create; };
        const methods = ["registerMarkdownPostProcessor", "addRibbonIcon", "addCommand", "registerEvent"];
        for (const method of methods) {
            plugin[method] = () => {};
        }
        plugin.manifest = {dir: pluginDir};
        plugin.app = {
            vault: {adapter: {getBasePath: () => process.cwd()}},
            workspace: {on() {}, onLayoutReady() {}},
            metadataCache: {on() {}}
        };
        plugin.onload();
        const view = makeView({app:plugin.app});
        assert.deepEqual(view.scope.binding, [["Mod"], "f"]);
        assert.equal(view.historyTools.headingName("2. Follow-up"), "follow-up");
        assert.equal(typeof view.annotationTools.ProtocolAnnotations, "function");
        assert.equal(typeof view.tableTools.enableTables, "function");
        plugin.onunload();
    """], cwd=target_vault, check=True)
