import json
import re
from datetime import date

import numpy as np
import pytest
from fastapi.testclient import TestClient

from stichtag import corpus, rank
from stichtag.search import connect
from stichtag.web import changes, create_app

WORDS = ["frist", "2020", "2021", "daten"]


class FakeNet:
    """Counts known words, so the order is predictable without the real models."""

    def __init__(self, folder, max_length, threads):
        pass

    def __call__(self, texts):
        if isinstance(texts[0], tuple):  # reranker: words shared by question and passage
            return np.array([len(set(re.findall(r"\w+", q.lower())) & set(re.findall(r"\w+", t.lower()))) for q, t in texts], dtype=float)
        return np.array([[w in t.lower() for w in WORDS] for t in texts], dtype=np.float32)


@pytest.fixture
def paths(tmp_path, monkeypatch):
    monkeypatch.setattr(rank, "Net", FakeNet)
    page = '<p class="title-article-norm">Artikel 1</p><p class="norm">(1)  Frist {}.</p><p class="norm">(2)  Daten.</p>'
    celexes = ["02017R0745-20170505", "02017R0745-20200424"]
    (tmp_path / "versions.txt").write_text("\n".join(celexes))
    for celex, year in zip(celexes, (2020, 2021)):
        (tmp_path / f"{celex}.html").write_bytes(page.format(year).encode())
    db = tmp_path / "t.db"
    corpus.build(tmp_path, db)
    con = connect(db)
    rows = con.execute("SELECT * FROM provision").fetchall()
    con.close()
    texts = [f"{r['act']}\n{r['text']}" for r in rows]
    np.savez(tmp_path / "vectors.npz", vectors=FakeNet(0, 0, 0)(texts), owner=np.array([r["id"] for r in rows]), texts=np.array("\0".join(texts)))
    return db, tmp_path


def ask(client, **body):
    answer = client.post("/api/search", json=body)
    assert answer.status_code == 200
    return [json.loads(line) for line in answer.text.splitlines()]


@pytest.mark.parametrize("on, text", [("2020-04-23", "Frist 2020."), ("2020-04-24", "Frist 2021.")])
def test_search_streams_the_version_of_that_day(paths, on, text):
    steps = ask(TestClient(create_app(*paths, paths[0])), question="Frist 2021", on=on)
    assert [s["stage"] for s in steps] == ["found", "rated", "rated", "done"]
    first = next(r for r in steps[0]["results"] if r["id"] == steps[-1]["order"][0])
    assert first["snippet"]["de"] == text and first["keyword_place"] == 1


def test_no_text_on_that_day_and_bad_input(paths):
    client = TestClient(create_app(*paths, paths[0]))
    steps = ask(client, question="Frist", on="2010-01-01")
    assert steps[0]["results"] == [] and steps[-1]["order"] == []
    assert ask(client, question="Frist", on="2021-01-01", act="CRR")[0]["results"] == []
    assert client.post("/api/search", json={"question": "", "on": "2021-01-01"}).status_code == 422
    assert client.post("/api/search", json={"question": "x", "on": "morgen"}).status_code == 422


def test_page_laws_and_history(paths):
    client = TestClient(create_app(*paths, paths[0]))
    assert "Stichtag" in client.get("/").text
    assert client.get("/api/laws").json()["MDR"] == [["2017-05-05", 2], ["2020-04-24", 1]]
    old, new = client.get("/api/history", params={"act": "MDR", "article": "1", "paragraph": "1"}).json()
    assert old["parts"]["de"] == [["=", "Frist 2020."]]
    assert new["parts"]["de"] == [["=", "Frist "], ["-", "2020."], ["+", "2021."]]


def test_changes_rebuild_both_versions():
    old, new = "Bis zum 26. Mai 2020 gilt a) alt", "Bis zum 26. Mai 2021 gilt a) neu und mehr"
    parts = changes(old, new)
    assert "".join(t for k, t in parts if k != "+").split() == old.split()
    assert "".join(t for k, t in parts if k != "-").split() == new.split()


def test_vectors_of_another_database_are_refused(paths):
    db, folder = paths
    con = connect(db)
    con.execute("UPDATE provision SET text = 'anders'")
    with pytest.raises(SystemExit):
        rank.Ranker(con, folder)
    con.close()
