# Jurideazor UI V2 — conversational evidence display

Incremental update to V1. No new dependencies, no core retrieval or legal-data changes.

- Complete greetings bypass retrieval and model calls. Mixed greeting/legal questions are still routed to review.
- Recorded temporal metadata is displayed in a readable card. Inline wording requires matching article identity, version record, reference date, source-backed evidence and an explicit no-review-needed flag. Otherwise wording is not rendered inline.
- Technical JSON remains collapsed. Retrieval trace identifies exact lookup rather than assigning a fake score.
- Chat scrolls independently of the composer; existing light/dark theme retained.

This is still evidence-review mode, not final answer generation. The existing P4 evaluator is not the full 30-question RAG benchmark.

Local validation: 12 synthetic API/contract tests, JS syntax check, Chromium simulated API checks (greeting, matching and mismatching evidence, collapsed trace, scroll layout, dark mode, mobile). Actual project integration must be repeated after installing the patch.
