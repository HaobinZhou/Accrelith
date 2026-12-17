<h1 align="center"><img src="docs/assets/accrelith.jpg" width="160" height="160" alt="Accrelith"></h1>
<p align="center"><strong>Stop re-teaching your AI how you do science.</strong></p>
<p align="center"><a href="README.zh-CN.md">Simplified Chinese</a> · <a href="#get-started">Install with Codex</a></p>

**Accrelith is an open-source research workflow system that helps you build on everything you and your AI learn from one study to the next.**

The methods you refine together, the study designs you approve, the figures you painstakingly perfect, the results you verify, and the lessons you learn the hard way are all worth keeping.

Accrelith brings Codex, Obsidian, and a local workbench together to turn knowledge scattered across conversations into lasting, traceable research assets under your control. Over time, your AI becomes increasingly familiar with how you do science.

[![Accrelith carries study designs, reusable methods, verified results and decision records from one AI conversation to the next.](docs/assets/research-workflow.jpg)](docs/assets/research-workflow.jpg?raw=1)

You spent half an hour getting your AI to separate a paper’s reported findings from your own interpretation and cite the page for each finding. You open a new chat to read the next paper and have to explain it all again.

Ask Codex to turn that way of reading a paper into a shared Standard, then review and approve it in Obsidian. The next time you read a paper, Codex looks up the applicable Standards, even if you’ve moved on to another project. The name Accrelith draws on *accretion* and *monolith*. A method you work out on your first study should still be there for your tenth.

## Four things worth keeping

### Protocol · The study design you approved

The Protocol sets out the study question, eligibility criteria, variable definitions, statistical assumptions and supporting literature in a version you confirm. When you add a sensitivity analysis, Codex can check which assumption should change and which definitions should carry over.

**“Which version changed follow-up from three years to five?”** Open the Protocol in Obsidian, press **⌘F** (**Ctrl+F** on Windows and Linux), type “three years” and click **查找版本变更**. Even if those words no longer appear in the latest version, you can find the revision that removed them.

Open **历史版本** to read the full text and comments from that version, or choose **与上版对比** to compare it with the previous one. If you only need the history of the follow-up section, click **章节历史** beside its heading.

### Standards · Methods you can use again

A Standard turns a method you have refined into instructions another researcher or agent can follow. A figure Standard might specify the units, interval format and checks at final print size. Codex looks up applicable Standards before a task. A project rule stays with its study, while a shared Standard can serve later projects.

### Results · The figure in the paper and the run behind it

Each retained estimate, table or figure is linked to the run that produced it, with its code, data references and validation checks. You review the exact output and decide whether to adopt it as a formal result. Its run and any earlier selection remain traceable. [How formal results are selected](skills/accrelith/references/results.md)

### Memory · Why the team made a decision

Use Memory for decisions whose rationale would be hard to reconstruct. Record the method you tried, what the evidence showed, and why you set it aside. In a later chat, Codex can recover that reasoning and see what would justify revisiting it.

The Codex skill looks up your Standards and works with the records in your project. The local workbench keeps track of versions and selections. In Obsidian, you can review a Standard before it takes effect or comment on a specific passage in a published Protocol. An optional read-only MCP connection lets ChatGPT search the bound vault and read those notes in full. [Codex skill](skills/accrelith/SKILL.md) · [Workbench](council/README.md) · [MCP setup](mcp/README.md)

## Work through a decision one section at a time

Some research decisions take more than one conversation to work through.

Suppose you’re considering a different statistical method for your primary analysis. Codex reviews the literature and writes several pages comparing the assumptions behind each method and how well each performs in practice. By the third paragraph, you’re wondering, “Did both analyses include the same patients?” When you get to the recommendation, you want to ask, “If we changed just the method and kept everything else the same, would the results still be that far apart?”

Tell Codex, **“Put this analysis in an Obsidian discussion draft. Give each question its own section so I can comment as I read.”**

Open the link and review the draft as you would a Word document. Select a sentence and leave your question in the right margin. When you finish reading, ask Codex to reply to each comment or revise the draft in place. The same link opens the revised text, with the passages you quoted, your comments and Codex’s replies still there.

You can go back and forth for several rounds. Once you’ve decided, ask Codex to write the decision into the Protocol. Click **丢弃** to move the draft and its comments to the vault trash. [Discussion guide](skills/accrelith/references/discussions.md)

## What changes in practice?

| When you need to… | Working from chat history alone | Working with Accrelith |
| --- | --- | --- |
| Review the literature | Remind the AI to cite its sources for every new paper. | Apply your reading Standard to record each finding with its page number and keep your interpretation separate. |
| Design an experiment | Try to remember why you ruled out a particular control group. | Look up the evidence and decision in Memory and see whether the conditions have changed. |
| Work through a complex research decision | By the time you’ve discussed paragraph three, you’ve lost the next passage you wanted to ask about. | Leave each question beside the passage it refers to. Ask Codex to reply there or revise the draft. |
| Find out why the Protocol changed | You remember discussing follow-up, but when did you change it and why? | Find the revision, then read the comments on that version and the reasoning recorded in Memory. |
| Write code | Explain your directory structure, naming conventions and tests at the start of every project. | Ask Codex to apply your shared coding Standards to the new project. |
| Add a sensitivity analysis | Reconstruct the original definitions and check whether the new script changed any of them. | Start from the approved Protocol and specify the one assumption to vary. |
| Prepare a figure for submission | Dig up the last round of corrections to fonts, colors and legend placement. | Apply your figure Standard and check the exported figure at publication size. |
| Draft a paper | Keep toning down passages that present speculation as fact. | Use your writing Standard to distinguish observations from possible explanations and check the evidence for each claim. |
| Verify a number during revision | Choose between several files that all look final. | Trace the selected result to the original estimate, code and checks. |
| Resume a study in a fresh chat | Recap the changes you agreed on in the last conversation. | Ask Codex to read the current Protocol and find the reasons for key revisions in Memory. |

## “Same as last time.” Two very different Friday afternoons

[![A researcher keeps correcting the follow-up dates before Friday’s meeting. With a confirmed Standard, Codex delivers the HbA1c figure and its audit table on the first try.](docs/assets/friday-afternoon.en.jpg)](docs/assets/friday-afternoon.en.jpg?raw=1)

It’s 4:30 on Friday afternoon. You’re putting together the slides for the diabetes clinic’s team meeting. Last quarter’s figure showed how HbA1c changed from baseline to three months. It took you and Codex three rounds of revisions to get it right. This quarter’s data just came in. You open a new chat.

### Without Accrelith

> **You** — Update the diabetes clinic’s three-month HbA1c figure for this quarter. Make it just like the one we used at the last meeting.
>
> **Codex** — Done. Mean HbA1c fell from 8.4% at baseline to 7.5% at three months, a drop of 0.9 percentage points.
>
> **You** — Hang on. Are those the same people on both sides of the chart?
>
> **Codex** — On the left, I averaged the baseline values for 120 patients. On the right, I averaged 106 follow-up test results. Some patients had two tests.
>
> **You** — So anyone who came back twice got counted twice. Pick one test per person and redraw it using those same patients’ baseline values.
>
> **Codex** — Updated. I used the last test for each of the 84 patients who came back.
>
> **You** — Oh, for f— We went through this last month. If someone came in on day 89 and day 104, why did you pick day 104 *again*? And how would anyone looking at this chart know we started with 120 people?

You’re two drafts in, and you still have to dig through last quarter’s chat to find the rule for choosing a test, the caption and the table you used to check the figure.

### With Accrelith

Last quarter, once the figure was right, you asked Codex to turn those three rounds of corrections into a project Standard. You reviewed and approved **Diabetes Clinic Quarterly Follow-up**. Here’s an excerpt.

> Use the visit window defined in the project Protocol. If a patient has several tests in the three-month window, select the one closest to day 90. Break ties by choosing the earlier test. Plot the same patients at both time points. Calculate each patient’s change before averaging the changes. In the caption, report how many patients had baseline measurements, how many had paired measurements and how many missed follow-up. Keep an audit table with the figure showing which test was selected for each patient.

Now it’s Friday again. You open a fresh chat.

> **You** — Update the diabetes clinic’s three-month HbA1c figure for this quarter. Make it just like the one we used at the last meeting.
>
> **Codex** — The figure and audit table are ready. I used your approved *Diabetes Clinic Quarterly Follow-up* Standard to handle repeat tests. For the patient who came in on days 89 and 104, I used day 89. Here’s the caption.
>
> **“Of the 120 patients with baseline measurements this quarter, 84 had a test in the three-month window and 36 had no follow-up measurement in that window. Among the 84 patients with paired measurements, mean HbA1c fell from 8.2% to 7.6%, a decrease of 0.6 percentage points.”**
>
> **You** — Yes, that’s the one. Put it in Friday’s slides.

<details>
<summary>Try it in your own project</summary>

To see the workflow in your own study, start a Codex chat in the project and say **“Use `$accrelith` to manage this project.”** Here are two requests you can try.

- **“Draft a Standard for checking axis units before submission and give me its Obsidian link.”** Review the wording and scope in Obsidian and confirm the version you want Codex to apply.
- **“Publish the current study Protocol to my vault for comments.”** Open the review copy under `Protocols/`. Select a passage and click **添加评论**, or choose **评论本节** beside a heading. Write and reply in the right sidebar. Click a card to return to the passage. Current and archived editions each show their own conversations. Ask Codex to address your comments and bring the revised edition back for review. [Protocol review](skills/accrelith/references/protocols.md)

</details>

## Who is Accrelith for?

- **Researchers who work with AI every day.** Whether you are reviewing literature, designing experiments, writing code, analyzing data, preparing figures, or drafting manuscripts, you want your AI to understand how you work.
- **Individuals and teams who value rigor and reproducibility.** You want a clear record of your study designs, analytical choices, key decisions, and final results.
- **Researchers building a workflow of their own.** You refine your methods through practice and want the experience gained in one study to benefit every study that follows.

Whatever your field, Accrelith is for anyone who wants their AI to remember how they do science.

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
