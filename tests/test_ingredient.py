import sqlite3

import pytest

from yakcheck.check import check, questions
from yakcheck.ingredient import base_ingredients


@pytest.mark.parametrize("text, want", [
    ("loxoprofen sodium hydrate (as loxoprofen sodium)", {"loxoprofen"}),
    ("atorvastatin calcium(as atorvastatin)+ezetimibe", {"atorvastatin", "ezetimibe"}),
    ("acetaminophen,tramadol hydrochloride", {"acetaminophen", "tramadol"}),
    ("paracetamol", {"acetaminophen"}),
    ("amlodipine besylate (as amlodipine   5mg)", {"amlodipine"}),
    ("potassium chloride", {"potassium chloride"}),
    ("potassium citrate", {"potassium citrate"}),
    ("", set()), (None, set()),
])
def test_성분명에서_염과_함량을_뗀다(text, want):
    assert base_ingredients(text) == want


@pytest.fixture
def small(tmp_path):
    path = tmp_path / "t.sqlite"
    con = sqlite3.connect(path)
    from yakcheck.build_db import SCHEMA
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO product VALUES(?,?,?,'')", [
        ("1", "가정", "aaa hydrochloride"), ("2", "나정", "aaa maleate+bbb"), ("3", "다정", "ccc"), ("4", "라정", "ddd")])
    con.executemany("INSERT INTO elderly VALUES(?,'주의',?)", [
        ("3", "해열진통소염제"), ("4", "해열진통소염제"), ("1", "일반")])
    con.executemany("INSERT INTO drug VALUES(?,?,?,'갑','전문의약품','정',NULL,?,?,?,1,?,0)", [
        (1, "1", "가정", "1111BBATB", "A01AA01", "aaa hydrochloride", 1), (3, "3", "다정", "3333BBATB", "M01AB01", "ccc", 1),
        (5, "5", "마정", "1111CCATB", "A01AA01", None, 0), (6, "6", "바정", None, "A01AA01", None, 0),
        (7, "7", "사정", "7777BBATB", "A01AA02", "eee", 0), (8, "8", "아정", None, "M01AE01", None, 0),
        (9, "9", "자정", None, "A01AX01", None, 0), (10, "10", "차정", None, "A01AX02", None, 0),
        (11, "11", "카정", None, "B01AA20", None, 0), (12, "12", "타정", None, "B01AA20", None, 0)])
    con.executemany("INSERT INTO drug_code VALUES(?,?)", [(i, str(i)) for i in (1, 3, 5, 6, 7, 8, 9, 10, 11, 12)])
    con.commit()
    con.close()
    return path


def test_이름이_달라도_성분이_같으면_알린다(small):
    found = check([("가정", ["1"]), ("나정", ["2"])], db=small)
    assert [(f.kind, f.drugs) for f in found] == [("성분중복", ("가정", "나정"))]
    assert "aaa" in found[0].reason and "bbb" not in found[0].reason
    assert "같은 성분" in questions(found)[0]


def test_소염진통제_두_개는_나이와_관계없이_알린다(small):
    found = check([("다정", ["3"]), ("라정", ["4"])], db=small)
    assert [f.kind for f in found] == ["소염진통제 중복"] and questions(found)


def test_관계없는_약은_알리지_않는다(small):
    assert check([("가정", ["1"]), ("다정", ["3"])], db=small) == []


@pytest.mark.parametrize("a, b, kind, word", [
    ("1", "5", "성분중복", "성분코드"),          # 한쪽의 성분명을 몰라도 성분코드로
    ("1", "6", "성분중복", "ATC"),               # 성분코드도 없으면 ATC로
    ("1", "7", "약효군 중복", "A01AA"),          # 성분은 다르고 약효군만 같음
    ("3", "8", "소염진통제 중복", "해열진통소염제"),  # DUR 목록에 없어도 ATC M01A면
    ("9", "10", None, None),                     # '기타' 묶음은 뜻이 없음
    ("11", "12", "약효군 중복", "B01AA"),        # 성분을 정하지 않은 복합제는 같은 성분이라고 하지 않음
])
def test_성분명을_모를_때의_겹침(small, a, b, kind, word):
    found = check([("첫째", [a]), ("둘째", [b])], db=small)
    assert [f.kind for f in found] == ([kind] if kind else [])
    assert not found or word in found[0].reason and questions(found)
