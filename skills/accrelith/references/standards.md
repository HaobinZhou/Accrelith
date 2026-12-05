# Working standards

Use the installed project helper with the prefix `standards`. The synchronized Council vault owns editable Markdown, confirmed versions and pinned tools. The checkout's `Standards/registry.sqlite3` is a rebuildable local search and matching index. `OPPEN_COUNCIL_STANDARDS_DIR` selects an isolated test library.

## Project organization

Use the owning project's directory map. For a new research project, keep the study plan in `Protocol/`, analysis code in `Scripts/`, input data or references in `Data/`, retained analysis and validation in `Results/`, exploratory work in `Explore/`, and manuscripts, reports or slides in `Deliverables/`. General projects use their established source, test and deliverable locations. Reuse an existing suitable directory, give files names that identify their contents, and keep temporary work outside formal output directories. Locate formal research outputs through the adopted results index. Archive superseded material when needed and clean it up with the owner's authorization.

## Apply a requirement

Use `standards resolve PROJECT --output Results/runs/RUN/tables/main.csv` or the actual output path. A retained Run contributes its methods, its pinned Protocol and the table or figure kind from its directory. The file header supplies column names. For a planned or registered output, supply `--method`, `--field` or `--kind` when the specification or producer establishes additional facts. Resolve each selected file after its columns are available.

Follow text requirements directly. For `execution.mode=required_check` in an open Run, use `standards check PROJECT --output PATH -- TOOL_ARGUMENTS`. If the tool's usage shows a standalone command, take its arguments after `--`. Supply the real target and producer inputs. If several tools apply, select each with `--standard ID`. The helper resolves the current revision, runs the pinned tool in the project and saves its status, input hashes and diagnostic output beside the Run. A failed required check remains visible in review. See the [Results example](results.md).

For a registered-file project, a standalone test or historical replay, use `standards run --pin REVISION_SHA256 ID VERSION ASSET -- ARGUMENTS`. This invocation reports `recorded: false`. Omit the current revision pin only for a deliberate replay of a historical version. Use `standards export --pin REVISION_SHA256 ID VERSION ASSET NEW_FILE` for templates.

Optional diagnostics can be retained as ordinary files in the Run. To keep a receipt for a specifically chosen optional Python tool, use `standards run --project PROJECT --record-run RUN --target RUN_RELATIVE_FILE --pin REVISION_SHA256 ID VERSION ASSET -- ARGUMENTS`.

The confirmed project definition owns the scientific specification. Compare requirements with its actual text. If two explicit values concern the same setting, pass the formal value as `--confirmed-setting name=value`. The resolver suppresses displaced preferences and reports incompatible required values. Pause only the affected decision for human resolution. Unstructured scientific conflicts still require reading the definition.

A method-specific default specializes a general default for the same setting. Confirmed project choices displace conflicting defaults. Required conflicts remain visible across levels. Equally specific, conflicting defaults appear as `preference_alternatives`. Use the option that fits the current task.

An existing confirmed definition can also supply a fenced `standards-context` JSON object with `methods` and `fields` arrays, a `settings` mapping and an optional output path. The resolver reads these facts automatically from that exact registered version. A structured table's column IDs and labels also supply fields. Free-text specifications remain valid.

## Research hierarchy

- Level 1 contributes confirmed general standards whose artifact and field conditions hold. SCI-001 checks numerical consistency when paired standardized risks and their risk difference are present.
- Level 2 composes the reusable standards for the methods selected for this experiment or artifact. A TTE/CCW experiment can inherit both modules. A Cox experiment inherits the Cox module. The resolver returns the complete effective set.
- Level 3 reads study-specific outcomes, comparator, follow-up, effect measure, margins and intended outputs from the confirmed Protocol. A retained run uses the exact edition captured at start. An exploration can inherit its pinned parent and its own confirmed supplement. The resolver reads these directly.

Use `standards resolve PROJECT --experiment EXP-ID` for an experiment-level task. An output under the registered experiment directory supplies the experiment ID automatically. The resulting `hierarchy` identifies inherited rule IDs, methods, exact contract versions and structured evidence. The confirmed text remains available in `context.contracts`. Existing `standards-context` blocks can optionally scope a decision to an `experiment` or `output` and contain `evidence`, a map of named decisions to text. Ordinary confirmed prose also remains authoritative.

## Before changing a global standard

Level 1 changes general practice across matching projects. Level 2 changes practice across projects using the method. Level 3 belongs to the project. Carry out a local check directly; use the project's usual confirmation process if its scientific definition changes.

Search the active requirements first. Ask what would still go wrong in another matching project if everyone followed the current text. A missed check, repeated errors within one study, or the ability to restate an incident in general terms does not establish a gap. For example, reconciling a derived study with its specified parent version applies the existing implementation check. Perform it locally with zero global proposals.

For an assistant's global proposal, provide a top-level `proposal_review` object with two strings: `gap` identifies the missing or incorrect requirement; `impact` describes a future matching task and what it would do differently. Explain why the chosen level fits. Keep project history and source links with the review evidence or in `refs`. The requirement itself tells future users what to do.

Before requesting adoption, show each global change's ID, level, previous and proposed wording, applicability, gap and effect on other projects. A batch confirmation covers the listed changes only. A request to fix a study or distil its history authorizes local work or review; adoption needs human authorization for the global scope. A researcher can explicitly direct a future global rule without waiting for multiple incidents.

## Learn from a correction

- An explicit instruction for future work authorizes the local assistant to register its actual scope directly. A suggestion from an assistant uses `propose`. One-time adjustments produce no registry event.
- Start with `standards search WORD`. Use `standards search --proposed` and `standards history ID` when revising an existing suggestion or standard. Search Decision Memory separately for non-recoverable rationale and link an existing record if needed.
- Write one change with `standards change --input REQUEST.json`. A request can live in a temporary file. It supplies `id`, `expected` (latest revision, initially 0), a stable `request_id`, and `action`. Adopt, retire and merge carry conversation authorization with `source` set to `conversation` and `instruction` containing the actual human words. Add message or thread IDs when available. The local assistant carries that authority. External MCP clients have no standards writer.
- Use `adopt` for a new standard, a reviewed proposal or a revision. An omitted body reuses the latest reviewed body. Use `retire` to stop activation, and `merge` with the existing destination's `into` and active `into_version` after incorporating any surviving content there. History retains prior text, authority and asset digests.
- A title and written requirement suffice for an ordinary standard. Strength defaults to `default` and the scope defaults to the user’s governed projects. Supply `required`, `default` or `advisory` and `when` as appropriate. Optional kind is rule, preference, checklist, protocol, template or tool. Empty `when` applies personally across governed projects. Conditions include domain, exact project, enclosing workspace, methods, artifact kinds and `all_fields`. All field groups must match. Within each group names are aliases; within the method or kind lists any named match is sufficient.
- Optional `setting` has a shared name and a value for conflict detection. `refs` links to authoritative Memory, decisions or other owners. Only an explicit `required_check` naming a pinned Python asset makes execution mandatory. A pinned attachment can also be optional. An explicit null selects text-only execution. The original SCI-001 adoption already mandates its risk-difference check. Each named asset specifies its type (`python` or `file`), source path relative to the registration request or absolute, SHA-256 and usage. Adoption pins the bytes for replay. Keep reusable helper code and templates in their owning project. Review new or changed executable assets before adopting them.

The risk-difference example under `examples/risk-difference/` illustrates one scoped requirement and a portable check. It has no effect until adopted into a library.

For technical maintenance of an already active Python check, use `standards change --input REQUEST.json` with action `maintain-tool`. Supply the usual ID, expected revision and request ID. The `update` object contains `asset` (existing name), `source`, `sha256`, `tests` (regression evidence file), and `verification` (what was tested and observed). Run passing, failing and relevant boundary examples before maintaining the tool. Use this action only for implementations of the same scientific rule. New binding requirements, expanded or reduced applicability, tolerance changes, and retiring or accepting standards go through human adoption. Historical runs retain the version they used.

## Existing file registrations

In an established v5 registered-file research project, Level 3 can use a confirmed F definition and an experiment or output specification. Bind a designated definition with `standards bind-contract PROJECT F-ID VERSION TEXT_SHA256`. Add `--experiment EXP-ID` for an experiment supplement and `--previous OLD_TEXT_SHA256` to replace an existing binding. The project stores a pointer to the scientific text and history in Freeze. For the original file registrations, see [project operations](project-operations.md).

## Editing Standards in Obsidian

Open `Standards/规范总览.base` and select a standard. Edit its enablement, wording, strength or subject in the Council form. **保存工作稿** shows the differences for human confirmation. To retire a standard, clear **启用**, save the draft and choose **确认停用**. To reactivate it, open its row under **已停用**, enable it, save and confirm. The overview can restore a missing working note from its confirmed version. Conflicting or damaged confirmations pause matching in the affected scope.

The reviewing host binds the vault with `standards migrate-vault VAULT --review-host`. Use `standards organize-vault` for legacy working files. Install the desktop form with `python3 scripts/install_obsidian_standards.py VAULT` and enable Council 规范 in Obsidian. The local Council service processes those reviews. Other machines can edit synced working notes and bind a local search index. Immutable snapshots and confirmations live in `Standards/维护资料`.
