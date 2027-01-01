import pytest

from yakcheck.check import FOUND, NO_DATA, NOT_FOUND, PEER, Finding, age_applies, check, questions, status
from yakcheck.search import ProductSearch

A, B = ("가나주", ("643301131",)), ("다라정20mg", ("052400140",))
C, D = ("마바정", ("600000003",)), ("사아캡슐", ("600000004",))


def kinds(found):
    return [(f.kind, f.drugs) for f in found]


def test_앞자리_0이_빠진_코드도_이어지고_서로_다른_설명은_둘_다_남는다(db):
    for order in ([A, B], [B, A]):
        found = check(order, db=db)
        assert {(f.reason, f.basis) for f in found} == {
            ("새 설명", "의약품안전관리원 DUR, 고시 N1"), ("옛 설명", "심평원 DUR, 고시 N0")}


def test_한쪽_목록에만_있는_금기도_찾는다(db):
    assert check([B, C], db=db)[0].reason == "심평원에만 있음"


def test_적용_조건을_함께_알려준다(db):
    assert check([A, C], db=db)[0].condition == "75세 이상 남성 병용금기"


def test_약_세_개는_모든_쌍을_본다(db):
    assert len({f.drugs for f in check([A, B, C], db=db)}) == 3


def test_관계없는_약은_빈_결과(db):
    assert check([A, D], db=db) == []


def test_나이를_모르면_나이_점검을_하지_않는다(db):
    assert check([C], db=db) == []


@pytest.mark.parametrize("age,expected", [
    (11, ["연령금기"]), (12, []), (64, []), (65, ["노인주의"]), (80, ["연령금기", "노인주의"])])
def test_나이_경계(db, age, expected):
    assert [f.kind for f in check([C], age, db)] == expected


@pytest.mark.parametrize("age,limit,unit,op,expected", [
    (0, 4, "주", "미만", True), (1, 4, "주", "미만", False),
    (0, 6, "개월", "이하", True), (1, 18, "개월", "미만", True), (2, 18, "개월", "미만", False),
    (12, 12, "세", "이하", True), (13, 12, "세", "이하", False),
    (79, 80, "세", "이상", False), (80, 80, "세", "이상", True)])
def test_나이_단위(age, limit, unit, op, expected):
    assert age_applies(age, limit, unit, op) is expected


def test_질문지에_찾지_못한_약도_들어간다(db):
    q = questions(check([A, B], db=db), ["모르는약"])
    assert len(q) == 2 and "모르는약" in q[1]


def test_성분코드가_같은_제품의_규칙을_빌려_오고_그렇다고_적는다(db):
    peer = ("차카정", ("700000004",))
    found = [f for f in check([A, peer], db=db) if f.kind == "병용금기"]
    assert found[0].reason == "출혈 위험" and PEER in found[0].basis
    assert PEER in check([peer], 11, db)[0].basis
    assert PEER not in check([C], 11, db)[0].basis


def test_함량이_다른_제품의_규칙은_빌려_오지_않는다(db):
    assert check([A, ("노도정10mg", ("700000008",))], db=db) == []


def test_규칙_없음과_데이터_부족을_구분한다(db):
    engine = ProductSearch(db)

    def state(name, age=None, other=()):
        c = engine.find(name)[0]
        return status(c, name, check([(name, c.codes), *other], age, db))
    assert state("가나주", other=[B]) == FOUND
    assert state("가나주") == NOT_FOUND       # DUR 목록에 있지만 이 조건에 걸리는 규칙이 없음
    assert state("타파정") == NOT_FOUND       # 성분을 알고, 점검하는 목록에는 그 성분이 없음
    assert state("하거시럽") == NO_DATA       # 성분을 알 수 없음
    assert state("자차정") == NO_DATA         # 성분코드만 있고 어떤 성분인지 모름
    assert state("노도정10mg") == NO_DATA     # 함량이 다른 제품만 목록에 있음
    assert state("노도정10mg", other=[("차카정", ("700000004",))]) == NO_DATA  # 성분중복은 DUR 규칙이 아님


def test_비슷한_질문은_약을_모아_한_번만_하고_금기를_먼저_묻는다():
    def f(kind, *drugs):
        return Finding(kind, drugs, "", "", "")
    q = questions([f("노인주의", "가"), f("노인주의", "나"), f("소염진통제 중복", "가", "나"),
                   f("소염진통제 중복", "나", "다"), f("병용금기", "가", "다")])
    assert [x.split("]")[0] for x in q] == ["[가 / 다", "[가 / 나 / 다", "[가 / 나"]
