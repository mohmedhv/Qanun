"""Explain deterministic P3 facts with source-bound wording and citations."""
import json

from src.rag.llm_cache import generate_cached

SYSTEM = (
    "Présente le bloc FACTS établi par P3. Pour expliquer la décision, choisis un ordre "
    "pour toutes les notes fournies et, si utile, un paragraphe source entier. Réponds "
    'uniquement en JSON : {"notes": [numéros], "extrait": numéro_ou_null}. '
    "Les références sont déjà rattachées aux faits. N’ajoute pas de conclusion juridique."
)


def _notes(facts):
    if facts["status"] == "refused":
        return []
    if facts["kind"] == "instrument":
        return ["Ce document expose la lecture de l’administration."]
    if facts["kind"] == "conflict":
        return [f"{t['text_id']} — {t['role']}, rang {t['rank']}, "
                f"publication au JO : {t['jo_date'] or 'date non renseignée'}." for t in facts["texts"]]
    if facts["status"] in ("in_force", "interpretation_only"):
        end = facts["valid_to"] or "fin non renseignée"
        return [f"Intervalle enregistré : {facts['valid_from']} à {end}."]
    if facts["status"] == "repealed" and facts["valid_to"]:
        return [f"Dernier jour de validité enregistré : {facts['valid_to']}."]
    return []


def explain_facts(question, facts, *, dry_run=False, config=None):
    notes = _notes(facts)
    excerpts = [p.strip() for p in (facts.get("wording") or "").splitlines() if p.strip()]
    payload = {"question": question, "FACTS": {k: v for k, v in facts.items() if k != "wording"},
               "notes": dict(enumerate(notes, 1)), "extraits": dict(enumerate(excerpts, 1))}
    prompt = json.dumps(payload, ensure_ascii=False)
    order = list(range(1, len(notes) + 1))
    excerpt = 1 if excerpts else None
    if facts["status"] != "refused" and not dry_run and (notes or excerpts):
        response = generate_cached(prompt, model_name="openai/gpt-oss-120b", system_instruction=SYSTEM, config=config)
        try:
            plan = json.loads(response)
        except (ValueError, TypeError):
            plan = None
        if isinstance(plan, dict):
            proposed = plan.get("notes")
            if (isinstance(proposed, list) and all(type(i) is int for i in proposed)
                    and sorted(proposed) == order):
                order = proposed
            choice = plan.get("extrait")
            if choice is None or (type(choice) is int and 1 <= choice <= len(excerpts)):
                excerpt = choice
    lines = [facts["decision"]]
    lines.extend(notes[i - 1] for i in order)
    if excerpt is not None:
        lines.append("Texte du corpus : " + excerpts[excerpt - 1])
    for source in facts["citations"]:
        parts = [source["text_id"]]
        if source.get("provision"):
            parts.append(source["provision"])
        if source.get("printed_page"):
            parts.append(f"p. {source['printed_page']}")
        parts.append(source["source_url"])
        lines.append(" — ".join(parts))
    return {"facts": facts, "answer": "\n".join(lines), "cited": [source["text_id"] for source in facts["citations"]],
            "prompt": prompt, "system_prompt": SYSTEM, "retrieved": []}
