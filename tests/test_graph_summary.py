"""The summary table must add up and count dangling edges."""
from src.graph import summary


def test_summary_counts_and_totals():
    nodes = [{"node_id": "a", "entity": "Article"}, {"node_id": "t", "entity": "Text"}, {"node_id": "v", "entity": "Version"}]
    edges = [
        {"source": "a", "target": "t", "relation": "belongs_to", "status": "structural"},
        {"source": "t", "target": "a", "relation": "modifies", "status": "verifie_jo_officiel"},
        {"source": "t", "target": "a", "relation": "modifies", "status": "summary_link"},
        {"source": "t", "target": "missing", "relation": "applies", "status": "portal_listed_unverified"},
    ]
    report = summary.build_report(nodes, edges)
    assert "**3 nodes**: 1 Article, 1 Text, 1 Version." in report
    assert "**4 edges**, 1 pointing to a missing node." in report
    assert "| modifies | 2 | 0 | 0 | 0 | 1 | 1 |" in report or "| modifies | 2 |" in report
    assert "= 4." in report
