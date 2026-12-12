# Jurideazor UI V2.2 — Conversation history

A small presentation-only enhancement for the live demonstration. It does not change the retrieval or answer pipeline, benchmark, corpus, database or API keys. Includes the V2 evidence improvements for compatibility with V1.

- New conversation, automatically titled conversations, search by question/title, restore, delete individually, clear all.
- History is kept in page memory by default. Opt in to **Save on this device** to persist questions and returned evidence in browser localStorage; storage is not encrypted. Opting out removes the saved copy but retains the current page's conversations. Clearing history removes all conversations in that browser tab and the saved copy. Do not store personal/confidential information. Use one browser tab during the demo.
- Limits: 20 conversations and 30 successful turns per conversation; delete a conversation or start a new one at the relevant limit. Failed requests are not saved. Storage errors are shown instead of claiming persistence.
- Saved results are snapshots of the original query and corpus, not live legal conclusions. Opening a source can read the current corpus; rerun the question for a fresh review. No previous message is sent to the backend for reasoning; each legal query remains independent.

## Verification
- Existing UI Python contract suite: 12 passed with synthetic fixtures.
- JavaScript syntax: passed.
- Chromium simulated DOM interactions using mocked fetch and storage: opt-in/off, two conversations, restore, date retention, filter, switching without new requests, deletion, clear, dark mode and mobile layout. No JavaScript errors. Actual HTTP/file navigation was blocked by the test environment; real localStorage persistence across browser refresh and full backend integration must be verified on the user's machine.

## Manual check
1. Launch `python -m jurideazor_ui.server` on localhost.
2. With saving off, send `hi`; start a new conversation and ask a French legal query.
3. Enable saving; refresh; restore both conversations, verify original date/citations and no new search on restore.
4. Filter by title, delete one conversation, toggle dark mode, clear all, disable saving and refresh.
5. Run the existing Python regression tests. Do not claim the complete shared RAG pipeline has been verified merely from these UI tests.

AI disclosure: ChatGPT generated the UI and synthetic tests (Vibe Coding). Team member reviews, tests and integrates the changes; record actual usage in the shared AI usage log. No additional model used in this runtime.
