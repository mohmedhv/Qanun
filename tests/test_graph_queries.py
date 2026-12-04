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
    assert len(rows) == 21 and all(d["relation"] == "applies" for d in rows)


def test_unknown_article_is_empty_not_crash():
    n = q.neighbours("9999")
    assert not n["exists"] and n["amending_texts"] == [] and n["versions"] == []


def test_chain_text_to_decrees():
    assert q.articles_changed_by("ordonnance-96-21")
    assert isinstance(q.decrees_for_articles_changed_by("ordonnance-96-21"), list)
