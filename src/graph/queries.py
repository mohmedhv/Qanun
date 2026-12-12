"""Stable helpers to query the knowledge graph (week 4, P2).

Reads data/graph/nodes.csv and edges.csv once. Every function takes an article number
("87 bis", "87-bis", "Art. 87 bis" all work) and returns plain dicts, each with its `status`,
so the RAG chains (P5) can say how reliable each link is.
"""
from __future__ import annotations

import csv
import re
from functools import lru_cache
from pathlib import Path

GRAPH_DIR = Path(__file__).resolve().parents[2] / "data" / "graph"
LAW = "loi-90-11"
CHANGE = ("modifies", "adds", "repeals")
REJECTED = "rejete_revue"      # edges the hand review found wrong: kept in the CSV, never served


@lru_cache(maxsize=1)
def load(graph_dir: str | None = None):
    d = Path(graph_dir) if graph_dir else GRAPH_DIR
    with (d / "nodes.csv").open(encoding="utf-8", newline="") as f:
        nodes = {r["node_id"]: r for r in csv.DictReader(f)}
    with (d / "edges.csv").open(encoding="utf-8", newline="") as f:
        edges = tuple(csv.DictReader(f))
    return nodes, edges


def article_id(number: str) -> str:
    """'Art. 87 bis' / '87-bis' -> 'article:loi-90-11-art-87-bis'."""
    n = re.sub(r"^\s*art(icle)?\.?\s*", "", str(number), flags=re.I)
    n = re.sub(r"[\s\-]+", "-", n.strip().lower())
    return f"article:{LAW}-art-{n}"


def _text_info(nodes: dict, text_id: str, edge: dict) -> dict:
    t = nodes.get(text_id, {})
    return {"text_id": text_id, "label": t.get("label", text_id), "relation": edge["relation"],
            "date_signed": t.get("date_signed", ""), "jo_number": t.get("jo_number", ""),
            "provision": edge.get("provision", ""), "status": edge["status"],
            "source_url": edge.get("source_url", "")}


def _by_date(rows: list[dict]) -> list[dict]:
    return sorted(rows, key=lambda r: (r["date_signed"] or "9999", r["text_id"]))


def texts_modifying(article: str, relations=CHANGE) -> list[dict]:
    """Texts that modified / added / repealed the article, oldest first."""
    nodes, edges = load()
    target = article_id(article)
    return _by_date([_text_info(nodes, e["source"], e) for e in edges
                     if e["target"] == target and e["relation"] in relations
                     and e["source"].startswith("text:")])


def decrees_applying(article: str) -> list[dict]:
    """Decrees / orders listed as applying the article (status tells if checked)."""
    nodes, edges = load()
    target = article_id(article)
    return _by_date([_text_info(nodes, e["source"], e) for e in edges
                     if e["target"] == target and e["relation"] == "applies" and e["status"] != REJECTED])


def versions_of(article: str) -> list[dict]:
    """Versions of the article ordered by valid_from."""
    nodes, edges = load()
    target = article_id(article)
    out = []
    for e in edges:
        if e["target"] == target and e["relation"] == "belongs_to" and e["source"].startswith("version:"):
            v = nodes[e["source"]]
            out.append({"version_id": v["version_id"], "valid_from": v["valid_from"], "valid_to": v["valid_to"],
                        "modifying_text_id": v["modifying_text_id"], "repealing_text_id": v["repealing_text_id"],
                        "status": v["verification_status"], "source_url": v["source_url"]})
    return sorted(out, key=lambda r: (r["valid_from"] or "", r["version_id"]))


def cites(article: str) -> list[dict]:
    """Articles this article refers to."""
    nodes, edges = load()
    src = article_id(article)
    return [{"article_id": e["target"], "label": nodes.get(e["target"], {}).get("label", e["target"]),
             "status": e["status"]} for e in edges if e["source"] == src and e["relation"] == "cites"]


def cited_by(article: str) -> list[dict]:
    """Articles that refer to this article."""
    nodes, edges = load()
    tgt = article_id(article)
    return [{"article_id": e["source"], "label": nodes.get(e["source"], {}).get("label", e["source"]),
             "status": e["status"]} for e in edges if e["target"] == tgt and e["relation"] == "cites"]


def neighbours(article: str) -> dict:
    """Everything around one article, each item with its status."""
    return {"article": article_id(article), "exists": article_id(article) in load()[0],
            "amending_texts": texts_modifying(article), "versions": versions_of(article),
            "application_decrees": decrees_applying(article),
            "cites": cites(article), "cited_by": cited_by(article)}


# ---- multi-step chains -------------------------------------------------------------------
def articles_changed_by(text_id: str) -> list[dict]:
    """Articles that one text modified / added / repealed. text_id like 'decret-legislatif-94-03'."""
    nodes, edges = load()
    src = text_id if text_id.startswith("text:") else f"text:{text_id}"
    return [{"article_id": e["target"], "label": nodes.get(e["target"], {}).get("label", e["target"]),
             "relation": e["relation"], "status": e["status"]}
            for e in edges if e["source"] == src and e["relation"] in CHANGE
            and e["target"].startswith("article:")]


def decrees_for_articles_changed_by(text_id: str) -> list[dict]:
    """Chain: text -> articles it changed -> decrees applying those articles."""
    out = []
    for a in articles_changed_by(text_id):
        for d in decrees_applying(a["article_id"].split("-art-", 1)[1]):
            out.append({"changed_article": a["article_id"], **d})
    return out


# ---- trace subgraph for the UI ----------------------------------------------------------------
def _node(nodes: dict, node_id: str) -> dict:
    n = nodes.get(node_id, {})
    return {"id": node_id, "label": n.get("label") or node_id, "entity": n.get("entity", ""),
            "status": n.get("status") or n.get("verification_status") or "", "source_url": n.get("source_url", "")}


def trace_subgraph(articles, since: str | None = None) -> dict:
    """Small subgraph around one or more articles, ready for the UI to draw.

    Returns {"nodes": [{id, label, entity, status, source_url}], "edges": [{source, target, relation,
    status, provision}], "missing": [article numbers not in the graph]}. Contains the article(s), the texts
    that modified / added / repealed them (only those signed on or after `since`, 'YYYY-MM-DD'), the decrees
    that apply them, their versions, the articles they cite or are cited by, and the concepts they mention.
    Output is sorted, so the same input always gives the same drawing.
    """
    nodes, edges = load()
    wanted = [articles] if isinstance(articles, str) else list(articles)
    ids = {article_id(a): a for a in wanted}
    missing = sorted(a for i, a in ids.items() if i not in nodes)
    keep = {i for i in ids if i in nodes}
    versions = {e["source"] for e in edges
                if e["relation"] == "belongs_to" and e["target"] in keep and e["source"].startswith("version:")}
    around = keep | versions
    out_edges: dict[tuple, dict] = {}
    for e in edges:
        rel, s, t = e["relation"], e["source"], e["target"]
        hit = None
        if e["status"] == REJECTED:
            continue
        if rel in CHANGE + ("applies",) and t in keep and s.startswith("text:"):
            date = nodes.get(s, {}).get("date_signed", "")
            if since and (date or "") < since and rel in CHANGE:
                continue
            hit = (s, t)
        elif rel == "belongs_to" and s in versions:
            hit = (s, t)
        elif rel == "cites" and (s in keep or t in keep):
            hit = (s, t)
        elif rel == "mentions" and s in around:
            hit = (s, t)
        if hit:
            out_edges[(s, t, rel)] = {"source": s, "target": t, "relation": rel, "status": e["status"],
                                      "provision": e.get("provision", "")}
    used = keep | {x for k in out_edges for x in k[:2]}
    return {"nodes": sorted((_node(nodes, i) for i in used), key=lambda n: n["id"]),
            "edges": [out_edges[k] for k in sorted(out_edges)], "missing": missing}


def trace_subgraph_from_chain(result: dict) -> dict:
    """Subgraph for a chain result (src/rag/chain.py run_chain): uses its article and `since` date."""
    rules = result.get("rules") or {}
    if not rules.get("article"):
        return {"nodes": [], "edges": [], "missing": []}
    return trace_subgraph(rules["article"], since=rules.get("since"))


def to_dot(sub: dict) -> str:
    """Graphviz DOT text of a trace subgraph (Streamlit: st.graphviz_chart). Unverified links are dashed."""
    def q(text: str) -> str:
        return '"' + str(text).replace('"', "'") + '"'

    ok = ("verifie", "structural")
    lines = ["digraph trace {", "  rankdir=LR;", "  node [shape=box, fontsize=10];"]
    for n in sub["nodes"]:
        lines.append(f"  {q(n['id'])} [label={q(n['label'])}];")
    for e in sub["edges"]:
        style = "solid" if e["status"].startswith(ok) else "dashed"
        lines.append(f"  {q(e['source'])} -> {q(e['target'])} [label={q(e['relation'] + ' (' + e['status'] + ')')}, "
                     f"style={style}, fontsize=8];")
    lines.append("}")
    return "\n".join(lines)
