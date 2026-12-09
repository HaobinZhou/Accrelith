# Accrelith 1.1.0

ChatGPT can now read Standards and published study Protocols directly from the Obsidian vault bound to Accrelith. Ask it to find a Standard by title and quote its effective wording, or open a study Protocol and report its edition and research question. [Agent-led installation](../README.md#get-started) · [MCP setup](../mcp/README.md)

**Existing MCP users need to reconnect.** This release replaces the governance and discussion tools with four read-only vault tools: `list_files`, `search`, `read_file` and `fetch`. Update and restart the MCP at its existing address. In ChatGPT, reconnect the account, approve `obsidian:read`, then refresh the plugin's tools.

- **Obsidian Sync.** The plugin ships its runtime helpers in the bundled `main.js`. Update the plugin on the first desktop and enable syncing of installed and active community plugins on both devices.
- **Protocol review.** Comments and replies refer to a particular passage and edition. Agents can reply to the selected comment thread. Reading views support sorting and filtering tables.
- **Project migration.** Researchers can preview and explicitly apply a migration from an OppenCouncil v5 research project to Accrelith's Protocol and Results workflow while retaining its history. [Migration guide](../docs/migration.md)

For a complete installation, download `Accrelith-1.1.0.zip` or clone tag `v1.1.0`. The wheel and source distribution package the Python workbench. Verify downloaded packages against `SHA256SUMS`.
