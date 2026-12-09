<p align="center"><img src="council/accrelith/assets/logo.png" width="88" height="88" alt="Accrelith strata mark"></p>
<h1 align="center">Accrelith</h1>
<p align="center"><strong>Start the next study with what this one taught you.</strong></p>
<p align="center"><a href="README.zh-CN.md">Simplified Chinese</a> · <a href="#get-started">Get started</a> · <a href="skills/accrelith/references/results.md">Formal results</a></p>

Accrelith is an open-source toolkit for researchers working with Codex. Codex looks up the literature, runs analyses and checks calculations. You confirm the research plan and select the formal results. The project keeps the decisions, results and methods that the next study can use.

## Get started

**Obsidian Desktop is required for Accrelith.** Your agent works in the project folder. You use Obsidian to review proposed Standards, decide which versions take effect, and comment on research Protocols. One vault can hold reviews for several projects.

1. Install Obsidian Desktop. Open a vault you already use, or create one named `Accrelith`. A vault is a folder on your computer. Open it once and copy its full folder path for the agent. [Download Obsidian](https://obsidian.md/download) · [Create or open a vault](https://help.obsidian.md/vault)
2. Open a local coding agent such as Codex that can run terminal commands and write files on your computer. Replace `VAULT_PATH` below with the path you copied, then paste the request into the agent.

   ```text
   Install Accrelith from https://github.com/HaobinZhou/Accrelith on this computer.
   My Obsidian vault is "VAULT_PATH". Use this computer to review and confirm Standards.
   Install Git and uv if needed, clone the repository into a permanent folder (or use my existing checkout),
   and install the runtime and Codex skill. Bind my vault, install the bundled Obsidian plugin,
   and start the local review service. Verify that the service is running and that you can
   retrieve the full text of STANDARD-WRITING. Find the Standards overview in the vault
   and give me an Obsidian link that opens it.
   ```

3. Reopen the vault. Under **Settings → Community plugins**, turn on community plugins and search **Installed plugins** for `Accrelith`, then enable the match. Under **Settings → Core plugins**, enable **Bases** if needed. Open the overview link from your agent. You can return to the overview using the table icon in the left ribbon. A new vault may have an empty overview. [Obsidian plugin settings](https://help.obsidian.md/community-plugins)

<details>
<summary>Installation commands for the agent</summary>

From the repository root, run these commands in order. Replace each `VAULT_PATH` with the same absolute path. The installer links the skills to this checkout, so keep it in place.

```sh
uv run --python 3.12 scripts/install.py --python 3.12 --skill-dir "~/.agents/skills"
uv run --project council --no-sync accrelith-project standards migrate-vault "VAULT_PATH" --review-host
uv run --project council --no-sync python scripts/install_obsidian_standards.py "VAULT_PATH"
uv run --project council --no-sync accrelith --directory . start
uv run --project council --no-sync accrelith --directory . status
uv run --project council --no-sync accrelith-project standards search STANDARD-WRITING
```

The status command should return `"running": true`. The search should return the title and full text of the [writing Standard](council/accrelith/public_standards/STANDARD-WRITING.md). The vault overview lists local proposals and their review state. If the vault is synced across computers, use `--review-host` on the one that will process confirmations.

On Windows, skill installation requires permission to create directory symlinks. The desktop plugin locates the checkout through `ACCRELITH_DIRECTORY` or the default `~/.codex/skills/accrelith` link. When using the `~/.agents/skills` location above on Windows, set `ACCRELITH_DIRECTORY` to the absolute checkout path in the Obsidian user's environment and restart the app.

</details>

### Read Standards and Protocols in ChatGPT

The optional MCP connection gives ChatGPT read-only access to the visible notes and attachments in the bound vault. To set it up, ask your local agent to install the MCP component, check the vault binding, and connect ChatGPT using HTTPS with OAuth or a Secure MCP Tunnel. [MCP setup](mcp/README.md)

- **Read a Standard.** Ask ChatGPT to search `Standards/` for a rule by title, open its full text, and check the effective version against the confirmation record.
- **Read a Protocol.** Publish the study Protocol to Obsidian first. Ask ChatGPT to open the study's note under `Protocols/`, report the edition and review status printed in the note, and quote its research question. For long notes the connection can read successive pages to the end.

If you already use the `project` HTTPS connection, keep its address. After updating and restarting the MCP service, reconnect the account in ChatGPT, approve `obsidian:read`, then select **Refresh tools** in the plugin settings. The updated tool list contains `list_files`, `search`, `read_file` and `fetch`.

### Use the same vault on a second computer

On both desktops, open **Settings → Sync → Vault configuration sync** and enable syncing for both installed community plugins and the active community plugin list. Let the first computer finish uploading, wait for the second to download, then restart Obsidian on the second computer. If you installed an earlier version of Accrelith, update the checkout and rerun the plugin installer on the first computer so Sync receives the bundled plugin. The computer that processes Standard confirmations also needs a local Accrelith installation bound to the vault as the review host. [Obsidian Sync settings](https://help.obsidian.md/sync/settings)

### Try a review in Obsidian

Start a new Codex chat in your research project and say **“Use `$accrelith` to manage this project.”** The plugin currently displays its controls in Chinese. The steps below identify them by icon or position.

- **Review a Standard.** “Draft a Standard for this project that asks me to check the units on figure axes before submission. Write the proposal in English and give me its Obsidian link.” Open the proposal and use the checklist icon in the note toolbar to review the changes. To edit the wording, use the sliders icon, change the text and press the highlighted save button. When you agree with the proposed version, press the highlighted confirmation button beneath the changes. Ask the agent which Standard now applies to figures in this project.
- **Review a Protocol.** “Publish the current study Protocol to my Obsidian vault for comments and give me the link.” Follow the link to the published copy under `Protocols/`. Select the passage you want to discuss, then click the first button next to the edition label above the text. Enter your comment and press the highlighted save button. The comment records the passage and the edition you read. Ask the agent to review your comments, revise the Protocol in the project, and bring the new edition back for confirmation.

## Select a formal result in conversation

Imagine a germination study. Codex has prepared a candidate figure, and you want to check its denominator.

> **You** Did you count the seeds that never germinated?<br>
> **Codex** Yes. Of the 120 seeds sown, 84 germinated. The 70% in the figure comes from those counts in this run.<br>
> **You** Make this the final result.

Accrelith updates the formal results index and keeps the previous selection and the checks for this run. When you write the report, you can trace the figure to its research plan, analysis code and original estimate.

## What a study leaves behind

| | What you can find in the project |
| --- | --- |
| **Protocol** | The study design and definitions you confirmed, with the literature behind key choices. |
| **Results** | Estimates, figures, diagnostics and checks from a run, alongside the version you selected. |
| **Standards** | Working methods and tested checks you can use again. |
| **Memory** | Lessons worth keeping, approaches you set aside and the reasoning behind important decisions. |

Accrelith 1.1.0 creates projects with the `accrelith:v1` marker. Existing OppenCouncil v5 projects keep `oppencouncil:v5` and their original plans, decisions and results. Researchers can explicitly migrate an individual v5 study to the native Protocol/Results workflow. [Upgrade guide](docs/migration.md)

## The name

*Accretion* is how celestial bodies grow by gathering matter. *Lithos* is Greek for stone. The name reflects how individual pieces of work accumulate into a research practice. *Intelligence through accumulation.*

[Workbench](council/README.md) · [MCP setup](mcp/README.md) · [Codex skill](skills/accrelith/SKILL.md) · [MIT license](LICENSE)
