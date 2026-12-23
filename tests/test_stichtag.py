from datetime import date

import pytest

from stichtag import corpus
from stichtag.parse import Provision, parse
from stichtag.search import connect, history, search

PAGE = """<html><body>
<p class="title-division-1">KAPITEL I</p>
<p class="title-article-norm">Artikel 1</p><p class="stitle-article-norm">Frist</p>
<div class="norm"><span class="no-parag">(1)  </span><div class="norm inline-element">{one}</div></div>
<p class="modref"><a>▼M1</a></p>
<div class="norm"><span class="no-parag">(2)  </span><div class="norm inline-element">Gilt für <span>In-vitro</span>-Diagnostika.</div></div>
<p class="norm">Zweiter Unterabsatz.</p>
<p class="title-article-norm">Artikel 2a</p><p class="norm">Ohne Absatz.</p>
<p class="title-annex-1">ANHANG I</p><p class="norm">Nicht Teil eines Artikels.</p>
</body></html>"""


def page(one: str) -> bytes:
    return PAGE.format(one=one).encode()


def test_parse_paragraphs_marks_and_annex():
    got = parse(page("Bis zum <span>►M1</span> 26. Mai 2021<span> ◄ </span>."))
    assert got == [
        Provision("1", "1", "Frist", "Bis zum 26. Mai 2021 ."),
        Provision("1", "2", "Frist", "Gilt für In-vitro-Diagnostika. Zweiter Unterabsatz."),
        Provision("2a", "", "", "Ohne Absatz."),
    ]


def test_old_export_format_gives_the_same_paragraphs():
    old = """<p class="title-article-norm">Artikel 1</p>
    <p class="norm">(1)  Alt.</p><p class="norm">Weiter.</p>
    <p class="norm"><span>►M1</span> (2)  Neu, siehe Absatz (1). ◄ —————</p>
    <table><tr><td><p class="norm">(1)</p></td><td><p class="norm">Listenpunkt</p></td></tr></table>"""
    assert [(p.paragraph, p.text) for p in parse(old.encode())] == [
        ("1", "Alt. Weiter."), ("2", "Neu, siehe Absatz (1). (1) Listenpunkt")]


def test_timeline_merges_changes_and_leaves_gaps():
    old, new = [Provision("1", "1", "", "alt")], [Provision("1", "1", "", "neu")]
    rows = corpus.timeline([
        ("2020-01-01", "a", old), ("2021-01-01", "b", [Provision("1", "1", "", "alt.")]),
        ("2022-01-01", "c", new), ("2023-01-01", "d", None), ("2024-01-01", "e", new),
    ])
    assert [(r["text"], r["valid_from"], r["valid_to"]) for r in rows] == [
        ("alt", "2020-01-01", "2022-01-01"), ("neu", "2022-01-01", "2023-01-01"), ("neu", "2024-01-01", None)]


@pytest.fixture
def con(tmp_path):
    celexes = ["02017R0745-20170505", "02017R0745-20200424"]
    (tmp_path / "versions.txt").write_text("\n".join(celexes))
    for celex, text in zip(celexes, ["Frist 26. Mai 2020", "Frist 26. Mai 2021"]):
        (tmp_path / f"{celex}.html").write_bytes(page(text))
    assert corpus.build(tmp_path, tmp_path / "t.db") == (4, [])
    con = connect(tmp_path / "t.db")
    yield con
    con.close()


@pytest.mark.parametrize("on, expected", [
    (date(2017, 5, 4), []), (date(2020, 4, 23), ["Frist 26. Mai 2020"]), (date(2020, 4, 24), ["Frist 26. Mai 2021"])])
def test_search_uses_the_version_of_that_day(con, on, expected):
    assert [r["text"] for r in search(con, "Mai", on)] == expected


def test_search_handles_odd_input_and_history(con):
    assert search(con, '"?*', date(2021, 1, 1)) == []
    assert search(con, 'Mai" OR (', date(2021, 1, 1))
    assert len(history(con, "MDR", "1", "1")) == 2


def test_quoted_paragraph_of_another_law_is_not_our_paragraph():
    quoted = """<p class="title-article-norm">Artikel 119</p><p class="norm">Folgender Absatz wird angefügt:</p>
    <div class="norm"><span class="no-parag">„(4)  </span><div class="norm inline-element">Neu.“</div></div>"""
    assert [(p.paragraph, p.text) for p in parse(quoted.encode())] == [("", "Folgender Absatz wird angefügt: „(4) Neu.“")]
