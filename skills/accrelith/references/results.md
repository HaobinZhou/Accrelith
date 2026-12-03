# Analysis runs and formal results

Use these operations when `mode PROJECT` reports `protocol-results`. A retained run may contain estimates, diagnostics, validation evidence, tables or figures. Choose the files and checks the analysis needs. Keep transient fits and large inputs at their owning source.

## Capture the analysis

1. Start before execution with `results start PROJECT --id RUN --code Scripts/estimate.py --code Scripts/functions/weights.py --data Data/raw/input.csv`. List the entry script and the dependencies, configuration and seeds actually used. Use a directory when the analysis depends on that directory as a unit. Omitting `--code` captures the full script directory. Use `--data-ref` for an immutable external data version and `--method METHOD` for each analysis method. Omitting the ID generates one.
2. Write outputs into the returned directory. For example, `Results/runs/primary-02/tables/risk.csv` and `validation/weight-summary.csv` belong to the same analysis. An exploration uses `--explore Explore/STUDY` at start and stores its run there.
3. Use `standards resolve PROJECT --output PATH` to see the applicable wording, checks and their usage. For a required tool, give `standards check` the output and pass the real target and source files using that tool's documented arguments. Paths passed to the tool are relative to the project. Add `--standard ID` when multiple checks apply. Each invocation records the actual outcome in the owning run.

```sh
accrelith-project standards check PROJECT --output Results/runs/RUN/tables/risk.csv -- \
  Results/runs/RUN/tables/risk.csv --source Results/runs/RUN/estimates.csv
```

4. Seal a simple run with `results finish PROJECT RUN --status complete`. The other execution statuses are `incomplete` and `failed`. The recorder fingerprints the files and matches the recorded checks to each output. Use `--input COMPLETION.json` to add further evidence, fit mappings or a note. In `validation`, give each additional check a name, status and evidence path, plus `required` and affected `targets` when appropriate. In `fits`, map identities to retained estimates or provenance. Fits recorded with `pin-fit` and their generated output bindings already carry into completion.

```json
{
  "status": "complete",
  "fits": {"main-model": "estimates.csv"},
  "validation": [
    {"name": "cohort denominator", "status": "passed", "required": true,
     "targets": ["tables/risk.csv"], "evidence": "validation/counts.csv"}
  ]
}
```

## Read fitted estimates for a table or figure

After fitting, use `results pin-fit PROJECT RUN FIT estimates.csv` to retain a fit-specific source while the estimation run is open. A later presentation can also read a named fit from an already completed run. Choose an unused output path in the open destination run.

```sh
accrelith-project results render PROJECT DISPLAY_RUN --output tables/main.csv \
  --fit ESTIMATION_RUN Fit001 --column early --column late --column rd

accrelith-project results render PROJECT DISPLAY_RUN --output tables/comparison.csv \
  --series primary ESTIMATION_RUN Fit001 --series sensitivity ESTIMATION_RUN Fit002 \
  --column early --column late --column rd

accrelith-project results render PROJECT DISPLAY_RUN --output figures/risk.svg \
  --fit ESTIMATION_RUN Fit001 -- Rscript '{code:Scripts/plot.R}' '{fit}' '{output}'
```

The CSV projection reads values directly and writes the series, source Run and Fit beside each row. A custom renderer receives the captured producer and private copies of the selected fit files. For a comparison, pass `{fit:primary}` and `{fit:sensitivity}` to the producer. Results records the inputs supplied to that code and the digest of the produced file. The rendering code controls how it uses the inputs and labels the figure. Read the output's `fit_sources` in review to locate the original estimates. Historical fit declarations are shown as recorded in their original runs.

## Adopt and cite

A candidate for formal adoption must identify its actual inputs. A simulation or deterministic fixture can name its retained generator, configuration and seed in `--data-ref`. The recorder hashes local inputs and preserves external references as supplied.

Use `results review PROJECT RUN --purpose primary --output tables/risk.csv` to prepare the exact selection. Repeat `--output` for a combination, or omit it for the run's scientific outputs. Show the researcher the values or files, the currently adopted version, material differences, fit identities and check findings. The authenticated workbench can review and confirm the same selection.

The workbench compares the opening text of CSV, TSV, Markdown and plain-text files and shows static PNG or SVG figures up to 10 MiB. For longer tables, other formats or large figures, open the original files in the displayed run directory.

In Codex, finish the visible candidate summary with the `confirmation_prompt` returned by review. Its link opens the run record and identifies the selection. Present one intended selection. The researcher can ask about its values, hear the explanation, then say “把这个定为最终结果” in the same chat. A short “好的” needs an immediately preceding, focused adoption question. If the topic moves to another selection, the researcher defers or declines, or several candidates are in view, show the intended candidate again before adoption. Prepare a separate selection for a subset of the files.

After the researcher decides, use `results adopt PROJECT RUN --purpose primary --output tables/risk.csv --token REVIEW_TOKEN` in the same chat. The helper reads the latest human message and its reviewed candidate from the local interactive history. The event binds the exact words, thread and message to the selection and previous state. An optional `--instruction` must equal those actual words. The signed-in workbench can also confirm a reviewed selection.

The local conversation verifier supports interactive Codex Desktop and CLI histories indexed under the owner's standard `~/.codex` directory with completed user and assistant message events. It reads the current `CODEX_THREAD_ID`. Missing host evidence cannot establish a chat confirmation. A changed selection or prior adoption requires fresh review. The recorder writes the decision and `Results/current.md` in one transaction. The same rule covers numerical corrections and presentation-only replacements.

If an adopted result has an observed problem, use `results flag PROJECT RUN --purpose primary --output tables/risk.csv --reason 'OBSERVED PROBLEM'`. This records the finding on the affected selection and retains the human's chosen run. Diagnose, rerun and present a corrected candidate. `results index PROJECT` lists the formal selections and candidate runs. `results show PROJECT RUN` verifies the recorded inputs' code snapshots, Protocol and output files. Historical inputs are located by the data references in the manifest.

`results history PROJECT --purpose primary` reads the sequence of human adoptions and review findings, including their exact run and file selections.
