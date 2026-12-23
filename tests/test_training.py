import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "training"))
from common import PIECE, pieces, split_of


def test_pieces_keep_every_word():
    text = " ".join(f"Satz {i} hat einen Inhalt." for i in range(300))
    parts = pieces(text)
    assert " ".join(parts) == text and max(map(len, parts)) <= PIECE and pieces("") == []


def test_split_is_by_article_and_keeps_whole_laws_out():
    assert split_of("MDR", "1") == split_of("LMIV", "9") == "test_new_law"
    splits = [split_of("CRR", str(i)) for i in range(1000)]
    assert splits == [split_of("CRR", str(i)) for i in range(1000)]
    assert 60 < splits.count("test_new_article") < 140 and splits.count("train") > 800
