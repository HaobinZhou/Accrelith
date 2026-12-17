# Temporary discussions in Obsidian

Use a discussion when the user wants to read an argument in stages, mark individual passages and iterate quickly. It works for research and general projects. A project label groups topics in the vault without registering or migrating a project.

## Write for a reader who may stop after one section

Start with the choice the reader needs to make. Use one `##` heading per question. Explain the options, what each would change, the evidence and any uncertainty. End each section with the specific point that needs feedback. Separate the researcher's words from your recommendation. Keep headings stable and leave unrelated sections unchanged when revising. Verify and cite any scientific claims you introduce as usual.

## Work in the same note

Use the installed project helper. The topic is a pair of readable names such as `Clinic study/Follow-up window`. Supply only the Markdown body through stdin or `--input FILE.md`. A separate copy in the project is unnecessary.

1. Find existing topics with `discussion list`. For a new topic use `discussion start 'Project/Topic'` and give the user its `obsidian_uri`.
2. Run `discussion read 'Project/Topic'` for the current body, SHA-256 and all comments. Use `discussion comments 'Project/Topic'` for the conversation alone. Follow `reply_to` to read the thread. A different `content_sha256` means the comment refers to earlier text. Check the quoted words before acting on it.
3. Answer each requested point with `discussion reply 'Project/Topic' COMMENT_ID` and the answer on stdin, or use `--text 'Answer'`. Target the exact comment or follow-up. Check the returned `reply_to`. Retrying the same answer for the same parent returns the saved reply.
4. When asked to revise, send the complete replacement body to `discussion update 'Project/Topic' --previous SHA256` using the hash from the last read. Re-read after a conflict and reconcile intervening changes. Check the result and incoming comments. Keep using the original link.

The desktop plugin opens **讨论区** from its ribbon or the **打开讨论区** command. **新建讨论** starts a topic. The reader can select text, use **评论本节**, edit the draft and mark sections as read. Reading progress is local to the device. Changed text reopens the affected section.

Command/Ctrl + F focuses the project and topic filter on the board. Inside a draft it opens **查找** for the text or comments. Use Enter and Shift + Enter to move between matches and Escape to close the bar.

Add comments and replies in the right sidebar. In **随文排列**, each conversation follows its passage. Click an underline to select a thread, click again to cycle through overlapping threads, or click a card to highlight the passage. Use the arrows to move between threads. **全部列表** includes whole-document comments and quotes that no longer have a unique match. Use **评论** to reopen the sidebar or show it over a narrow pane. Submit with the save button or Command/Ctrl + Enter.

## Finish or discard

The bound vault holds `Discussions/Project/Topic/讨论稿.md` and its sibling `评论/` folder. The helper keeps one current body. The vault's normal sync, backup and read permissions apply. The optional read-only MCP can see discussion drafts and comments.

If the user chooses an outcome, carry only the agreed part to the appropriate project workflow. A formal Protocol change still needs its own review. Apply the Decision Memory admission test independently. Leave transcripts out of Memory. The **丢弃** button previews the topic and message count, then moves the whole topic to the vault trash upon confirmation. There is no expiry or automatic cleanup.
