"""P5 week 4: multi-step chain with a visible trace.

    rules -> graph -> retrieval -> model -> citation check

Each step adds one entry to `trace`: {step, input, output, decision, ms}. The model
receives each article's version status and dates (the Q04 fix) and the facts found
in the graph (amending texts, hierarchy of norms).

No API call unless `run=True`. A dry run builds the prompt and says whether a real
run would be a new call (not in the cache). An out-of-scope question is refused at
the rules step, before any model call.

Run from the repo root:
    python -m src.rag.chain "Quelle était la durée légale du travail par semaine en 1995 ?"
    python -m src.rag.chain --demo             # the 4 demo chains, dry run
    python -m src.rag.chain --demo --run       # real calls (ask first: see docs/api_calls.md)
"""
from __future__ import annotations

import argparse
import json
import re
import time
from datetime import date as calendar_date

from eval.citation_verifier import (article_node, check_citations, check_version_consistency,
                                    verify_graph_citations)
from eval.rag_pipeline import SYSTEM_PROMPT_PATH, applies_on, build_prompt, is_cached
from src.common.config import ROOT, load_config
from src.rag.graph_answer import (REFUSAL, TEXT_ID, article_from_question, current_state, events_for,
                                  load_graph, text_label)
from src.versions.versions import get_version, rank_conflict

CHAINS_DIR = ROOT / "eval" / "chains"
DOC = ROOT / "docs" / "chain_examples.md"
TEXT_PREVIEW = 160

# Rules ------------------------------------------------------------------------
FOREIGN_RE = re.compile(
    r"\b(?:en|au|aux) (?:france|maroc|tunisie|belgique|suisse|canada|espagne|allemagne|"
    r"italie|egypte|égypte|etats-unis|états-unis|royaume-uni)\b|droit (?:français|francais|marocain|tunisien|"
    r"belge|canadien)|code du travail français|code du travail francais", re.IGNORECASE)
YEAR_RE = re.compile(r"\b(?:en|au cours de|pendant l'année|pendant l’année)\s+((?:19|20)\d\d)\b", re.IGNORECASE)
ISO_RE = re.compile(r"\b((?:19|20)\d\d-\d\d-\d\d)\b")
SINCE_RE = re.compile(r"\bdepuis\s+(?:le\s+)?((?:19|20)\d\d(?:-\d\d-\d\d)?)\b", re.IGNORECASE)
LOWER_NORM_RE = re.compile(r"d[ée]cret|arr[êe]t[ée]|circulaire|instruction", re.IGNORECASE)
LOWER_RELATIONS = ("applies",)  # lower-ranked text -> article edges in the graph
# Text type named in the question -> graph node types to check. A generic "décret" leaves out
# décrets législatifs: the corpus instruments 94-03 and 94-09 have legislative rank (see P3 hierarchy).
NAMED_TYPES = [(re.compile(r"d[ée]cret[s]? ex[ée]cutif", re.I), {"decret-executif", "decret_executif"}),
               (re.compile(r"d[ée]cret[s]? l[ée]gislatif", re.I), {"decret-legislatif", "decret_legislatif"}),
               (re.compile(r"d[ée]cret[s]? pr[ée]sidentiel", re.I), {"decret-presidentiel", "decret_presidentiel"}),
               (re.compile(r"arr[êe]t[ée]", re.I), {"arrete", "arrete-ministeriel", "arrete_ministeriel",
                                                    "arrete-interministeriel", "arrete_interministeriel"}),
               (re.compile(r"circulaire|instruction", re.I), {"circulaire", "instruction"}),
               (re.compile(r"d[ée]cret", re.I), {"decret", "decret-executif", "decret_executif",
                                                 "decret-presidentiel", "decret_presidentiel"})]


def named_types(question: str) -> set[str]:
    """Node types of the lower-ranked text the question names (the most specific match)."""
    for pattern, types in NAMED_TYPES:
        if pattern.search(question):
            return types
    return set()


def parse_rules(question: str, date: str | None = None) -> dict:
    """Read the question: article, date, 'depuis <année>', lower-ranked norm, out of scope."""
    article = article_from_question(question)
    since = None
    m = SINCE_RE.search(question)
    if m:
        since = m.group(1) if len(m.group(1)) == 10 else f"{m.group(1)}-01-01"
    question_date = date
    if question_date is None and since is None:
        iso = ISO_RE.search(question)
        year = YEAR_RE.search(question)
        if iso:
            question_date = iso.group(1)
        elif year:
            question_date = f"{year.group(1)}-12-31"  # state of the law at the end of that year
    foreign = FOREIGN_RE.search(question)
    if foreign:
        route = "refuse"
    elif since:
        route = "amended_since"
    elif LOWER_NORM_RE.search(question) and article:
        route = "hierarchy"
    elif question_date:
        route = "dated"
    else:
        route = "plain"
    return {"article": article, "question_date": question_date, "since": since, "route": route,
            "lower_types": sorted(named_types(question)) if route == "hierarchy" else [],
            "out_of_scope_reason": f"droit étranger (« {foreign.group(0)} »)" if foreign else None}


# Graph ------------------------------------------------------------------------
def graph_facts(rules: dict) -> dict:
    """Amending texts after `since`, and the hierarchy check for lower-ranked texts."""
    article = rules["article"]
    out = {"events": [], "lower_texts": [], "rank_conflicts": [], "citations": [], "citations_valid": None}
    if not article:
        return out
    edges, nodes = load_graph()
    events = events_for(article)
    if rules["since"]:
        events = [e for e in events if (e["date_signed"] or e["jo_date"]) >= rules["since"]]
    out["events"] = events
    out["citations"] = [{"text_id": e["text_id"], "article": article, "relation": e["relation"],
                         "provision": e["provision"]} for e in events]
    if rules["route"] == "hierarchy":
        target = article_node(article, TEXT_ID)
        wanted = set(rules.get("lower_types") or [])
        lower = [e for e in edges if e["target"] == target and e["relation"] in LOWER_RELATIONS
                 and e["status"] != "rejete_revue" and nodes.get(e["source"], {}).get("type", "") in wanted]
        out["lower_texts"] = sorted(({"text_id": e["source"].removeprefix("text:"),
                                      "label": text_label(nodes.get(e["source"], {})),
                                      "date_signed": nodes.get(e["source"], {}).get("date_signed", ""),
                                      "relation": e["relation"], "edge_status": e["status"],
                                      "source_url": e["source_url"]} for e in lower),
                                    key=lambda x: x["date_signed"])
        seen_types = set()
        for t in out["lower_texts"]:
            kind = nodes.get(f"text:{t['text_id']}", {}).get("type", t["text_id"])
            if kind in seen_types:
                continue
            seen_types.add(kind)
            res = rank_conflict(t["text_id"], TEXT_ID)
            out["rank_conflicts"].append({"text_a": t["text_id"], "text_b": TEXT_ID, **res})
    if out["citations"]:
        out["citations_valid"] = verify_graph_citations(out["citations"], list(edges))
    return out


def facts_text(rules: dict, graph: dict) -> str:
    """The graph and hierarchy facts, as given to the model."""
    lines = []
    article = rules["article"]
    if article and rules["route"] == "amended_since":
        if graph["events"]:
            for e in graph["events"]:
                lines.append(f"- Depuis le {rules['since']} : {e['label']} ({e['provision']}, signé le "
                             f"{e['date_signed']}, {e['jo_number']} du {e['jo_date']}) — relation « {e['relation']} » "
                             f"avec l'article {article} — statut du lien : {e['edge_status']}.")
        else:
            lines.append(f"- Le graphe ne contient aucun texte qui a modifié, abrogé ou ajouté l'article "
                         f"{article} depuis le {rules['since']}.")
    if rules["route"] == "hierarchy":
        texts = ", ".join(f"{t['label']} ({t['date_signed']})" for t in graph["lower_texts"][:6])
        more = len(graph["lower_texts"]) - 6
        if graph["lower_texts"]:
            lines.append(f"- Textes d'application liés à l'article {article} dans le graphe ({len(graph['lower_texts'])}) : "
                         f"{texts}{f' et {more} autres' if more > 0 else ''}. Statut de ces liens : "
                         f"{', '.join(sorted({t['edge_status'] for t in graph['lower_texts']}))} "
                         "(non vérifiés au JO). Leur texte n'est pas dans le corpus.")
        else:
            lines.append(f"- Le graphe ne contient aucun texte de ce type lié à l'article {article}.")
        for c in graph["rank_conflicts"]:
            lines.append(f"- Hiérarchie des normes (rank_conflict, P3) : {c['explanation']} "
                         f"Règle : {c['rule']}. Texte qui prévaut : {c['prevailing_text']}.")
    if article:
        state = current_state(article)
        if state["tracked"]:
            now = (f"en vigueur aujourd'hui (version {state['version_number']} depuis le {state['valid_from']})"
                   if state["in_force"] else "plus en vigueur aujourd'hui (abrogé)")
            lines.append(f"- Selon les versions P3, l'article {article} est {now}.")
    return "\n".join(lines)


# Retrieval --------------------------------------------------------------------
def _search(question: str, date: str | None, k: int = 5) -> list:
    from src.search.search_service import search  # heavy import: only when needed
    return search(question, date=date, k=k)


def retrieve(question: str, rules: dict, search_fn=_search, k: int = 5) -> tuple[list, dict]:
    """P4 search, plus the named article's P3 version when search missed it."""
    found = search_fn(question, rules["question_date"], k)
    info = {"search_numbers": [a.get("number") for a in found], "forced": None}
    article = rules["article"]
    if article and article not in {str(a.get("number")) for a in found}:
        version = get_version(TEXT_ID, article, rules["question_date"])
        if version and str(version.get("content") or "").strip():
            found = found + [{
                "number": article, "text_id": version.get("text_id") or TEXT_ID,
                "article_id": version.get("article_id"), "text": str(version["content"]).strip(),
                "version_id": version.get("version_id"), "valid_from": version.get("valid_from"),
                "valid_to": version.get("valid_to"), "version_status": version.get("status"),
                "modifying_text_id": version.get("modifying_text_id"),
                "repealing_text_id": version.get("repealing_text_id"),
                "source_url": version.get("source_url"), "method": "p3_get_version"}]
            info["forced"] = f"article {article}, version {version.get('version_number')} (get_version)"
        else:
            info["forced"] = f"article {article}: no P3 version on that date"
    return found, info


# Chain ------------------------------------------------------------------------
def _refusal_text(reason: str) -> str:
    return (f"(a) RÉPONSE COURTE\n{REFUSAL}\n\n(b) EXPLICATION SIMPLE\n{reason}\n\n(c) ARTICLES CITÉS\nAucun.\n\n"
            "(d) CONFIANCE ET LIMITES\nNiveau de confiance : élevé.\nLimites : le corpus ne couvre que le droit "
            "du travail algérien (loi n° 90-11 et ses textes modificatifs) ; le système informe et ne remplace pas un avocat.")


def _step(trace: list, name: str, started: float, inp, out, decision: str) -> None:
    trace.append({"step": name, "input": inp, "output": out, "decision": decision,
                  "ms": round((time.perf_counter() - started) * 1000, 1)})


def _preview(articles: list, question_date: str | None) -> list:
    return [{"number": a.get("number"), "version_id": a.get("version_id"), "valid_from": a.get("valid_from"),
             "valid_to": a.get("valid_to"), "version_status": a.get("version_status", "provisional_p2"),
             "applies_on_question_date": applies_on(a, question_date), "method": a.get("method"),
             "text": str(a.get("text", ""))[:TEXT_PREVIEW]} for a in articles]


def run_chain(question: str, date: str | None = None, run: bool = False, llm=None,
              search_fn=_search, config: dict | None = None) -> dict:
    """Run the 5 steps. `run=False` (default) never calls the API."""
    trace = []

    t = time.perf_counter()
    rules = parse_rules(question, date)
    if rules["route"] == "refuse":
        _step(trace, "1 rules", t, {"question": question, "date": date}, rules,
              f"refus avant le modèle : {rules['out_of_scope_reason']}")
        text = _refusal_text(f"La question porte sur un {rules['out_of_scope_reason']}, hors du corpus.")
        return {"question": question, "rules": rules, "refused": True, "answer": text, "prompt": None,
                "api_calls": 0, "new_call_needed": False, "trace": trace,
                "skipped": ["2 graph", "3 retrieval", "4 model", "5 citation check"]}
    _step(trace, "1 rules", t, {"question": question, "date": date}, rules, f"route = {rules['route']}")

    t = time.perf_counter()
    graph = graph_facts(rules)
    facts = facts_text(rules, graph)
    _step(trace, "2 graph", t, {"article": rules["article"], "since": rules["since"]},
          {"events": [{k: e[k] for k in ("label", "provision", "relation", "date_signed", "edge_status")}
                      for e in graph["events"]],
           "lower_texts": len(graph["lower_texts"]), "rank_conflicts": graph["rank_conflicts"],
           "graph_citations_valid": graph["citations_valid"], "facts_for_model": facts},
          f"{len(graph['events'])} événement(s), {len(graph['rank_conflicts'])} contrôle(s) de hiérarchie")

    t = time.perf_counter()
    retrieved, info = retrieve(question, rules, search_fn)
    _step(trace, "3 retrieval", t, {"question": question, "date": rules["question_date"]},
          {**info, "articles": _preview(retrieved, rules["question_date"])},
          f"{len(retrieved)} article(s) pour le modèle")
    if not retrieved:
        text = _refusal_text("Aucun article du corpus n'a été retrouvé pour cette question.")
        return {"question": question, "rules": rules, "refused": True, "answer": text, "prompt": None,
                "api_calls": 0, "new_call_needed": False, "trace": trace, "skipped": ["4 model", "5 citation check"]}

    t = time.perf_counter()
    config = config or load_config()
    system_prompt = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")
    prompt = build_prompt(question, retrieved, with_versions=True,
                          question_date=rules["question_date"], facts=facts)
    model = config["llm"]["model"]
    cached = is_cached(model, system_prompt, prompt, config)
    answer, calls = None, 0
    if run:
        if llm is None:
            from src.rag.llm_cache import generate_cached as llm
        answer = llm(prompt, system_instruction=system_prompt, config=config)
        calls = 0 if cached else 1
    elif cached:
        from src.rag.llm_cache import generate_cached
        answer = generate_cached(prompt, system_instruction=system_prompt, config=config)  # read from disk
    decision = ("réponse lue dans le cache (0 appel)" if cached and answer is not None
                else "1 appel API" if calls else "dry run : prompt construit, aucun appel (nouvel appel nécessaire)")
    _step(trace, "4 model", t, {"model": model, "prompt_chars": len(prompt), "cached": cached},
          {"answer_chars": len(answer) if answer else 0}, decision)

    if answer is None:
        return {"question": question, "rules": rules, "refused": False, "answer": None, "prompt": prompt,
                "api_calls": 0, "new_call_needed": not cached, "trace": trace, "skipped": ["5 citation check"]}

    t = time.perf_counter()
    provisions = [e["provision"] for e in graph["events"]]
    cit = check_citations(answer, retrieved, graph_provisions=provisions)
    ver = check_version_consistency(answer, retrieved, rules["question_date"])
    final, post = postprocess(answer, rules, graph)
    changes = [k for k in ("rank_sentence_added", "confidence_capped") if post[k]]
    _step(trace, "5 citation check", t, {"cited": cit["cited"], "graph_provisions": provisions},
          {"citations": cit, "versions": ver, "graph_citations_valid": graph["citations_valid"],
           "post_processing": post},
          ("valide" if cit["valid"] and ver["valid"] else "à revoir")
          + (f" ; réponse complétée par le code : {', '.join(changes)}" if changes else ""))
    return {"question": question, "rules": rules, "refused": cit["refusal"] and not cit["cited"],
            "answer": final, "model_answer": answer, "prompt": prompt, "api_calls": calls,
            "new_call_needed": False, "citations_valid": cit["valid"], "versions_valid": ver["valid"],
            "trace": trace}


# Post-processing (step 5): done by code, not by the model ------------------------
VERIFIED = "verifie_jo_officiel"
CONFIDENCE_RE = re.compile(r"(niveau de confiance\W*?)(élevé|elevé|eleve|moyen)", re.IGNORECASE)
SECTION_D_RE = re.compile(r"^.*\(d\)\s*CONFIANCE", re.IGNORECASE | re.MULTILINE)
CAP_NOTE = "(plafonné à « faible » par le contrôle automatique : liens du graphe non vérifiés au JO officiel)"
TYPE_FR = {"loi": "la loi", "ordonnance": "l'ordonnance", "decret_executif": "un décret exécutif",
           "decret_legislatif": "un décret législatif", "decret_presidentiel": "un décret présidentiel",
           "decret": "un décret", "arrete": "un arrêté", "circulaire": "une circulaire"}


def rank_sentence(conflict: dict, article: str) -> str:
    """One sentence stating the rank_conflict result."""
    if conflict["rule"] != "lex_superior":
        return f"Hiérarchie des normes (contrôle automatique, rank_conflict) : {conflict['explanation']}"
    a_wins = conflict["winner"] == "text_a"
    win_id, win_type, win_rank = ((conflict["text_a"], conflict["type_a"], conflict["rank_a"]) if a_wins
                                  else (conflict["text_b"], conflict["type_b"], conflict["rank_b"]))
    lose_type, lose_rank = ((conflict["type_b"], conflict["rank_b"]) if a_wins
                            else (conflict["type_a"], conflict["rank_a"]))
    winner = "la loi n° 90-11" if win_id == TEXT_ID else f"{TYPE_FR.get(win_type, win_type)} ({win_id})"
    loser = TYPE_FR.get(lose_type, lose_type)
    return (f"Hiérarchie des normes (contrôle automatique, rank_conflict) : {winner} (rang {win_rank}) prévaut sur "
            f"{loser} (rang {lose_rank}), selon le principe de la norme supérieure ; {loser} ne peut donc pas "
            f"déroger à l'article {article}.")


def unverified_edges(graph: dict) -> list[str]:
    """Graph links used in the answer that are not verified in the official JO."""
    used = [(e["label"], e["edge_status"]) for e in graph["events"]]
    used += [(t["label"], t["edge_status"]) for t in graph["lower_texts"]]
    return sorted({f"{label} ({status})" for label, status in used if status != VERIFIED})


def postprocess(answer: str, rules: dict, graph: dict) -> tuple[str, dict]:
    """(1) add the rank_conflict result as a sentence; (2) cap the confidence at 'faible'
    when a graph link used is not verified. The model's own answer is kept apart."""
    info = {"rank_sentence_added": None, "confidence_capped": None}
    text = answer
    sentences = [rank_sentence(c, rules["article"]) for c in graph["rank_conflicts"]]
    if sentences:
        block = "\n".join(sentences)
        m = SECTION_D_RE.search(text)
        text = f"{text[:m.start()]}{block}\n\n{text[m.start():]}" if m else f"{text}\n\n{block}"
        info["rank_sentence_added"] = block
    unverified = unverified_edges(graph)
    if unverified:
        m = CONFIDENCE_RE.search(text)
        if m:
            end_of_line = text.find("\n", m.end())
            end_of_line = len(text) if end_of_line == -1 else end_of_line
            rest = text[m.end(2):end_of_line]
            trailing = rest[len(rest.rstrip()):]  # keep a markdown line break ("  ") at the end
            text = text[:m.start(2)] + "faible" + rest.rstrip() + f" {CAP_NOTE}" + trailing + text[end_of_line:]
            info["confidence_capped"] = {"from": m.group(2), "to": "faible", "unverified_links": unverified}
        elif not re.search(r"niveau de confiance\W*faible", text, re.IGNORECASE):
            text = f"{text}\n\nNiveau de confiance : faible {CAP_NOTE}."
            info["confidence_capped"] = {"from": None, "to": "faible", "unverified_links": unverified}
    return text, info


# Demo -------------------------------------------------------------------------
DEMO = [
    ("C1_dated", "Quelle était la durée légale du travail par semaine en 1995 ?"),
    ("C2_amended_since", "L'article 73-4 a-t-il été modifié depuis 1995 ?"),
    ("C3_hierarchy", "Un décret exécutif peut-il fixer le SNMG autrement que l'article 87 de la loi 90-11 ?"),
    ("C4_refusal", "Quel est le préavis de démission en France ?"),
]


def render(chain_id: str, res: dict) -> str:
    out = [f"## {chain_id}: {res['question']}", ""]
    for s in res["trace"]:
        out.append(f"**{s['step']}** ({s['ms']} ms): {s['decision']}")
        out.append("```json")
        out.append(json.dumps(s["output"], ensure_ascii=False, indent=1, default=str)[:3000])
        out.append("```")
    for skipped in res.get("skipped", []):
        out.append(f"**{skipped}**: not run")
    out.append("")
    out.append("**Final answer**" + ("" if res["answer"] else " (not generated: dry run)")
               + (" (the model's answer, plus the lines step 5 added; the model's own answer is "
                  "`model_answer` in the JSON)" if res.get("answer") and res.get("model_answer") != res["answer"] else ""))
    if res["answer"]:
        out += ["", "```text", res["answer"], "```"]
    if chain_id in NOTES:
        out += ["", f"**Reviewer note (Maram):** {NOTES[chain_id]}"]
    out.append("")
    return "\n".join(out)


NOTES = {
    "C2_amended_since": (
        "Small heading slip, not fixed (the prompt stays unchanged). In (c) the model puts ord. 96-21 under the "
        "heading « FAITS VÉRIFIÉS (hiérarchie des normes) ». Ord. 96-21 is the amending text, not a hierarchy fact. "
        "The content is right: modified by ord. 96-21 Art. 9, current version since 1996-07-12. Its « art. 9 » is now "
        "accepted by the verifier as a provision from the graph facts (`graph_provision`), not reported as invented."),
    "C3_hierarchy": (
        "The model answered « élevé » and didn't state the hierarchy rule. The prompt wasn't changed. Step 5 (code) "
        "added the rank_conflict sentence and capped the confidence at « faible » because the décret exécutif links "
        "are `portal_listed_unverified`. See `post_processing` in the trace."),
}


def demo(run: bool = False) -> list[dict]:
    CHAINS_DIR.mkdir(parents=True, exist_ok=True)
    results, md = [], ["# Multi-step chain: 4 examples with their trace (P5, week 4)", "",
                       "Generated by `python -m src.rag.chain --demo" + (" --run`." if run else
                       "`. Answers are read from the LLM cache (no API call); they come from the 3 calls of 2026-12-04."),
                       f"Date: {calendar_date.today().isoformat()}. Steps: rules → graph → retrieval → model → citation check.", ""]
    for chain_id, question in DEMO:
        res = run_chain(question, run=run)
        res["chain_id"] = chain_id
        results.append(res)
        (CHAINS_DIR / f"{chain_id}.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        md.append(render(chain_id, res))
    DOC.write_text("\n".join(md), encoding="utf-8")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("question", nargs="?")
    parser.add_argument("--date")
    parser.add_argument("--run", action="store_true", help="make the API call if not cached (ask first)")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    if args.demo:
        res = demo(run=args.run)
        new = sum(r["new_call_needed"] for r in res)
        made = sum(r["api_calls"] for r in res)
        print(f"{len(res)} chains; {made} API call(s) made; {new} new call(s) still needed. Wrote {DOC}")
    else:
        res = run_chain(args.question or DEMO[0][1], date=args.date, run=args.run)
        for s in res["trace"]:
            print(f"[{s['step']}] {s['decision']}")
        print(res["answer"] or f"(dry run) new call needed: {res['new_call_needed']}\n\n{res['prompt']}")
