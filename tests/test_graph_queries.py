from src.graph import queries as q


def test_article_id_spellings():
    assert q.article_id("87 bis") == q.article_id("Art. 87-bis") == "article:loi-90-11-art-87-bis"


def test_neighbours_art_12():
    n = q.neighbours("12")
    assert n["exists"]
    assert n["amending_texts"] and all(t["status"] for t in n["amending_texts"])
    dates = [v["valid_from"] for v in n["versions"]]
    assert dates == sorted(dates) and len(dates) >= 2


def test_texts_modifying_oldest_first():
    rows = q.texts_modifying("87 bis")
    assert [r["date_signed"] for r in rows] == sorted(r["date_signed"] for r in rows)


def test_decrees_applying_have_status():
    rows = [d for a in range(1, 160) for d in q.decrees_applying(str(a))]
    assert len(rows) == 11 and all(d["relation"] == "applies" for d in rows)   # 21 edges - 10 rejected by the review
    assert all(d["status"] != "rejete_revue" for d in rows)


def test_rejected_application_decrees_are_not_served():
    numbers = {d["label"] for d in q.decrees_applying("87")}
    assert numbers == {"decret_executif 15-59"} or all("15-59" in n for n in numbers)
    sub = q.trace_subgraph("87")
    assert all(e["status"] != "rejete_revue" for e in sub["edges"])


def test_unknown_article_is_empty_not_crash():
    n = q.neighbours("9999")
    assert not n["exists"] and n["amending_texts"] == [] and n["versions"] == []


def test_chain_text_to_decrees():
    assert q.articles_changed_by("ordonnance-96-21")
    assert isinstance(q.decrees_for_articles_changed_by("ordonnance-96-21"), list)


def test_trace_subgraph_art_87():
    sub = q.trace_subgraph("87")
    ids = {n["id"] for n in sub["nodes"]}
    assert "article:loi-90-11-art-87" in ids and not sub["missing"]
    assert all(e["source"] in ids and e["target"] in ids for e in sub["edges"])
    assert {e["relation"] for e in sub["edges"]} >= {"applies"}
    assert sub == q.trace_subgraph(["87"])          # same input, same output


def test_trace_subgraph_since_filters_old_texts():
    all_changes = [e for e in q.trace_subgraph("73")["edges"] if e["relation"] in q.CHANGE]
    recent = [e for e in q.trace_subgraph("73", since="2000-01-01")["edges"] if e["relation"] in q.CHANGE]
    assert len(recent) < len(all_changes)


def test_trace_subgraph_unknown_article_and_chain_result():
    assert q.trace_subgraph("9999") == {"nodes": [], "edges": [], "missing": ["9999"]}
    assert q.trace_subgraph_from_chain({"rules": {"article": None}})["nodes"] == []
    assert q.trace_subgraph_from_chain({"rules": {"article": "87", "since": None}})["nodes"]


def test_to_dot_marks_unverified_links_dashed():
    sub = {"nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
           "edges": [{"source": "a", "target": "b", "relation": "mentions", "status": "lexical_match_unreviewed"}]}
    dot = q.to_dot(sub)
    assert dot.startswith("digraph") and "dashed" in dot
