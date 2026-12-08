<p align="center"><img src="council/accrelith/assets/logo.png" width="88" height="88" alt="Accrelith strata mark"></p>
<h1 align="center">Accrelith</h1>
<p align="center"><strong>Start the next study with what this one taught you.</strong></p>
<p align="center"><a href="README.zh-CN.md">简体中文</a> · <a href="#get-started">Get started</a> · <a href="skills/accrelith/references/results.md">Formal results</a></p>

Accrelith is an open-source toolkit for researchers working with Codex. Codex looks up the literature, runs analyses and checks calculations. You confirm the research plan and select the formal results. The project keeps the decisions, results and methods that the next study can use.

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

## Get started

Clone this repository using GitHub’s **Code** button. With Git and uv installed, run this from the repository directory.

```sh
uv run --python 3.12 scripts/install.py --python 3.12 --skill-dir "$HOME/.agents/skills"
```

Open Codex in your research project and say “Use `$accrelith` to manage this project.” Existing installations can keep their current skill directory. Windows needs permission to create directory symlinks.

Read the [Standard for writing Standards](council/accrelith/public_standards/STANDARD-WRITING.md) directly after cloning. After installation, run `python skills/accrelith/scripts/accrelith.py standards search STANDARD-WRITING` from the checkout to retrieve its full text. It works without an Obsidian vault.

Accrelith 1.0.0 creates projects with the `accrelith:v1` marker. Existing OppenCouncil v5 projects keep `oppencouncil:v5` and their original plans, decisions and results. [Upgrade guide](docs/migration.md)

## The name

*Accretion* is how celestial bodies grow by gathering matter. *Lithos* is Greek for stone. The name reflects how individual pieces of work accumulate into a research practice. *Intelligence through accumulation.*

[Workbench](council/README.md) · [MCP setup](mcp/README.md) · [Codex skill](skills/accrelith/SKILL.md) · [MIT license](LICENSE)
