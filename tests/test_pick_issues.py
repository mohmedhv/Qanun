"""pick_issues ranks issues that PUBLISH graph texts and skips issues already downloaded."""
import csv
import json

from src.collect import pick_issues


def test_ranking_flags_and_exclusion(tmp_path, monkeypatch, capsys):
    index = tmp_path / "index.json"
    index.write_text(json.dumps({"refs": {
        "15-01": [[2015, 40, "p"], [2015, 41, "m"], [2001, 5, "p"]],
        "14-10": [[2015, 40, "p"], [2016, 7, "p"]],
        "16-77": [[2016, 7, "m"]],
        "17-11": [[2017, 3, "p"]],
    }}), encoding="utf-8")
    nodes = tmp_path / "nodes.csv"
    with nodes.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["node_id", "entity"])
        writer.writeheader()
        for node_id in ("text:ordonnance-15-01", "text:loi-14-10", "text:decret-executif-16-77", "text:loi-17-11"):
            writer.writerow({"node_id": node_id, "entity": "Text"})
        writer.writerow({"node_id": "article:loi-90-11-art-5", "entity": "Article"})
    registry = tmp_path / "registry.csv"
    registry.write_text("url,file,year,number\nhttps://x,F2017003.pdf,2017,3\n", encoding="utf-8")
    monkeypatch.setattr(pick_issues, "INDEX", index)
    monkeypatch.setattr(pick_issues, "NODES", nodes)
    monkeypatch.setattr(pick_issues, "REGISTRY", registry)
    monkeypatch.setattr(pick_issues, "OUT", tmp_path / "out.csv")
    monkeypatch.setattr("sys.argv", ["pick_issues", "--top", "5"])
    assert pick_issues.main() == 0
    rows = list(csv.DictReader((tmp_path / "out.csv").open(encoding="utf-8", newline="")))
    # 2015:40 publishes two graph texts; 2016:7 publishes one ("m" mention ignored); 2017:3 is already downloaded;
    # 2015:41 is only a mention; 2001 is before the index range.
    assert [(r["year"], r["issue"], r["graph_texts_published"]) for r in rows] == [("2015", "40", "2"), ("2016", "7", "1")]
    assert "--issue 2015:40 --issue 2016:7" in capsys.readouterr().out
