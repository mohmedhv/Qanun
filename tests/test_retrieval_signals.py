import pytest
import src.search.search_service as service


def test_hybrid_preserves_relevance_signals(monkeypatch):

    docs = [
        {
            "cite_id": "test-art-1",
            "article_id": "test-art-1",
            "number": "1",
            "text_id": "test-law",
            "chunk_id": "test-art-1",
            "text": "First synthetic article",
        },
        {
            "cite_id": "test-art-2",
            "article_id": "test-art-2",
            "number": "2",
            "text_id": "test-law",
            "chunk_id": "test-art-2",
            "text": "Second synthetic article",
        }
    ]

    class FakeBM25:
        def search(self, question, k):
            return [(docs[0], 8.5)]

    class FakeE5:
        def search(self, question, k):
            return [
                (docs[0], 0.89),
                (docs[1], 0.72),
            ]

    monkeypatch.setenv(
        "JURIDEAZOR_SEARCH_METHOD", "hybrid"
    )

    monkeypatch.setattr(
        service, "load_documents", lambda: docs
    )

    monkeypatch.setattr(
        service,
        "_versioned_documents",
        lambda base, date: base
    )

    monkeypatch.setattr(
        service,
        "_indexes",
        lambda base: (base, FakeBM25())
    )

    monkeypatch.setattr(
        service,
        "_e5_index",
        lambda base: FakeE5()
    )

    results = service.search("synthetic question", k=2)

    assert len(results) == 2

    first, second = results

    assert first["cite_id"] == "test-art-1"
    assert second["cite_id"] == "test-art-2"

    assert first["bm25_score"] == pytest.approx(8.5)
    assert first["semantic_score"] == pytest.approx(0.89)

    assert first["bm25_rank"] == 1
    assert first["semantic_rank"] == 1

    assert second["bm25_score"] is None
    assert second["bm25_rank"] is None

    assert second["semantic_score"] == pytest.approx(0.72)
    assert second["semantic_rank"] == 2

    assert first["score"] == pytest.approx(2 / 61)
    assert second["score"] == pytest.approx(1 / 62)
