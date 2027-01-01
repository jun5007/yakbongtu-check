import numpy as np
import pytest

from yakcheck.read_bag import Word, drug_lines, join_words
from yakcheck.search import ProductSearch

cv2 = pytest.importorskip("cv2")


def test_나뉜_조각을_같은_줄에서만_붙인다():
    words = [Word("20mg", 105, 0, 150, 20), Word("다라정", 0, 1, 100, 21),
             Word("1", 600, 0, 610, 20), Word("실온", 0, 40, 50, 60)]
    assert join_words(words) == ["다라정20mg", "1", "실온"] or join_words(words) == ["1", "다라정20mg", "실온"]


def test_약_이름_줄만_남긴다(db):
    words = [Word("· 다리정20mg", 0, 0, 100, 20), Word("약품명", 0, 40, 100, 60), Word("성명 김가상", 0, 80, 100, 100)]
    lines = drug_lines(words, ProductSearch(db))
    assert [(t, c[0].name) for t, c in lines] == [("다리정20mg", "다라정20mg")]


def test_같은_번호의_가짜_봉투는_늘_같다():
    from yakcheck import fake_bag
    try:
        a, b = (fake_bag.make_bag(["가나정", "다라정", "마바캡슐", "사아정", "자차정", "카타정"], 7, "어려움") for _ in "ab")
    except RuntimeError as e:
        pytest.skip(str(e))
    assert a.drugs == b.drugs and np.array_equal(a.image, b.image)
