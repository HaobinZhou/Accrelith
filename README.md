<p align="center"><img src="council/accrelith/assets/logo.png" width="88" height="88" alt="Accrelith strata mark"></p>
<h1 align="center">Accrelith</h1>
<p align="center"><strong>Start the next study with what this one taught you.</strong></p>
<p align="center"><a href="README.zh-CN.md">Simplified Chinese</a> · <a href="#get-started">Get started</a> · <a href="skills/accrelith/references/results.md">Formal results</a></p>

Accrelith is an open-source toolkit for researchers working with Codex. Codex looks up the literature, runs analyses and checks calculations. You confirm the research plan and select the formal results. The project keeps the decisions, results and methods that the next study can use.

## Get started

**1. Install Obsidian Desktop.** It is required for reviewing Standards and study Protocols in Accrelith. [Download Obsidian](https://obsidian.md/download)

**2. Paste this request into Codex on this computer.** You can send it as written.

```text
Install Accrelith on this computer from https://github.com/HaobinZhou/Accrelith
Set up the dependencies, the local workbench and the Codex skill.
Use my existing Accrelith vault if it is already bound. For a first installation,
create a vault named “Accrelith Vault” in my Documents folder and open it in Obsidian.
Bind the vault, enable Bases, and install and enable the bundled Accrelith plugin.
Start the local review service and verify that it is running. Read STANDARD-WRITING
with the installed skill, open the Standards overview in Obsidian, and give me its link.
```

If you want to use an existing Obsidian vault on a first install, add its name to the request. When Codex finishes, the Standards overview should be open. It can be empty until you propose your first Standard.

### Try a review in Obsidian

Start a new Codex chat in your research project and say **“Use `$accrelith` to manage this project.”** The plugin currently displays its controls in Chinese. The steps below identify them by icon or position.

- **Review a Standard.** “Draft a Standard for this project that asks me to check the units on figure axes before submission. Write the proposal in English and give me its Obsidian link.” Open the proposal and use the checklist icon in the note toolbar to review the changes. To edit the wording, use the sliders icon, change the text and press the highlighted save button. When you agree with the proposed version, press the highlighted confirmation button beneath the changes. Ask the agent which Standard now applies to figures in this project.
- **Review a Protocol.** “Publish the current study Protocol to my Obsidian vault for comments and give me the link.” Follow the link to the published copy under `Protocols/`. Select the passage you want to discuss, then click the first button next to the edition label above the text. Enter your comment and press the highlighted save button. The comment records the passage and the edition you read. Ask the agent to review your comments, revise the Protocol in the project, and bring the new edition back for confirmation.

### Read Standards and Protocols in ChatGPT

The optional MCP connection gives ChatGPT read-only access to the visible notes and attachments in the bound vault. To set it up, ask your local agent to install the MCP component, check the vault binding, and connect ChatGPT using HTTPS with OAuth or a Secure MCP Tunnel. [MCP setup](mcp/README.md)

- **Read a Standard.** Ask ChatGPT to search `Standards/` for a rule by title, open its full text, and check the effective version against the confirmation record.
- **Read a Protocol.** Publish the study Protocol to Obsidian first. Ask ChatGPT to open the study's note under `Protocols/`, report the edition and review status printed in the note, and quote its research question. For long notes the connection can read successive pages to the end.

If you already use the `project` HTTPS connection, keep its address. After updating and restarting the MCP service, reconnect the account in ChatGPT, approve `obsidian:read`, then select **Refresh tools** in the plugin settings. The updated tool list contains `list_files`, `search`, `read_file` and `fetch`.

### Use the same vault on a second computer

If you already use Obsidian Sync, install Obsidian Desktop on the second computer. Ask Codex on each computer to open the same synced vault and enable sync for both installed community plugins and the active plugin list. Have Codex verify the upload on the first computer and the download on the second, then reopen the second vault and check that the Accrelith overview opens. For an older installation, have Codex update the plugin on the first computer before syncing. Keep the existing review host for Standard confirmations. [Obsidian Sync settings](https://help.obsidian.md/sync/settings)

<details>
<summary>Installation reference for Codex</summary>

Install Git and uv if needed. Keep the checkout in a permanent folder outside the vault. Reuse the existing skill location on an upgrade. On first install, create or open the chosen vault in Obsidian so its settings folder exists before binding. Run the following commands from the checkout using the vault's absolute path.

```sh
uv run --python 3.12 scripts/install.py --python 3.12 --skill-dir "~/.agents/skills"
uv run --project council --no-sync accrelith-project standards migrate-vault "VAULT_PATH" --review-host
uv run --project council --no-sync python scripts/install_obsidian_standards.py "VAULT_PATH"
uv run --project council --no-sync accrelith --directory . start
uv run --project council --no-sync accrelith --directory . status
uv run --project council --no-sync accrelith-project standards refresh-reviews
uv run --project council --no-sync accrelith-project standards search STANDARD-WRITING
```

The plugin installer copies the files into the bound vault. In that vault, turn on community plugins, enable `council-standards` and the core `bases` plugin, then run the Accrelith overview command (`council-standards:overview`). Codex can use Obsidian's desktop controls or its CLI when available. Check that the overview actually opens, the service reports `"running": true`, and the Standard search returns the full requirement. [Obsidian CLI](https://help.obsidian.md/cli)

Use `--review-host` on the computer that processes confirmations. On Windows, the skill installer needs permission to create directory symlinks. If the skill is under `~/.agents/skills`, set the user's `ACCRELITH_DIRECTORY` to the checkout path and restart Obsidian so the plugin can find the runtime.

</details>

## Select a formal result in conversation

A fictional community clinic wants to know what proportion of adults with type 2 diabetes seen from October through December had a flu vaccination documented for that season. Codex prepares a figure from the sample records.

> **You** Did you count patients or visits? What happened to people with no vaccination record?<br>
> **Codex** I counted each of the 120 patients once. Of those, 84 had a vaccination recorded and 36 had no record. The figure shows the proportion with a documented vaccination as 84/120 (70%).<br>
> **You** Use this figure showing 84/120 as the formal result.

Accrelith records the selected figure and the run that produced it. When you write the report, you can trace the percentage back to its numerator and denominator.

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
