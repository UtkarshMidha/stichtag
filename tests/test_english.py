from stichtag import corpus
from stichtag.english import English, same_place
from stichtag.parse import parse
from stichtag.search import connect

PAGE = """<p class="title-article-norm">Article 1</p><p class="stitle-article-norm">Deadline</p>
<div class="norm"><span class="no-parag">1.  </span><div class="norm inline-element">Until 26 May {year}, see paragraph 2.</div></div>
<p class="norm">2.   In 2.5 % of cases (1) nothing applies.</p>"""


def test_english_paragraph_numbers():
    got = [(p.paragraph, p.title, p.text) for p in parse(PAGE.format(year=2020).encode())]
    assert got == [("1", "Deadline", "Until 26 May 2020, see paragraph 2."), ("2", "Deadline", "In 2.5 % of cases (1) nothing applies.")]


def test_english_wording_of_the_same_day_or_nothing(tmp_path):
    celexes = ["02017R0745-20170505", "02017R0745-20200424"]
    (tmp_path / "versions.txt").write_text("\n".join(celexes))
    for celex, year in zip(celexes, (2020, 2021)):
        (tmp_path / f"{celex}.html").write_bytes(PAGE.format(year=year).encode())
    corpus.build(tmp_path, tmp_path / "en.db")
    english = English(tmp_path / "en.db")
    row = {"act": "MDR", "article": "1", "paragraph": "1", "valid_from": "2020-04-24", "text": "Bis zum 26. Mai 2021, siehe Absatz 2."}
    assert english.of(row) == ("Deadline", "Until 26 May 2021, see paragraph 2.")
    assert english.of({**row, "valid_from": "2018-01-01"})[1] == "Until 26 May 2020, see paragraph 2."
    assert english.of({**row, "paragraph": "9"}) == ("", "")
    assert english.of({**row, "text": "lang " * 200}) == ("", "")  # lengths too different: do not show a wrong text


def test_same_place_finds_the_matching_part():
    german, english = "Erster Teil. " * 50 + "Zweiter Teil.", "First part. " * 50 + "Second part."
    assert same_place("Zweiter Teil.", german, english).endswith("Second part.")
    assert same_place("Erster Teil.", german, english).startswith("First part.")
