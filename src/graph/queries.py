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
                     if e["target"] == target and e["relation"] == "applies"])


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
