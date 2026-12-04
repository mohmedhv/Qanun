"""Filter tools: loud failure on unknown ids, random vs enriched sample, labels never lost."""
import csv
import json

from eval import filter_eval
from src.collect import relevance


def _write_text(folder, text_id, title, issue="F2026052"):
    (folder / f"{text_id}.json").write_text(json.dumps(
        {"text_id": text_id, "type": "decret", "title": title, "raw_text": title,
         "pdf_path": f"data/raw_pdf/{issue}.pdf"}), encoding="utf-8")


def _write_labels(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["text_id", "title", "first_300_chars", "relevant", "sample"])
        writer.writeheader()
        for text_id, relevant, sample in rows:
            writer.writerow({"text_id": text_id, "title": "t", "first_300_chars": "x", "relevant": relevant, "sample": sample})


def _patch_eval(monkeypatch, tmp_path):
    monkeypatch.setattr(filter_eval, "LABELS", tmp_path / "labels.csv")
    monkeypatch.setattr(filter_eval, "TEXT_DIR", tmp_path / "texts")
    monkeypatch.setattr(filter_eval, "REPORT", tmp_path / "report.md")
    monkeypatch.setattr("sys.argv", ["filter_eval"])
    (tmp_path / "texts").mkdir()


def test_unknown_labeled_ids_fail_loudly(tmp_path, monkeypatch, capsys):
    _patch_eval(monkeypatch, tmp_path)
    _write_labels(tmp_path / "labels.csv", [(f"DEC-EXE-26-{n}", "yes" if n % 2 else "no", "random") for n in range(20)])
    assert filter_eval.main() == 1
    assert "20 labeled ids not found among the texts" in capsys.readouterr().out
    assert not (tmp_path / "report.md").exists()


def test_report_separates_random_and_enriched_samples(tmp_path, monkeypatch):
    _patch_eval(monkeypatch, tmp_path)
    rows = []
    for n in range(12):  # random sample: 2 relevant out of 12 (both detected)
        text_id = f"decret-executif-26-{n}"
        relevant = n < 2
        _write_text(tmp_path / "texts", text_id, "relatif au contrat de travail et au salaire" if relevant else "portant nomination d'un directeur")
        rows.append((text_id, "yes" if relevant else "no", "random"))
    for n in range(12, 24):  # enriched sample: 9 relevant out of 12; 1 of them is missed by the filter
        text_id = f"decret-executif-26-{n}"
        relevant = n < 21
        missed = n == 20
        title = "portant nomination d'un directeur" if (missed or not relevant) else "relatif au salaire du travailleur et au contrat de travail"
        _write_text(tmp_path / "texts", text_id, title)
        rows.append((text_id, "yes" if relevant else "no", "enriched"))
    _write_labels(tmp_path / "labels.csv", rows)
    assert filter_eval.main() == 0
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "| random | 12 | 2 | 17% | 2 | 0 | 0 | 10 | 1.000 | 1.000 |" in report
    assert "| enriched | 12 | 9 | 75% | 8 | 0 | 1 | 3 | 1.000 | 0.889 |" in report
    assert "not comparable" in report


def test_old_sheet_without_sample_column_counts_as_random(tmp_path, monkeypatch):
    _patch_eval(monkeypatch, tmp_path)
    path = tmp_path / "labels.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["text_id", "title", "first_300_chars", "relevant"])
        writer.writeheader()
        for n in range(20):
            text_id = f"arrete-2026-01-{n:02d}-1"
            _write_text(tmp_path / "texts", text_id, "relatif au contrat de travail")
            writer.writerow({"text_id": text_id, "title": "t", "first_300_chars": "x", "relevant": "yes"})
    assert filter_eval.main() == 0
    assert "| random | 20 | 20 |" in (tmp_path / "report.md").read_text(encoding="utf-8")


def test_add_enriched_keeps_labels_and_marks_the_sample(tmp_path, monkeypatch):
    texts = tmp_path / "texts"
    texts.mkdir()
    for n in range(3):
        _write_text(texts, f"loi-90-1{n}", "random text", issue="F2026052")
    for n in range(8):  # more than needed: the random draw may already hold some of them
        _write_text(texts, f"decret-executif-27-{n}", "enriched text", issue="F2026058")
    monkeypatch.setattr(relevance, "TEXT_DIR", texts)
    monkeypatch.setattr(relevance, "LABEL_CSV", tmp_path / "sheet.csv")
    relevance.make_label_sheet(3, 42)
    sheet = tmp_path / "sheet.csv"
    rows = list(csv.DictReader(sheet.open(encoding="utf-8-sig", newline="")))
    assert [r["sample"] for r in rows] == ["random"] * 3 and all(r["relevant"] == "" for r in rows)
    rows[0]["relevant"] = "yes"  # a label made by hand must survive
    with sheet.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=relevance.SHEET_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    relevance.add_enriched(["F2026058"], 4, 7)
    out = list(csv.DictReader(sheet.open(encoding="utf-8-sig", newline="")))
    assert len(out) == 7 and out[0]["relevant"] == "yes"
    assert [r["sample"] for r in out].count("enriched") == 4
    assert all(r["relevant"] == "" for r in out[3:])
    assert len({r["text_id"] for r in out}) == 7
