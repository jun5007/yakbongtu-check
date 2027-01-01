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
