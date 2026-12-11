"""Pick Journal officiel issues for the enriched filter sample, using the UpGrowth reference index.

The index (data/processed/jo-ref-index.json) maps a text number such as "91-29" to the issues that publish ("p")
or only mention ("m") it, for 2002-2026. The texts of the knowledge graph all amend or apply Law 90-11, so the issues
that PUBLISH them contain labor-law texts. This script ranks those issues; it does not use the filter's own score.

  python -m src.collect.pick_issues --top 8
Output: a table, data/processed/enriched_issue_candidates.csv and a ready-to-paste downloader command.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "data" / "processed" / "jo-ref-index.json"
NODES = ROOT / "data" / "graph" / "nodes.csv"
REGISTRY = ROOT / "data" / "processed" / "download_registry.csv"
OUT = ROOT / "data" / "processed" / "enriched_issue_candidates.csv"
NUMBER = re.compile(r"(\d{2,4}-\d+)$")


def graph_text_numbers() -> dict[str, str]:
    """text number -> text id, for the Text nodes of the graph (laws, ordinances, decrees)."""
    with NODES.open(encoding="utf-8-sig", newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if r.get("entity") == "Text"]
    found = {}
    for row in rows:
        text_id = row["node_id"].split(":", 1)[-1]
        match = NUMBER.search(text_id)
        if match:
            found[match.group(1)] = text_id
    return found


def downloaded() -> set[tuple[int, int]]:
    if not REGISTRY.exists():
        return set()
    with REGISTRY.open(encoding="utf-8", newline="") as handle:
        return {(int(r["year"]), int(r["number"])) for r in csv.DictReader(handle)}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--top", type=int, default=8, help="how many issues to propose")
    ap.add_argument("--min-year", type=int, default=2002)
    args = ap.parse_args()
    refs = json.loads(INDEX.read_text(encoding="utf-8"))["refs"]
    numbers = graph_text_numbers()
    have = downloaded()
    per_issue: dict[tuple[int, int], list[str]] = collections.defaultdict(list)
    for number, text_id in numbers.items():
        for year, issue, flag in refs.get(number, []):
            if flag == "p" and year >= args.min_year:
                per_issue[(year, issue)].append(text_id)
    ranked = sorted(per_issue.items(), key=lambda kv: (-len(kv[1]), -kv[0][0], kv[0][1]))
    candidates = [(k, v) for k, v in ranked if k not in have][: args.top]
    print(f"{len(numbers)} graph texts with a number; {len(per_issue)} issues publish at least one of them; "
          f"{len(have)} issues already downloaded")
    with OUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["year", "issue", "graph_texts_published", "text_ids"])
        for (year, issue), ids in candidates:
            writer.writerow([year, issue, len(ids), ";".join(sorted(ids))])
            print(f"  {year}:{issue:<4} {len(ids)} graph text(s): {', '.join(sorted(ids))}")
    if candidates:
        options = " ".join(f"--issue {y}:{i}" for (y, i), _ in candidates)
        print("\nDownload them (3 s between requests, registry keeps hashes):")
        print(f"python -m src.collect.downloader --index data/processed/journal-officiel-archive.csv {options}")
    print(f"\nWrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
