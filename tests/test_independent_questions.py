"""The independent question set: form checks, author rule, freeze and tamper detection."""
import csv

from eval.independent import validate_questions as vq

CITES = {"loi-90-11-art-12", "loi-90-11-art-30", "loi-90-11-art-52-bis"}


def row(i, kind, **extra):
    base = {c: "" for c in vq.COLUMNS}
    base.update(question_id=f"IQ{i:02d}", question=f"Une question assez longue numéro {i} sur un sujet précis ?",
              language="fr", answer_type=kind, split="independent", derived_from_graph="no",
              expected_answer="Réponse courte tirée du texte officiel", source="JO n°17 de 1990, p. 490",
              author="Mohamed", verifier="Samir", verified_date="2026-12-03", tracked_by_p3="unknown")
    if kind == "no_answer":
        base.update(expected_cite_id="NONE", how_checked="Recherche de mots-clés dans les 158 articles : aucun résultat")
    elif kind == "dated":
        base.update(expected_cite_id="loi-90-11-art-12", expected_article_number="12", date="1995-06-01")
    elif kind == "combined":
        base.update(expected_cite_id="loi-90-11-art-12;loi-90-11-art-30")
    else:
        base.update(expected_cite_id="loi-90-11-art-30", expected_article_number="30")
    base.update(extra)
    return base


def good_rows():
    kinds = ["dated"] * 4 + ["no_answer"] * 3 + ["direct", "direct", "combined"]
    return [row(i + 1, k) for i, k in enumerate(kinds)]


def check(rows, **kw):
    return vq.validate(vq.COLUMNS, rows, cite_ids=CITES, others=set(), **kw)


def test_a_complete_set_passes():
    errors, warnings = check(good_rows(), final=True)
    assert errors == [] and warnings == []


def test_counts_of_types_are_enforced():
    rows = good_rows()
    rows[4]["answer_type"] = "direct"           # only 2 no_answer left
    rows[4]["expected_cite_id"] = "loi-90-11-art-30"
    assert any("no_answer" in e for e in check(rows)[0])


def test_graph_builders_cannot_be_authors():
    for name in ("Ikram", "Assia B.", "Mohcem"):
        rows = good_rows()
        rows[0]["author"] = name
        assert any("not independent" in e for e in check(rows)[0])


def test_placeholders_and_empty_cells_are_reported():
    rows = good_rows()
    rows[1]["expected_answer"] = "TODO"
    rows[2]["source"] = ""
    errors = check(rows)[0]
    assert any("placeholder" in e for e in errors) and any("source is empty" in e for e in errors)


def test_dated_question_rules():
    rows = good_rows()
    rows[0]["date"] = "1985-01-01"              # before Law 90-11
    rows[1]["date"] = "01/06/1995"              # not ISO
    errors = check(rows)[0]
    assert any("between 1990-04-21" in e for e in errors) and any("ISO" in e for e in errors)


def test_no_answer_and_cite_format():
    rows = good_rows()
    rows[4]["expected_cite_id"] = "loi-90-11-art-12"
    rows[0]["expected_cite_id"] = "article 12"
    errors = check(rows)[0]
    assert any("must have expected_cite_id = NONE" in e for e in errors)
    assert any("not of the form" in e for e in errors)


def test_unknown_cite_is_only_a_warning():
    rows = good_rows()
    rows[7]["expected_cite_id"] = "loi-90-11-art-99"
    errors, warnings = check(rows)
    assert errors == [] and any("not an Article node" in w for w in warnings)


def test_verifier_must_differ_in_final_mode_only():
    rows = good_rows()
    rows[0]["verifier"] = "Mohamed"
    assert check(rows, final=False)[0] == []
    assert any("different person" in e for e in check(rows, final=True)[0])


def test_duplicates_and_derived_flag():
    rows = good_rows()
    rows[1]["question"] = rows[0]["question"]
    rows[2]["derived_from_graph"] = "yes"
    errors = check(rows)[0]
    assert any("duplicate of another question" in e for e in errors) and any("derived_from_graph" in e for e in errors)
    rows = good_rows()
    others = {vq.normalize(rows[3]["question"])}
    assert any("duplicate" in e for e in vq.validate(vq.COLUMNS, rows, cite_ids=CITES, others=others)[0])


def test_article_number_in_question_is_a_warning():
    rows = good_rows()
    rows[7]["question"] = "Que dit l'article 30 sur la durée du travail effectif ?"
    errors, warnings = check(rows)
    assert errors == [] and any("names an article number" in w for w in warnings)


def test_freeze_and_tamper_detection(tmp_path, monkeypatch):
    path, frozen = tmp_path / "questions.csv", tmp_path / "FROZEN.txt"
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=vq.COLUMNS)
        writer.writeheader()
        writer.writerows(good_rows())
    monkeypatch.setattr(vq, "QUESTIONS", path)
    monkeypatch.setattr(vq, "FROZEN", frozen)
    monkeypatch.setattr(vq, "GRAPH_NODES", tmp_path / "none.csv")
    monkeypatch.setattr(vq, "OTHER_SETS", [])
    monkeypatch.setattr("sys.argv", ["v", "--check-frozen"])
    assert vq.main() == 1                       # not frozen yet
    monkeypatch.setattr("sys.argv", ["v", "--freeze"])
    assert vq.main() == 0 and frozen.exists()
    monkeypatch.setattr("sys.argv", ["v", "--check-frozen"])
    assert vq.main() == 0
    path.write_bytes(path.read_bytes().replace("Réponse courte".encode(), "Réponse modifiée".encode(), 1))
    assert vq.main() == 1                       # edited after the freeze
    # Windows line endings must not count as a change
    monkeypatch.setattr("sys.argv", ["v", "--check-frozen"])
    restored = path.read_bytes().replace("Réponse modifiée".encode(), "Réponse courte".encode(), 1)
    path.write_bytes(restored.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert vq.main() == 0


def test_freeze_refuses_an_incomplete_set(tmp_path, monkeypatch):
    path, frozen = tmp_path / "questions.csv", tmp_path / "FROZEN.txt"
    rows = good_rows()
    rows[0]["verifier"] = ""
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=vq.COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    monkeypatch.setattr(vq, "QUESTIONS", path)
    monkeypatch.setattr(vq, "FROZEN", frozen)
    monkeypatch.setattr(vq, "GRAPH_NODES", tmp_path / "none.csv")
    monkeypatch.setattr(vq, "OTHER_SETS", [])
    monkeypatch.setattr("sys.argv", ["v", "--freeze"])
    assert vq.main() == 1 and not frozen.exists()
