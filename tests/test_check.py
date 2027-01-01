import pytest

from yakcheck.check import age_applies, check, questions

A, B = ("가나주", ("643301131",)), ("다라정20mg", ("052400140",))
C, D = ("마바정", ("600000003",)), ("사아캡슐", ("600000004",))


def kinds(found):
    return [(f.kind, f.drugs) for f in found]


def test_앞자리_0이_빠진_코드도_한_쌍으로_합친다(db):
    for order in ([A, B], [B, A]):
        found = check(order, db=db)
        assert len(found) == 1
        assert found[0].reason == "새 설명"
        assert "심평원·의약품안전관리원" in found[0].basis


def test_한쪽_목록에만_있는_금기도_찾는다(db):
    assert check([B, C], db=db)[0].reason == "심평원에만 있음"


def test_적용_조건을_함께_알려준다(db):
    assert check([A, C], db=db)[0].condition == "75세 이상 남성 병용금기"


def test_약_세_개는_모든_쌍을_본다(db):
    assert len(check([A, B, C], db=db)) == 3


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
