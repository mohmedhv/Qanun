"""One table for the graph: relation type x verification status x count (teacher's request, week 3 return).

Run:  python -m src.graph.graph_table            (prints the tables, Markdown)
      python -m src.graph.graph_table --out docs/graph_table.md
Reads data/graph/nodes.csv and data/graph/edges.csv (written by `python -m src.graph.build_graph`).
The counts add up to the number of rows of the CSV files; the script stops if they do not.
"""
import argparse
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def tables(graph_dir: Path) -> str:
    with (graph_dir / "nodes.csv").open(encoding="utf-8", newline="") as f:
        nodes = list(csv.DictReader(f))
    with (graph_dir / "edges.csv").open(encoding="utf-8", newline="") as f:
        edges = list(csv.DictReader(f))
    by_entity = Counter(n["entity"] for n in nodes)
    by_pair = Counter((e["relation"], e["status"]) for e in edges)
    assert sum(by_entity.values()) == len(nodes) and sum(by_pair.values()) == len(edges)
    lines = ["| Node type | Count |", "|---|---:|"]
    lines += [f"| {k} | {v} |" for k, v in sorted(by_entity.items())]
    lines += [f"| **Total** | **{len(nodes)}** |", "", "| Relation | Verification status | Count |", "|---|---|---:|"]
    lines += [f"| {r} | {s} | {c} |" for (r, s), c in sorted(by_pair.items())]
    lines += [f"| **Total** | | **{len(edges)}** |"]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--graph-dir", default=str(ROOT / "data/graph"))
    ap.add_argument("--out", help="also write the Markdown to this file")
    a = ap.parse_args()
    text = tables(Path(a.graph_dir))
    print(text)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
