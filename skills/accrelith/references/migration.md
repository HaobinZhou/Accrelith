# Explicit project migration

## OppenCouncil v5 research to Accrelith v1

Use this one-time operation when the researcher requests the native `protocol-results` workflow for a particular v5 research project.

```text
mode TARGET
migrate-v1 TARGET --check --plan OUTSIDE_PROJECT.json
migrate-v1 TARGET --apply --plan OUTSIDE_PROJECT.json
mode TARGET
protocol current TARGET
results index TARGET
validate TARGET
```

Check the original governor, project type, proposed writes and any blockers. Present the identified project and plan before applying it. Use a fresh external filename for each preview. Apply the reviewed plan with the same connection options. Replay is safe. After interruption, use `validate` to recover the transaction and `mode` to inspect the resulting identity.

A v5 registered-files project retains its canonical definitions, output registrations, Memory, Audit and discussion at their original locations. Assemble its first Main Protocol from the original authorities and literature, then use [Protocol review](protocols.md). A v5 project already using Protocol/Results retains its drafts, effective editions, runs, selected files and original human decisions. Review pending result candidates again in the new conversation context. Each adoption or replacement needs the researcher's own [result decision](results.md). Migration approval covers the format change.

Validation checks registered v5 Audit contracts and run manifests under their original names and hashes. For pre-existing, unregistered files in the Results area, reconcile their provenance before recording a historical inventory. The registry's `historical_outputs` reference binds a JSON receipt under Audit by path and SHA-256. The receipt uses `schema_version: 1`, the original migration operation ID as `migration_id`, a `files` map of project-relative paths to capture-time fingerprints, and an `aliases` map of project-relative paths to literal relative link targets. Validation checks that the listed files exist and that each alias still leads through listed paths to a listed file. The `runs/` tree, `current.md`, and new files continue through the existing Results checks.

Check and apply accept `--council-directory`, `--mcp-root` and `--mcp-config` for existing service connections. A registered service must report support for `accrelith:v1`. After applying, reopen the workbench. For external Protocol reading, publish the edition to the bound vault and verify it under `Protocols/`. The vault-only MCP operates independently of governance migrations. An unconnected project can migrate using the local product. An occupied native result path is reported for reconciliation before applying.

## Stepwise or Steward v3/v4 to OppenCouncil v5

Use only for an authorized project upgrade. Updating product software or inspecting a project does not migrate it. The helper accepts native v3/v4 projects in either layout and retains their registry location, formal versions, discussion, Memory and output registrations.

```text
upgrade-v5 TARGET --check --plan OUTSIDE_PROJECT.json
upgrade-v5 TARGET --apply --plan OUTSIDE_PROJECT.json
```

Use an absolute target and a fresh plan filename outside the target. The check reports actual capabilities, project type, input hashes, exact writes and legacy items requiring later work. Apply compares the exact plan with current state; changed inputs or capabilities require a new check. Successful replay makes no further writes.

Keep `--council-directory`, `--mcp-root` and `--mcp-config` identical between check and apply. Select an optional `--project-type` during check only; apply reads it from the saved plan and rejects that flag. Connected HTTP services are probed; an old or unavailable registered service blocks application. A stdio capability probe uses a fresh process and does not establish that an existing client session has reloaded code. An unconnected project does not require optional MCP installation.

Migration translates active Attention into investigations and initializes feedback progress mechanically. Items with candidates or old open discussion need their one-time discussion reconciliation on first resumption; formal-only items do not. The resulting `processing.bootstrap` and unread inputs are exposed by `work-read`, with completion recorded through [local-council.md](local-council.md).

The plan reports unnumbered scripts, unknown data origins, old outputs lacking specifications, experimental artifacts and unassigned files. It does not decide their scientific meaning or silently reorganize them. Follow-up adoption of old scientific wording uses its existing authority and confirmation history.

The same-filesystem `.oppencouncil-migration/` journal holds durable preimages. Ordinary helper startup recovers interrupted work before reading the project generation; `--check` instead reports recovery required without writing. A conflicting later edit or corrupt preimage is reported and preserved for reconciliation. Migration does not restart services or change permissions, OAuth grants, site registration or MCP allowlists.
