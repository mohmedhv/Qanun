"""The single graph table must add up to the CSV files."""
import csv
from pathlib import Path

from src.graph.graph_table import tables

GRAPH = Path(__file__).resolve().parents[1] / "data/graph"


def _rows(name):
    with (GRAPH / name).open(encoding="utf-8", newline="") as f:   # some cells hold several lines
        return list(csv.DictReader(f))


def test_table_totals_match_csv():
    text = tables(GRAPH)
    assert f"**{len(_rows('nodes.csv'))}**" in text
    assert f"**{len(_rows('edges.csv'))}**" in text
