"""Turn one consolidated EUR-Lex page into numbered paragraphs."""

import re
from dataclasses import dataclass

from lxml import html

INLINE = {"span", "a", "b", "i", "em", "strong", "sup", "sub"}
# Editorial marks for amendments (►M1 ... ◄, ▼B). They are not part of the law's text.
# A row of dashes marks deleted words.
MARKS = re.compile(r"[►▼]\s*[A-Z]+\d*|◄|—{3,}")
ARTICLE = re.compile(r"(Artikel|Article)\s+(\d+\s?[a-z]*)$")
PARAGRAPH = {"Artikel": re.compile(r"\((\d+[a-z]*)\)"), "Article": re.compile(r"(\d+[a-z]*)\.(?!\d)")}  # (1) in German, 1. in English


@dataclass
class Provision:
    article: str
    paragraph: str  # "" when the article has no numbered paragraphs
    title: str
    text: str


def clean(text: str) -> str:
    return " ".join(MARKS.sub(" ", text).split())


def parse(page: bytes) -> list[Provision]:
    # shortcut: articles only, add annexes when questions need them
    parts: dict[tuple[str, str], list[str]] = {}
    titles: dict[str, str] = {}
    article = paragraph = None
    number = PARAGRAPH["Artikel"]

    def walk(el, in_list: bool = False) -> None:
        nonlocal article, paragraph, number
        if not isinstance(el.tag, str):
            return
        classes = (el.get("class") or "").split()
        if "title-article-norm" in classes:
            match = ARTICLE.match(clean(el.text_content()))
            article = match[2].replace(" ", "") if match else None
            number = PARAGRAPH[match[1]] if match else number
            paragraph = ""
            return
        if any(c.startswith(("title-annex", "title-division", "separator-annex", "footnote")) for c in classes):
            article = None
        if article is None:
            for child in el:
                walk(child)
            return
        if "modref" in classes or "arrow" in classes:
            return
        if "stitle-article-norm" in classes:
            titles[article] = clean(el.text_content())
            return
        if "no-parag" in classes:
            match = number.match(clean(el.text_content()))  # „(4) quotes another law
            if match:
                paragraph = match[1]
                return
        in_list = in_list or el.tag == "table" or "grid-list" in classes
        if el.tag == "p" and not in_list:  # older exports keep the number inside the text
            match = number.match(clean(el.text_content()))
            if match:
                paragraph = match[1]
        gap = "" if el.tag in INLINE else " "
        add(gap + (el.text or ""))
        for child in el:
            walk(child, in_list)
            add(child.tail or "")
        add(gap)

    def add(text: str) -> None:
        if article is not None:
            parts.setdefault((article, paragraph), []).append(text)

    walk(html.fromstring(page, parser=html.HTMLParser(encoding="utf-8")))
    found = [
        Provision(a, p, titles.get(a, ""), clean("".join(t)).removeprefix(f"({p})" if number is PARAGRAPH["Artikel"] else f"{p}.").strip())
        for (a, p), t in parts.items()
    ]
    return [f for f in found if re.search(r"\w", f.text)]
