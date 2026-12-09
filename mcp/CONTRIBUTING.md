# Contributing

Please use an issue or pull request for a concrete bug or change. Include the
operating system, Python version, transport, expected behavior and a minimal
reproduction using synthetic files. Never include a real `.env`, owner password,
OAuth database, project data or runtime key.

Keep vault binding, file access and OAuth behavior consistent across transports. Exercise changes using a temporary vault with synthetic notes and attachments. [MCP behavior](README.md)

## Local checks

```sh
uv sync --locked --dev
uv run ruff check .
uv run pytest -q
```

Run these commands from the `mcp/` component directory. Tests use temporary projects and temporary OAuth
credentials. Test configuration must not inherit a deployment's `OPPEN_*` values.
Windows tests need a local filesystem supporting file IDs, hard links and ACLs;
symlink tests may require Developer Mode or permission to create symlinks.
Platform-specific tests skip with an explicit reason when unavailable. A skip
is not evidence of platform verification. The workflow declares
[CI on all three platforms](../.github/workflows/checks.yml)
with Python 3.12 and 3.13. The Accrelith integration has been tested locally
on macOS. Actual ChatGPT HTTP connection and day-to-day use have
only been verified on macOS; Windows/Linux account connections and a real Secure
MCP Tunnel connection still need testing.

Freeze adapter tests use the installed `accrelith.store` package from the
adjacent `council/` component in the same product checkout, matching the editable
dependency in `pyproject.toml`. Missing dependencies
fail installation rather than silently skipping Freeze integration tests.

## Optional browser regression

Install Node.js and Playwright outside this repository or into an ignored local
directory. For example, run `npm install --prefix .runtime/browser playwright`
then `npx --prefix .runtime/browser playwright install chromium`.

On macOS/Linux:

```sh
OPPENPROJECT_PLAYWRIGHT="$PWD/.runtime/browser/node_modules/playwright" uv run pytest tests/test_browser.py -q
```

On Windows PowerShell:

```powershell
$env:OPPENPROJECT_PLAYWRIGHT = "$PWD/.runtime/browser/node_modules/playwright"
uv run pytest tests/test_browser.py -q
```

The browser test starts two temporary loopback servers and runs the registered
HTTP protocol verifier. It does not contact ChatGPT or use a deployed owner's
password. Set `OPPENPROJECT_CHROMIUM` to an existing Chromium executable when
using a separately installed Playwright runtime. The real Secure MCP Tunnel account connection needs an independently
authorized workspace and runtime key; local stdio tests cannot verify it.

## Release review

Verify the lockfile, README platform status, and ignored local state before
publishing. Git owns release history; do not copy old
outputs into dated folders. Keep the existing `v0.1.0` freeze intact. Public
identity is Accrelith MCP; the internal `oppenproject` module and existing
macOS service label remain stable for compatibility.
