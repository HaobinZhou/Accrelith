<p align="center"><img src="council/accrelith/assets/logo.png" width="88" height="88" alt="Accrelith strata mark"></p>
<h1 align="center">Accrelith</h1>
<p align="center"><strong>Start the next study with what this one taught you.</strong></p>
<p align="center"><a href="README.zh-CN.md">简体中文</a> · <a href="#get-started">Get started</a> · <a href="skills/accrelith/references/results.md">Formal results</a></p>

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
   and start the local review service. Verify that the service is running, the vault contains
   Standards/规范总览.base, and you can retrieve the full text of STANDARD-WRITING.
   Give me the vault and plugin names to open in Obsidian.
   ```

3. Reopen the vault. Under **Settings → Community plugins**, turn on community plugins and enable **Accrelith 规范** in **Installed plugins**. Under **Settings → Core plugins**, enable **Bases** if needed. In the command palette, search for **打开规范总览** to open the Standards overview. A fresh vault can have no local Standards yet. [Obsidian plugin settings](https://help.obsidian.md/community-plugins)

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

### Try a review in Obsidian

Start a new Codex chat in your research project and say **“Use `$accrelith` to manage this project.”** Then try one of these requests.

- **Review a Standard.** “Draft a Standard for this project that asks me to check the units on figure axes before submission. Leave it for me to review in Obsidian.” Open **打开规范总览**, select the proposal, and read its scope and wording. Choose **审阅已保存的修改** (review saved changes) to see the proposal. If you edit the wording first, **保存工作稿** (save draft) takes you to the same review. When you agree with the changes, choose **确认此版本生效** (activate this version). Ask the agent which Standard now applies to figures in this project.
- **Review a Protocol.** “Publish the current study Protocol to my Obsidian vault for comments and give me the link.” Open the published copy under `Protocols/`. Select the passage you want to discuss and choose **添加评论** (add comment). The comment records the edition you read. Ask the agent to review your comments, revise the Protocol in the project, and bring the new edition back for confirmation.

## Select a formal result in conversation

Imagine a germination study. Codex has prepared a candidate figure, and you want to check its denominator.

> **You**　Did you count the seeds that never germinated?<br>
> **Codex**　Yes. Of the 120 seeds sown, 84 germinated. The 70% in the figure comes from those counts in this run.<br>
> **You**　Make this the final result.

Accrelith updates the formal results index and keeps the previous selection and the checks for this run. When you write the report, you can trace the figure to its research plan, analysis code and original estimate.

## What a study leaves behind

| | What you can find in the project |
| --- | --- |
| **Protocol** | The study design and definitions you confirmed, with the literature behind key choices. |
| **Results** | Estimates, figures, diagnostics and checks from a run, alongside the version you selected. |
| **Standards** | Working methods and tested checks you can use again. |
| **Memory** | Lessons worth keeping, approaches you set aside and the reasoning behind important decisions. |

Accrelith 1.0.0 creates projects with the `accrelith:v1` marker. Existing OppenCouncil v5 projects keep `oppencouncil:v5` and their original plans, decisions and results. [Upgrade guide](docs/migration.md)

## The name

*Accretion* is how celestial bodies grow by gathering matter. *Lithos* is Greek for stone. The name reflects how individual pieces of work accumulate into a research practice. *Intelligence through accumulation.*

[Workbench](council/README.md) · [MCP setup](mcp/README.md) · [Codex skill](skills/accrelith/SKILL.md) · [MIT license](LICENSE)
