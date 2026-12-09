# Security

Accrelith MCP reads the visible files of the bound Obsidian vault, including drafts and attachments. The vault binding and any excluded directories are controlled locally. The HTTP transport requires owner consent for `obsidian:read`. The stdio transport uses the local account or its configured tunnel. The server exposes four read-only tools. [Access and authentication](README.md)

For a suspected authorization bypass or unintended file disclosure, use the
repository's private vulnerability reporting feature if enabled. If no private
reporting channel is available, open an issue requesting a private channel
without posting exploit details, private documents or credentials. There is no
guaranteed response-time commitment.

Use synthetic fixtures for a report. Include the affected commit, OS, transport
and the smallest reproduction. Do not attach `.env`, `config.local.json`, `projects.local.json`,
`.runtime`, tunnel profiles with secrets, or live OAuth messages. If a deployed
credential is exposed, revoke it locally and rotate the appropriate credential
through its owner (this server's OAuth or OpenAI's Tunnel runtime key).

CI exercises native filesystem, authorization and protocol behavior on Windows,
macOS and Linux. Actual ChatGPT account connection has only been tested on macOS.
Reports about native path, ACL, process or account integration behavior are welcome.
