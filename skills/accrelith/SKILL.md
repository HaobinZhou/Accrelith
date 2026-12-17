---
name: accrelith
metadata:
  version: "1.2.0"
description: Use Accrelith before any task in an Accrelith-governed workflow to find applicable Standards. Use it to manage research and general projects, discuss working drafts in Obsidian, retain Decision Memory, review research Protocols and select formal Results.
---

# Accrelith

*Start the next study with what this one taught you.* 让这一次研究，成为下一次的起点。

Before starting any task, look up and apply the active Standards that fit. Search by topic with `accrelith-project standards search TERM`, or match a governed task with `standards resolve PROJECT --kind KIND` or `--output PATH`. Use kind `standard` for writing and reviewing Standards. See the [Standards commands](references/standards.md).

New projects belong to Accrelith v1. An existing OppenCouncil v5 marker identifies an OppenCouncil project. Read and update its records under that original governor. When the researcher chooses Accrelith v1 for a specific v5 study, preview and apply the [one-time research project migration](references/migration.md).

Start with `accrelith-project mode TARGET` or `python ABSOLUTE_SKILL/scripts/accrelith.py mode TARGET`. This read-only command identifies the project's governor and workflow. New research projects use `protocol-results`. For a directory with existing work, preview adoption and its proposed workflow with `adopt TARGET --check --project-type TYPE --input FILE`. Use `index` when you need the detailed records. For existing file registrations or an earlier governor, follow the [project operations](references/project-operations.md) or [legacy project guide](references/legacy-projects.md).

## Temporary discussions in Obsidian

For a long or fast-changing decision the user wants to discuss in Obsidian, use a [discussion draft](references/discussions.md). Keep one current note per topic. Give each question a short section the reader can comment on independently. Read the latest draft and messages before revising it. Reply to the exact comment or follow-up. Reading, commenting and discarding a draft grant no approval. Use the owning project's normal procedure for decisions the user wants to carry forward.

## Research work

When answering a specific Obsidian Protocol comment, read its thread with `protocol comments PROTOCOL_ID` and post the answer with `protocol reply PROTOCOL_ID COMMENT_ID` (body on stdin). Target the exact message being answered, including a researcher's follow-up. Verify the returned parent ID before reporting delivery in chat.

- **Protocol.** Keep one Main Protocol. Investigate the literature when drafting or changing a scientific choice. Verify original sources, explain applicability and cite them beside the choice in the manuscript. Give the researcher the complete proposed edition and the scientific consequences of any change. Prepare and confirm an edition through [Research Protocols](references/protocols.md). An exploration may have its own Protocol tied to the exact parent edition.
- **Results.** Capture the scripts, dependencies and data used. Generate fitted tables and figures from the named Run/Fit. Keep validation with the run. Show the exact candidate, differences and confirmation prompt in Codex. Answer follow-up questions about that candidate. Only the researcher's explicit adoption makes it formal or replaces the prior selection. Use the adopted results for writing and flag any observed problem on its selection. See [analysis runs and formal results](references/results.md).
- **Memory.** Preserve only consequential, hard-to-recover decision rationale under the admission rule below. Ordinary progress belongs in the task context. Git tracks implementation changes.

Keep the project's existing directory conventions. Store exploratory work under its exploration and prepare a formal run when the researcher selects it for formal use. Manuscripts and reports use their project directories. Prepare [a release](references/releases.md) on request. Use a review question for a real unresolved scientific choice. External literature contributions and a [research handoff](references/research-handoff.md) are available when requested. Honor a handoff already saved by the owning project.

## Other operations

General projects use their established source, tests, deliverable directories and Decision Memory. Load only the reference needed for a [local decision review](references/local-review.md), [external contribution](references/council.md), [maintenance](references/maintenance.md), or [explicit migration](references/migration.md).

## Decision Memory

Create Decision Memory only for a consequential scientific or technical decision that passes this counterfactual test: could a future agent with the current project and complete Git history plausibly fail to explain why the decision was made, or unknowingly reintroduce a rejected direction?
Write one entry per consequential decision, not one per task, conversation, change, commit, rerun, or verification.
A task ending is never a trigger.
State the decision and why it mattered, including the conditions under which it applied. Add prior approaches, triggers or consequences only when they explain a consequential choice that would otherwise be lost.
Do not duplicate rationale already recorded in Council.

Scientific cases include failed prior designs, changes in analysis strategy prompted by diagnostic findings, collaborator or reviewer requirements, compromises forced by data conditions, and deliberately rejected credible methods.
Technical cases include consequential decisions about architecture, execution, storage, concurrency, resources and memory, reliability, performance policy, operational safety, dependencies, deployment, and state management.
Both require a consequential decision whose causal context is durable and cannot be reconstructed from existing code, definitions, and Git history.
Technical difficulty or an incident alone does not justify a Memory entry.

Do not record routine bug fixes, compatibility work, routine cleanup, local optimization, refactors, tests, reruns, commands, file lists, benchmarks, progress or status summaries, unchanged results, Audit evidence, or unresolved concerns unless they caused a consequential decision of the kind above whose rationale would otherwise be lost.

Memory records causal history. Current definitions belong to the project's confirmed authority. Save verification with its analysis run or the existing project's Audit. Keep unresolved issues with the affected work.
Do not store chain of thought, scratchpads, discussion transcripts, verification logs, or unresolved-risk records in Memory.

`related_topics` may be empty.
Use `supersedes` when a later decision changes direction.
Use `invalidates` when later evidence shows that a key fact or assumption was wrong.
The helper updates the referenced entries’ status and reverse links; existing entries are otherwise never edited.
Read [memory.md](references/memory.md) before adding an entry or declaring relationships.
