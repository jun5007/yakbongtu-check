import pytest

from yakcheck.names import normalize, stem
from yakcheck.search import ProductSearch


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


def test_DUR_규칙이_없는_허가_품목도_찾는다(engine):
    top = engine.find("하거시럽")[0]
    assert (top.score, top.kind, top.in_dur) == (1.0, "일반의약품", False)


def test_취소되거나_수출용인_품목은_넣지_않는다(engine):
    assert not {"취소정", "수출정"} & set(engine.names)


def test_이름이_같은_품목이_여럿이면_모두_보여_주고_자동으로_고르지_않는다(engine):
    assert [(c.company, c.spec, c.score) for c in engine.find("타파정", k=1)] == [
        ("갑", "1밀리그램", 1.0), ("을", "2밀리그램", 1.0)]
    assert engine.sure("타파정") is None and engine.sure("가나주").name == "가나주"


def test_함량이_다르면_같은_약이_아니다(engine):
    assert engine.find("다라정10mg")[0].score < 1 and engine.sure("다라정10mg") is None
