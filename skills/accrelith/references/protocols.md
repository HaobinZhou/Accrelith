# Research Protocols

For a new research project, use one Main Protocol for the scientific question, population, comparator, outcomes, analysis, study-specific validation requirements and intended outputs. At drafting and substantive revision, check the relevant original literature and cite it beside the decision it supports. Discuss uncertain choices and their consequences with the researcher. Ordinary reruns, plotting and implementation repairs use the existing edition.

Resolve the applicable writing standards with the installed helper using `standards resolve PROJECT --kind protocol`. Read the requirements it returns. When the researcher explicitly requests a trial of a new writing standard, use `standards search Protocol --proposed` to find the relevant proposal and apply it to that trial. Check its project and artifact scope. Its global activation remains a separate human decision.

Write the review manuscript in the owning project, using its established location or `Protocol/`. Give the Markdown a reader-facing name. Its YAML header identifies `council_protocol` (stable lowercase ASCII ID) and `protocol_edition` (quoted, human-readable edition). When documenting an existing release, read its original decisions and producing code. Its original confirmation record continues to govern its definitions.

For a `protocol-results` project, use `protocol prepare PROJECT RELATIVE_NOTE`. It archives the exact manuscript and returns the revision and token. In Codex, link the manuscript, explain significant changes and take questions. When the researcher explicitly confirms this edition, use `protocol confirm PROJECT --revision REV --token TOKEN --instruction 'ACTUAL HUMAN WORDS'`. The workbench also supports human confirmation. `protocol current PROJECT` reads the effective edition. An exploration plan uses `--explore Explore/STUDY` and carries the exact parent edition.

## Optional Obsidian review

When the researcher wants to read, annotate or compare editions in Obsidian, use `protocol publish PROJECT RELATIVE_NOTE --project-title 'Reader-facing project name'`. The helper returns the published file, its SHA-256 and the Obsidian link. For a revision, keep the ID, file and project title, read the earlier review copy and its comments, label the next edition, and supply `--previous` with the reviewed hash. An identical retry returns the same publication.

The desktop view renders the article read-only and offers **添加评论**. Comments carry the exact edition, content hash and the chosen section or passage. They live in the bound vault under `Protocols/维护资料/评论/<council_protocol>/`. Use the owning project's review procedure for a comment that changes the scientific definition.

Click **章节历史** beside a heading to see changes between published editions and read that chapter as it appeared in each recorded change. Changed passages render as Markdown with deletions struck through in the earlier text and additions highlighted in the revision. Click a footnote number to read the source cited by that edition. **已删除章节** in the top toolbar opens chapters absent from the edition being read. The publisher keeps the original manuscripts and their edition order under `Protocols/维护资料/历史版本/`. The desktop derives chapter histories from these manuscripts.
