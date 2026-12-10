<h1 align="center"><img src="docs/assets/accrelith.jpg" width="160" height="160" alt="Accrelith"></h1>
<p align="center"><strong>Stop re-teaching your AI how you do science.</strong></p>
<p align="center"><a href="README.zh-CN.md">Simplified Chinese</a> · <a href="#get-started">Install with Codex</a></p>

Accrelith is an open-source toolkit for quantitative researchers who work with Codex. It keeps the study design you approved, the methods you want to reuse, the results you chose for the paper, and the reasons behind difficult decisions. Those records live in your project and Obsidian vault, where you can read them yourself and pick up the work in a new chat.

[![Accrelith carries study designs, reusable methods, verified results and decision records from one AI conversation to the next.](docs/assets/research-workflow.jpg)](docs/assets/research-workflow.jpg?raw=1)

You spend half an hour getting a figure ready for a journal. The axis labels finally fit, the confidence intervals are legible, and the curves are easy to tell apart in grayscale. In the next chat, you have to explain it all again. Other lapses are harder to spot. A sensitivity analysis quietly drops a group of participants. An old figure makes its way into the manuscript. The agent suggests a model you ruled out last week, and the reason you dropped it is buried in the old chat.

A general-purpose prompt can tell an agent to check its work. Knowing what to check takes experience with the study. Who belongs in the denominator? Which comparisons need adjustment? How does your team show uncertainty in a figure? The name Accrelith draws on *accretion* and *monolith*. A method you work out on your first study should still be there for your tenth.

## Four things worth keeping

### Protocol · The study design you approved

The Protocol sets out the study question, eligibility criteria, variable definitions, statistical assumptions and supporting literature in a version you confirm. When you add a sensitivity analysis, Codex can check which assumption should change and which definitions should carry over.

### Standards · Methods you can use again

A Standard turns a method you have refined into instructions another researcher or agent can follow. A figure Standard might specify the units, interval format and checks at final print size. Codex looks up applicable Standards before a task. A project rule stays with its study, while a shared Standard can serve later projects.

### Results · The figure in the paper and the run behind it

Each retained estimate, table or figure is linked to the run that produced it, with its code, data references and validation checks. You review the exact output and decide whether to adopt it as a formal result. Its run and any earlier selection remain traceable.

### Memory · Why the team made a decision

Use Memory for decisions whose rationale would be hard to reconstruct. Record the method you tried, what the evidence showed, and why you set it aside. In a later chat, Codex can recover that reasoning and see what would justify revisiting it.

The Codex skill looks up your Standards and works with the records in your project. The local workbench keeps track of versions and selections. In Obsidian, you can review a Standard before it takes effect or comment on a specific passage in a published Protocol. An optional read-only MCP connection lets ChatGPT search the bound vault and read those notes in full. [Codex skill](skills/accrelith/SKILL.md) · [Workbench](council/README.md) · [MCP setup](mcp/README.md)

## What changes in practice?

| When you need to… | Working from chat history alone | Working with Accrelith |
| --- | --- | --- |
| Prepare another figure for submission | Find the last round of layout corrections and paste them into the chat. | Ask Codex to apply your confirmed figure Standard and check the exported figure at publication size. |
| Add a sensitivity analysis | Reconstruct the original definitions and check whether the new script changed any of them. | Start from the confirmed Protocol edition. Specify the one assumption to vary and keep its output with the new run. |
| Verify a number during manuscript revision | Choose between several files that all look final. | Trace the figure in the paper back to the estimate, the code that produced it and the checks recorded for that run. |
| Resume a study in a fresh chat | Explain again why a promising analysis was dropped. | Ask Codex to read the current Protocol and find the decision and its evidence in Memory. |

## Which denominator belongs in a diabetes clinic report?

A fictional community clinic wants to know what proportion of adults with type 2 diabetes seen from October through December had a flu vaccination documented for that season. Some patients attended more than once. Codex prepares a figure from the sample records.

> **You** — Did you count patients or visits? Did people with no vaccination record stay in the denominator?
>
> **Codex** — I counted each of the 120 patients once. Of those, 84 had a vaccination recorded. The 36 with no record stayed in the denominator. The figure reports 84/120 (70%) with a documented vaccination.
>
> **You** — Use this figure showing 84/120 as the formal result.

The Protocol defines who counts. The selected figure and its run are filed under Results. If the team considered counting visits, Memory can preserve the reason it chose to count patients. Counting visits would give more weight to people who came in more often. A Standard for future coverage reports could ask the author to label the counting unit and show the numerator alongside the denominator. [How formal results are selected](skills/accrelith/references/results.md)

<details>
<summary>Try it in your own project</summary>

To see the workflow in your own study, start a Codex chat in the project and say **“Use `$accrelith` to manage this project.”** Here are two requests you can try.

- **“Draft a Standard for checking axis units before submission and give me its Obsidian link.”** Review the wording and scope in Obsidian and confirm the version you want Codex to apply.
- **“Publish the current study Protocol to my vault for comments.”** Open the review copy under `Protocols/`, select a passage and comment on it. The comment stays with the edition you read. Ask Codex to address it and bring the revised edition back for review. [Protocol review](skills/accrelith/references/protocols.md)

</details>

## Who is it for?

Accrelith is for researchers and teams who use Codex regularly for quantitative work in clinical epidemiology, economics, the social sciences, bioinformatics or data science. It is especially useful when a study spans many chats, a colleague needs to reproduce a published number, or you want a plotting or quality-control method developed on one project to become part of how you work on the next.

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

<details>
<summary>Use the same vault on a second computer</summary>

If you already use Obsidian Sync, install Obsidian Desktop on the second computer. Ask Codex on each computer to open the same synced vault and enable sync for both installed community plugins and the active plugin list. Have Codex verify the upload on the first computer and the download on the second, then reopen the second vault and check that the Accrelith overview opens. For an older installation, have Codex update the plugin on the first computer before syncing. Keep the existing review host for Standard confirmations. [Obsidian Sync settings](https://help.obsidian.md/sync/settings)

</details>

<details>
<summary>Connect ChatGPT to the vault</summary>

Ask Codex to set up the optional MCP connection. To check it, ask ChatGPT to quote a clause from an effective Standard under `Standards/` or give the edition and research question of a published note under `Protocols/`. For an existing `project` HTTPS connection, restart the updated service, reconnect in ChatGPT, approve `obsidian:read` and refresh the tools. The four tools are `list_files`, `search`, `read_file` and `fetch`. [MCP setup](mcp/README.md)

</details>

[Upgrade an existing project](docs/migration.md) · [MIT license](LICENSE)
