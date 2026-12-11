import src.search.graph_ranker as ranker


def test_graph_neighbor_cannot_hide_original_article(monkeypatch):
    first = {
        "article_id": "test-art-1",
        "cite_id": "test-art-1",
        "text": "First legal article",
        "score": 0.03,
    }

    second = {
        "article_id": "test-art-2",
        "cite_id": "test-art-2",
        "text": "Second legal article",
        "score": 0.02,
    }

    def fake_expand(results, **kwargs):
        seed = results[0]

        if seed["article_id"] == "test-art-1":
            return [
                dict(seed),
                {
                    "graph_node_id": "article:test-art-2",
                    "graph_expanded": True,
                    "relation": "cites",
                },
                {
                    "graph_node_id": "text:test-law",
                    "graph_expanded": True,
                    "relation": "modifies",
                },
            ]

        return [dict(seed)]

    monkeypatch.setattr(
        ranker,
        "expand_with_graph",
        fake_expand
    )

    results = ranker.hybrid_graph_rank(
        [first, second],
        k=3
    )

    citations = [
        r for r in results
        if not r.get("graph_expanded")
    ]

    assert [r["cite_id"] for r in citations] == [
        "test-art-1",
        "test-art-2",
    ]

    assert citations[1]["text"] == "Second legal article"
    assert citations[1]["score"] == 0.02

    assert any(
        r.get("graph_node_id") == "text:test-law"
        for r in results
    )

    ids = [r["result_node_id"] for r in results]
    assert len(ids) == len(set(ids))
    assert len(results) <= 3
