"""Week 4 (P2): build the review sheet for the 41 unchecked edges (20 cites + 21 applies).

For `applies`, the JO issue in the edge URL is checked automatically against
data/processed/jo-ref-index.json ("p" = the decree is published in that issue).
For `cites`, the sheet shows the exact sentence so the reviewer can read it.
The reviewer fills verdict / reviewer / date by hand. Usage: python -m src.graph.review_edges
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "week4" / "graph_edge_review_week4.csv"
COLS = ["source", "target", "relation", "current_status", "jo_check", "context", "source_url",
        "verdict", "evidence", "reviewer", "date"]


def jo_check(source: str, url: str, refs: dict) -> str:
    m = re.search(r"decret-(?:executif|presidentiel|legislatif)-(\d+-\d+)|arrete-(?:interministeriel-)?(\d+-\d+)", source)
    y = re.search(r"/(\d{4})/F\d{4}(\d{3})\.pdf", url, flags=re.I)
    if not (m and y):
        return "no_key_or_url"
    key, year, issue = (m.group(1) or m.group(2)), int(y.group(1)), int(y.group(2))
    hits = refs.get(key, [])
    for ry, ri, kind in hits:
        if (ry, ri) == (year, issue):
            return "published_here" if kind == "p" else "only_mentioned_here"
    return "issue_not_found_for_key" if hits else "key_not_in_index"


def snippet(nodes: dict, e: dict) -> str:
    """~220 characters of the source article around the cited number."""
    text = " ".join(nodes.get(e["source"], {}).get("content", "").split())
    num = e["target"].split("-art-", 1)[1].replace("-", " ")
    m = re.search(r"articles?\s+[^.;]*?\b" + re.escape(num) + r"\b", text, flags=re.I) or re.search(re.escape(num), text)
    if not m:
        return text[:220]
    a = max(0, m.start() - 80)
    return text[a:a + 220]


def main() -> None:
    edges = list(csv.DictReader((ROOT / "data/graph/edges.csv").open(encoding="utf-8", newline="")))
    nodes = {r["node_id"]: r for r in csv.DictReader((ROOT / "data/graph/nodes.csv").open(encoding="utf-8", newline=""))}
    refs = json.loads((ROOT / "data/processed/jo-ref-index.json").read_text(encoding="utf-8"))["refs"]
    rows = []
    for e in edges:
        if e["relation"] == "cites" and e["status"] == "regex_to_check":
            rows.append({"source": e["source"], "target": e["target"], "relation": "cites",
                         "current_status": e["status"], "jo_check": "", "context": snippet(nodes, e),
                         "source_url": e["source_url"]})
        elif e["relation"] == "applies" and e["status"] == "portal_listed_unverified":
            rows.append({"source": e["source"], "target": e["target"], "relation": "applies",
                         "current_status": e["status"], "jo_check": jo_check(e["source"], e["source_url"], refs),
                         "context": e["provision"], "source_url": e["source_url"]})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for r in sorted(rows, key=lambda r: (r["relation"], r["source"], r["target"])):
            w.writerow({c: r.get(c, "") for c in COLS})
    print(f"{len(rows)} edges written to {OUT}")


if __name__ == "__main__":
    main()
