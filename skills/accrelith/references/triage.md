# Investigation interface

Use this interface for a registered Council investigation. Local literature work for a scientific choice belongs with that choice in the Protocol. An explicit external assignment or an existing saved wait uses the [research handoff](research-handoff.md).

An investigation has an I ID and can link existing F IDs with `question_ids`. Create or update it through [local-council.md](local-council.md). `work-index` also lists untargeted external submissions awaiting local assessment; external submission alone does not create a human-review item.

The stored conclusion values are `not_applicable`, `fact_lookup`, `covered`, `single_recommendation`, `parallel_recommendations`, `departure`, `tradeoff`, and `needs_check`. The stored work phases are `triage`, `evidence`, `prepare_review`, `human_review`, and `closed`. Each stage change records its reason, affected scope and completion conditions. A closed investigation retains its earlier reasons and can be reopened.

For source versions use [evidence.md](evidence.md); candidate and review-packet fields are in [review-packet.md](review-packet.md).
