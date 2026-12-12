# Qanun

Qanun is a student-built retrieval-augmented assistant for Algerian labor law, starting with Law 90-11. French is the primary data language. The repository contains the collected corpus, article and version data, graph and retrieval engines, P5 reasoning pipeline, and the Jurideazor local demonstration interface. See [final integration audit](docs/FINAL_INTEGRATION_AUDIT.md) and [evaluation status](docs/FINAL_EVALUATION_STATUS.md) for validation and limits.

## Folder map

- `data/raw_pdf/`: original public gazette PDFs (ignored by Git except `.gitkeep`)
- `data/processed/`: extracted text and structured JSON
- `data/db/`: local SQLite database (ignored by Git)
- `src/collect/`, `src/structure/`: collection and article parsing
- `src/versions/`, `src/graph/`, `src/search/`, `src/rag/`, `src/ui/`, `src/common/`: legal versioning, graph, retrieval, answer pipeline, interface, and shared utilities
- `eval/`: retrieval and model evaluation templates
- `docs/`: data contract and team logs

## Jurideazor demonstration interface

With the existing project environment and corpus, install the separate UI dependencies and launch:

```powershell
python -m pip install -r requirements-ui.txt
python -m jurideazor_ui.server
```

Open http://127.0.0.1:8765. See [UI instructions](README_JURIDEAZOR_UI.md) for cache-only operation, explicit live provider permission, and recorded demonstration cases. The P4 evidence view and P5 chain are separate; neither implies independently verified legal advice.

## Setup

Use Python 3.11.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item config.example.yaml config.yaml
python -m src.common.build_all
```

Set your own Groq API key and the teacher-approved model name in the ignored `config.yaml` (block `llm:`), or in environment variables / a local `.env` file: `QANUN_LLM_API_KEY` and `QANUN_LLM_MODEL`.

## Project rules

- The only generative model/API for this project is the teacher-approved Groq model `openai/gpt-oss-120b`. Do not use Gemini or another LLM. Keep the teacher's written approval with the project records.
- Never commit API keys, `.env`, or `config.yaml`.
- Send only public legal texts and questions to the LLM API; do not send personal or confidential information.
- Respect `robots.txt` and applicable site terms when collecting documents. Do not scrape the Ministry of Commerce website.
- Legal durations and other legal values must come from retrieved legal articles, not constants in code.

## Module owners

| module | owner |
|---|---|
|  |  |
|  |  |
|  |  |
|  |  |
|  |  |

## Run

### Construction de la base

Depuis la racine du dépôt, exécuter `python -m src.common.build_all`. La commande suit l'ordre du contrat et sauvegarde d'abord une base existante dans `data/db/qanun.db.bak`. Le chargeur P3 Week 2 est intégré: `src.versions.load_versions`. Voir [le rapport P3 Week 2](docs/P3_WEEK2_DELIVERY.md).

```powershell
streamlit run src/ui/app.py
python -m eval.run_eval
python -m eval.baseline_llm_alone
```

The P4 retrieval and P5 answer-chain evaluation scripts are implemented; the blinded comparison still requires review and recovery of the original condition files. LLM responses are cached for replay without repeat calls (cache folder is git-ignored).

