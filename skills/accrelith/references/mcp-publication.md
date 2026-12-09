# Verify material visible through MCP

The MCP connection reads the bound Obsidian vault. When asked whether a note is available remotely, find its vault-relative path, search for its title with the connected `project` tool, and fetch the returned ID. Compare the edition and contents with the intended note. Share its Obsidian link when reporting the result.

On the host, run `uv run python run.py vault` from the MCP component directory to inspect the binding. If ChatGPT still shows the old project tools, refresh the existing connection and authorize `obsidian:read`. The four tools are `list_files`, `search`, `read_file` and `fetch`.

A successful local read verifies the host's vault. A successful read through the external connection verifies delivery to that client. Publishing a new note to the vault requires the researcher's authorization. Project registration and installing a skill do not publish documents.
