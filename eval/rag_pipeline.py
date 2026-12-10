"""P5 RAG pipeline: P4 search -> Groq (cached) -> citation check.

Run from the repository root:
    python -m eval.rag_pipeline                  # one demo question
    python -m eval.rag_pipeline --batch          # every question in eval/questions.csv
    python -m eval.rag_pipeline --batch --dry-run   # build prompts only, no API call
"""
import argparse
import csv
import hashlib
import json
import re
from datetime import date

from eval.citation_verifier import extract_citations, verify_citations
from src.common.config import ROOT, load_config, resolve_path
from src.rag.llm_cache import generate_cached
from src.search.search_service import search
from src.rag.rule_answer import explain_facts
from src.versions.rules import REFUSAL, article_facts, circular_facts, conflict_facts, unsupported_request

SYSTEM_PROMPT_PATH = ROOT / "prompts" / "system_prompt.txt"
QUESTIONS = ROOT / "eval" / "questions.csv"
OUTPUT = ROOT / "eval" / "rag_answers.csv"  # eval/results/ is git-ignored


STATUS_FR = {"in_force": "en vigueur", "replaced": "remplacée par une version plus récente",
             "repealed": "abrogée", "historical_repeal_documented": "abrogation documentée (dates non suivies par P3)",
             "provisional_p2": "texte d'origine non suivi par P3 (dates de validité inconnues)"}


def applies_on(art: dict, on_date: str | None) -> bool | None:
    """Is this article version valid on the date? None when the version has no dates."""
    start, end = art.get("valid_from"), art.get("valid_to")
    if not start:
        return None
    if on_date is None:
        on_date = date.today().isoformat()
    return start <= on_date and (not end or on_date <= end)


def version_line(art: dict, question_date: str | None = None) -> str:
    """One header line with the version status and dates of a retrieved article (Q04 fix)."""
    status = art.get("version_status") or "provisional_p2"
    parts = [f"statut aujourd’hui de cette version : {STATUS_FR.get(status, status)}"]
    if art.get("valid_from"):
        parts.append(f"valable du {art['valid_from']} au {art.get('valid_to') or 'aujourd’hui (pas de date de fin)'}")
        ok = applies_on(art, question_date)
        when = f"le {question_date}" if question_date else "aujourd'hui"
        parts.append(f"applicable {when} : {'oui' if ok else 'non'}")
    if art.get("modifying_text_id") and art.get("modifying_text_id") != art.get("text_id"):
        parts.append(f"rédaction issue de {art['modifying_text_id']}")
    if art.get("repealing_text_id"):
        parts.append(f"abrogé par {art['repealing_text_id']}")
    return " | ".join(parts)


def build_prompt(question: str, retrieved_articles: list, with_versions: bool = False,
                 question_date: str | None = None, facts: str = "") -> str:
    """Prompt sent to the model.

    with_versions=False is the week-3 prompt, byte for byte (plain RAG, cached answers).
    with_versions=True adds each article's version status and dates, the question date
    and the graph/hierarchy facts (week 4 chain, Q04 fix).
    """
    context = ""
    for art in retrieved_articles:
        # P4 returns the article number in the "number" field (data contract).
        art_num = art.get("number", "Inconnu")
        text_id = art.get("text_id", "")
        if with_versions:
            context += (f"--- Article {art_num} ({text_id}) ---\n[{version_line(art, question_date)}]\n"
                        f"{art.get('text', '')}\n\n")
        else:
            context += f"--- Article {art_num} ({text_id}) ---\n{art.get('text', '')}\n\n"
    if not with_versions:
        return f"CONTEXTE (Articles de loi) :\n{context}\n\nQUESTION :\n{question}"
    when = (f"DATE DE LA QUESTION : {question_date} (réponds selon les versions applicables à cette date)"
            if question_date else "DATE DE LA QUESTION : aujourd'hui (ne présente comme en vigueur qu'une version applicable aujourd'hui)")
    facts_block = f"FAITS VÉRIFIÉS (graphe des textes et hiérarchie des normes) :\n{facts}\n\n" if facts else ""
    return (f"CONTEXTE (Articles de loi) :\n{context}\n{facts_block}{when}\n\nQUESTION :\n{question}")


# Only route unambiguous temporal lookups. Substantive search remains P4/P5's path.
VERSION_QUESTION = re.compile(
    r"(?:quelle (?:est |était )?(?:la )?version|version) "
    r"(?:en vigueur )?(?:de )?(?:l['’])?(?:article|art\.)\s*"
    r"(?P<number>\d+(?:\s*(?:bis|ter)(?:\s+\d+)?)?(?:-\d+)?)"
    r"(?: de la loi (?:n° ?)?(?P<law>\d+-\d+))?(?: (?:au|le) (?P<day>\d{4}-\d{2}-\d{2}))?\s*[?]?\s*",
    re.IGNORECASE,
)


def _p3_lookup(question, date, config, dry_run, article, conflict):
    """Resolve only a specified target or an unambiguous corpus lookup."""
    if article is not None and conflict is not None:
        raise ValueError("Choose an article lookup or a two-text conflict.")
    if article is None and conflict is None:
        circular = re.fullmatch(r"(?:statut de la )?(circulaire-[a-z0-9-]+)\s*[?]?", question.strip(), re.I)
        if circular and date is None:
            return explain_facts(question, circular_facts(circular[1].lower()), dry_run=dry_run, config=config)
        match = VERSION_QUESTION.fullmatch(question.strip())
        if match:
            article = ("loi-" + (match["law"] or "90-11"), match["number"].lower())
            if date and match["day"] and date != match["day"]:
                raise ValueError("Conflicting requested dates.")
            date = date or match["day"]
    if article is not None:
        return explain_facts(question, article_facts(*article, on_date=date), dry_run=dry_run, config=config)
    if conflict is not None:
        if date is not None:
            raise ValueError("A rank comparison alone cannot establish applicability on a date.")
        return explain_facts(question, conflict_facts(*conflict), dry_run=dry_run, config=config)
    return None


def week4_answer(question, date=None, config=None, dry_run=False, *, article=None, conflict=None):
    """P3 public entry. Unsupported requests always receive a deterministic refusal."""
    result = _p3_lookup(question, date, config, dry_run, article, conflict)
    if result is None:
        return explain_facts(question, unsupported_request(), dry_run=dry_run, config=config)
    return result


def rag_answer(question: str, date: str = None, config: dict = None, dry_run: bool = False,
               *, article=None, conflict=None) -> dict:
    """Existing P4/P5 pipeline with P3 decisions for resolved version and conflict requests."""
    result = _p3_lookup(question, date, config, dry_run, article, conflict)
    if result is not None:
        return result
    print(f"\n❓ Question: {question}")
    # Undated by default. A dated search currently returns only P3-tracked articles.
    retrieved_articles = search(question, date=date, k=5)
    print(f"📚 Retrieved {len(retrieved_articles)} articles: {[a.get('number') for a in retrieved_articles]}")

    system_prompt = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")
    final_prompt = build_prompt(question, retrieved_articles)
    result = {"retrieved": retrieved_articles, "prompt": final_prompt, "system_prompt": system_prompt}
    if not retrieved_articles:
        result.update(answer=REFUSAL, cited=[], citations_valid=True)
    if dry_run or not retrieved_articles:
        return result

    config = config or load_config()
    answer = generate_cached(final_prompt, system_instruction=system_prompt, config=config)
    print("🔍 Verifying citations...")
    result.update(answer=answer, cited=extract_citations(answer),
                  citations_valid=verify_citations(answer, retrieved_articles))
    return result


def is_cached(model: str, system_prompt: str, prompt: str, config: dict) -> bool:
    """Same key as src/rag/llm_cache.py: sha256(model + system + prompt)."""
    full = system_prompt + "\n---USER---\n" + prompt
    key = hashlib.sha256(f"{model}::{full}".encode("utf-8")).hexdigest()
    cache_dir = resolve_path(config.get("paths", {}).get("cache", "cache/llm"))
    return (cache_dir / f"{key}.json").exists()


def main(dry_run: bool = False) -> None:
    config = load_config()
    model = config["llm"]["model"]
    with open(QUESTIONS, encoding="utf-8-sig", newline="") as handle:
        questions = list(csv.DictReader(handle))
    rows, new_calls = [], 0
    for q in questions:
        res = rag_answer(str(q["question"]), config=config, dry_run=True)
        cached = is_cached(model, res["system_prompt"], res["prompt"], config)
        new_calls += not cached
        tokens = (len(res["system_prompt"]) + len(res["prompt"])) // 3
        print(f"   {q['question_id']}: ~{tokens} prompt tokens, {'cached' if cached else 'NEW call'}")
        if not dry_run:
            res = rag_answer(str(q["question"]), config=config)
        rows.append({
            "question_id": q["question_id"], "category": q["category"], "question": q["question"],
            "reference_articles": q["reference_articles"], "model": model,
            "retrieved_articles": ";".join(str(a.get("number")) for a in res["retrieved"]),
            "retrieval_method": res["retrieved"][0].get("method", "") if res["retrieved"] else "",
            "rag_answer": res.get("answer", ""),
            "cited_by_model": ";".join(res.get("cited", [])),
            "citations_valid": res.get("citations_valid", ""),
            "is_correct": "", "error_type": "", "notes": "",
        })
    print(f"\n{len(rows)} questions, {new_calls} new API call(s){' (dry run: none made)' if dry_run else ''}")
    if not dry_run:
        with open(OUTPUT, "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch", action="store_true", help="run every question in eval/questions.csv")
    parser.add_argument("--dry-run", action="store_true", help="build prompts only, no API call")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--p3-question", help="Run one question through the standalone P3 rules")
    group.add_argument("--article", metavar="NUMBER", help="P3 version lookup (default text: loi-90-11)")
    group.add_argument("--conflict", nargs=2, metavar=("TEXT_A", "TEXT_B"), help="Compare two corpus instruments")
    parser.add_argument("--text", default="loi-90-11")
    parser.add_argument("--date", metavar="YYYY-MM-DD")
    args = parser.parse_args()
    if args.batch and (args.article or args.conflict or args.date or args.p3_question):
        parser.error("Run a batch or one P3 lookup.")
    if args.date and not (args.article or args.p3_question):
        parser.error("--date requires --article for an explicit lookup.")
    if args.batch:
        main(dry_run=args.dry_run)
    elif args.article or args.conflict or args.p3_question:
        target = (args.text, args.article) if args.article else None
        res = week4_answer(args.p3_question or "Expliquer et citer la décision P3.", date=args.date, article=target,
                         conflict=args.conflict, dry_run=args.dry_run)
        print(json.dumps(res["facts"], ensure_ascii=False, indent=2))
        print(res["answer"])
    else:
        res = rag_answer("Un contrat de travail peut-il être oral ?", dry_run=args.dry_run)
        print(res.get("answer", "(dry run)"))
