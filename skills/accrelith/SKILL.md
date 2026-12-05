---
name: accrelith
metadata:
  version: "1.0.1"
description: Use Accrelith to accumulate reusable Standards and decision Memory, review research Protocols, and prepare validated Results for the researcher to adopt. Use it for these tasks in research and general projects.
---

# Accrelith

*Start the next study with what this one taught you.* 让这一次研究，成为下一次的起点。

New projects belong to Accrelith v1. An existing OppenCouncil v5 marker identifies an OppenCouncil project. Read and update its records under that original governor.

Start with `accrelith-project mode TARGET` or `python ABSOLUTE_SKILL/scripts/accrelith.py mode TARGET`. This read-only command identifies the project's governor and workflow. New research projects use `protocol-results`. For a directory with existing work, preview adoption and its proposed workflow with `adopt TARGET --check --project-type TYPE --input FILE`. Use `index` when you need the detailed records. For existing file registrations or an earlier governor, follow the [project operations](references/project-operations.md) or [legacy project guide](references/legacy-projects.md).

## Research work

- **Protocol.** Keep one Main Protocol. Investigate the literature when drafting or changing a scientific choice. Verify original sources, explain applicability and cite them beside the choice in the manuscript. Give the researcher the complete proposed edition and the scientific consequences of any change. Prepare and confirm an edition through [Research Protocols](references/protocols.md). An exploration may have its own Protocol tied to the exact parent edition.
- **Results.** Capture the scripts, dependencies and data used. Generate fitted tables and figures from the named Run/Fit. Keep validation with the run. Show the exact candidate, differences and confirmation prompt in Codex. Answer follow-up questions about that candidate. Only the researcher's explicit adoption makes it formal or replaces the prior selection. Use the adopted results for writing and flag any observed problem on its selection. See [analysis runs and formal results](references/results.md).
- **Standards.** Level 1 (general) and Level 2 (method-specific) govern future work across matching projects. Apply existing requirements first. Keep a project correction at Level 3 or in the task. Before suggesting any global change, follow the gap and impact review in [working standards](references/standards.md). Resolve requirements for the actual output. The Run supplies its methods and Protocol. Use `standards check PROJECT --output PATH -- TOOL_ARGUMENTS` to run an applicable mandatory tool on real inputs and save its receipt with the output. AI can add diagnostics and improve a tool under the same scientific requirement. Changes to applicability, thresholds, required checks and interpretation go to the researcher. See [working standards](references/standards.md).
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
