import pytest

from yakcheck.search import ProductSearch, normalize, stem


@pytest.fixture(scope="module")
def engine(db):
    return ProductSearch(db)


def test_괄호_앞_이름만_쓴다():
    assert stem("로슈바정20mg(로수바스타틴칼슘)_(20.8mg/1정)") == "로슈바정20mg"


def test_용량_표기를_통일한다():
    assert normalize("다라정 20밀리그램") == normalize("다라정20MG")


def test_정확한_이름은_1점(engine):
    top = engine.find("다라정 20밀리그램")[0]
    assert (top.name, top.score, top.codes) == ("다라정20mg", 1.0, ("052400140",))


def test_틀린_이름은_후보로_찾되_1점이_아니다(engine):
    top = engine.find("다리정20mg")[0]
    assert top.name == "다라정20mg" and top.score < 1


def test_빈_입력과_전혀_다른_이름(engine):
    assert engine.find("  ") == []
    assert engine.find("zzz") == []
