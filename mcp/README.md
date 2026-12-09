# Accrelith MCP

[Simplified Chinese](README.zh-CN.md)

Connect ChatGPT to the Obsidian vault bound to your Accrelith installation. The four tools read visible notes and attachments, including Standards and published Protocols. Changes made in Obsidian become available to the next request once they reach the host computer.

## Prepare the host

Follow the repository's agent-led installation instructions to bind your vault. Add `--with-mcp` to the installer command, keeping your original skill directory. If the skills are already installed, run `python scripts/install.py --with-mcp --no-skills --python 3.12` from the repository root. [Installation guide](../README.md#get-started)

From `mcp/`, run `uv run python run.py vault`. Check that it reports the intended vault name and folders. The default binding is the installation's `Standards/vault.local.json`. To use a different installation's binding, set `OPPEN_VAULT_BINDING` in the MCP configuration to the absolute path of that binding file.

### HTTPS with OAuth

1. In `mcp/`, copy `.env.http.example` to `.env`. Set `OPPEN_PUBLIC_URL` to your HTTPS origin, for example `https://projects.example.com`.
2. Run `uv run python run.py setup` and `uv run python run.py serve`. Configure your HTTPS reverse proxy to forward the whole origin to `127.0.0.1:8766`. OAuth discovery, login and token exchange use paths on that origin alongside `/mcp`.
3. In ChatGPT, connect to your origin followed by `/mcp` and select OAuth. On your server's consent page, enter the host's access phrase from `.runtime/owner-access.txt` and approve `obsidian:read`. ChatGPT obtains its own access token.

**Existing project connections.** Update and restart the running service at its existing address. Reconnect the account in ChatGPT, approve the vault read permission, then select **Refresh tools** in the plugin settings. This release replaces the project registry, governance and discussion tools with the four vault tools below.

On macOS, `uv run python service.py install` configures the service to start at login. Use `service.py start`, `status`, `restart` or `stop` with the same interpreter to manage the service. On Linux and Windows, keep the server running with your usual process manager.

### Secure MCP Tunnel

Use this option when your workspace has a Tunnel ID and a runtime key. Download the tunnel client for your platform. [OpenAI setup guide](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) · [Tunnel client releases](https://github.com/openai/tunnel-client/releases/latest)

In `mcp/`, copy `.env.example` to `.env`. Set `OPPEN_TUNNEL_ID` and `CONTROL_PLANE_API_KEY`. If the tunnel client is outside your PATH, set `OPPEN_TUNNEL_CLIENT` to its executable. Run the following commands in order, then select that tunnel when connecting the app in ChatGPT.

```sh
uv run python run.py setup
uv run python run.py tunnel init
uv run python run.py tunnel doctor
uv run python run.py tunnel run
```

Keep the tunnel and host running while using the connection. Local stdio and the HTTPS connection have been tested. Live ChatGPT verification used HTTPS with OAuth.

## Verify the connection

| Tool | How to use it |
| --- | --- |
| `list_files` | Browse the vault root or a vault-relative folder. Follow `next_offset` for additional entries. |
| `search` | Search paths and text, optionally within a `folder`. Results include an ID, excerpt and Obsidian link. |
| `read_file` | Read a vault-relative path. Text is returned as UTF-8 and binary attachments as base64. |
| `fetch` | Open a search result by ID. For long files, continue at `metadata.next_offset` until it is null. |

To check Standards, ask ChatGPT to search for a known title under `Standards/`, open the note and quote a clause from the effective version. To check a Protocol, publish a review copy to Obsidian, browse `Protocols/`, and ask for its edition and research question. A note may be a draft or an earlier edition. Its contents and confirmation records identify its status.

Access covers the visible contents of the bound vault. Hidden directories, symbolic links, hard links and paths excluded by `OPPEN_EXCLUDE_ROOTS` are skipped. Each read returns up to 256 KiB. A Bases file contains the view definition; open its member notes to read their text.
