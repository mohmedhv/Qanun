# AI usage log

Project LLM: Groq, model `openai/gpt-oss-120b`. The teacher's written return dated 2026-11-21 reiterates that this model was confirmed in week 1 for every team. Keep that return with the course records. No Gemini result is used or reported; any Gemini output would not be comparable and is not part of the project.

| member | tool | purpose | date |
|---|---|---|---|
| Maram | Groq (`openai/gpt-oss-120b`) | LLM-alone baseline on the first 10 questions (first run, not recorded locally) | 2026-11-13 |
| Maram | Groq (`openai/gpt-oss-120b`) | RAG pipeline test on 1 question (1 call) | 2026-11-21 |
| Maram | Groq (`openai/gpt-oss-120b`) | LLM-alone baseline rerun with "En droit algérien" (10 calls); answers scored by hand | 2026-11-26 |
| Maram | Groq (`openai/gpt-oss-120b`) | Extraction of hard amendment cases (9 calls); output labelled `extraction_method = llm`, `à vérifier`. See `docs/llm_extraction.md` | 2026-11-26 |
| Maram | Groq (`openai/gpt-oss-120b`) | Extraction rerun on P3's new data (2 calls; 8 from the cache) | 2026-11-27 |
| Maram | Groq (`openai/gpt-oss-120b`) | RAG run on the 10 questions (10 calls); answers scored by hand | 2026-11-27 |
| Maram | Claude Code (coding assistant) | Help writing and checking the P5 scripts (rag_pipeline fixes, baseline, extraction, scoring) and these docs; every result was reviewed by Maram | 2026-11-26 |
| Maram | Groq (`openai/gpt-oss-120b`) | Multi-step chain demo, 3 questions (3 calls; the refusal makes none). Answers checked by Maram before commit. See `docs/chain_examples.md` | 2026-12-04 |
| Maram | Claude Code (coding assistant) | Week 4: multi-step chain (`src/rag/chain.py`) and its tests, update of the 2 stale graph-answer tests, comparison script and blank scoring sheet, these docs. Claude Code ran the 3 Groq calls of the chain demo only after Maram approved them, and scored no answer; every result was reviewed by Maram | 2026-12-04 |
| Ikram (P2) | Claude (Anthropic) through Claude Code, model `claude-sonnet-5-5` (Claude Sonnet 5.5; the model that actually answered a turn can differ) | Weeks 1-2: splitter, chunking, amendment parser, OCR and noisy-text scripts. Week 3: graph builder (`src/graph/build_graph.py`), graph table, comparison of the base with the official JO, reports. Week 4: graph query helpers (`queries.py`), review sheet and its apply script. Week 5: trace subgraph for the UI. Every result was run and reviewed by Ikram. P2 made no Groq call and gave no private text or API key to the assistant. | 2026-11-13 to 2026-12-11 |
| P4 (member not recorded) | Codex (exact model not recorded) | Historical AI-assisted documentary review of five legal references; not independent human sign-off | 2026-11-25 |
| P4 (member not recorded) | ChatGPT (exact model not recorded) | Assistance with integration debugging, evaluation, regression tests, graph deduplication, multi-text retrieval, relevance signals and documentation. Commands executed locally by the project member | 2026-12-11 |
| Mohcene (P3) | OpenAI Codex (GPT-6) | Compared flagged wording and Q008 with official pages, traced source and data changes, checked legislative rank and SNMG terminology, documented the confidence rule, updated code and ran offline tests. Human second review is recorded separately. | 2026-12-10 |
| Mohamed (P1) | Claude (claude.ai / Claude Code) | Exact model and tasks could not be recovered by the project lead; `claude-sonnet-5-5` was only a configured-model label and is not confirmed as the model used. Keep this entry unverified. | 2026-12-10 |
| Mohamed (P1) | Codex | GPT-6 — fusion de origin/p4-week4; suite pytest et ajout d'un test fixture; gel des questions indépendantes; support du script d'évaluation et documentation (exécution E5 bloquée) | 2026-12-10 |
| system component | Groq (`openai/gpt-oss-120b`) | 61 provider calls logged: 35 historical calls plus 26 for the 10-question independent comparison. | 2026-12-12 |
| Hiouel Mohamed (project lead) | OpenAI Codex (GPT-6) | Aligned the frozen comparison to LLM alone, Hybrid, and P4 Hybrid + graph; corrected duplicate-prompt call counting; prepared filter labels and handoff; generated the blinded scoring sheet and did not score it. | 2026-12-12 |
| P4 / UI | ChatGPT (GPT-6.2) | Vibe coding: Jurideazor HTML/CSS/JS and FastAPI interface, local conversation history, presentation adapter for existing P5 chain and recorded comparisons, review of archived main, inventory validation fix, integration tests and documentation. No generative provider calls were made in the assistant validation; team review and live demonstration validation remain required. | 2026-12-12 |
| Assia Dib (P4) | ChatGPT (GPT-6.2) | AI-assisted five-document filter recheck and 30-answer blinded scoring draft (five interactive scores and 25 AI-proposed scores). Not independent human-only scoring. No condition key opened by assistant; 19 source flags pending and IQ10 unresolved. Final UI overlay and offline tests. | 2026-12-12 |
