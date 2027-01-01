import json
import sqlite3

import pandas as pd

from yakcheck.build_db import RULE, merge_pairs, tidy_pairs


def raw(*rows):
    """(제품A, 제품B, 사유, 조건, 고시)"""
    d = pd.DataFrame(rows, columns=["제품코드A", "제품코드B", "사유", "비고", "고시"])
    for s in "AB":
        d["제품명" + s] = d["성분명" + s] = d["회사" + s] = "x"
    return d.assign(날짜="2026-01-01")


def tidy(d, source="hira"):
    return tidy_pairs(d, "사유", "고시", "날짜", "회사", source)[0]


def test_완전히_같은_행만_지운다():
    d = tidy(raw(("1", "2", "출혈", "", "N1"), ("2", "1", "출혈 ", "", "N1"),       # 순서와 빈칸만 다름
                 ("1", "2", "출혈", "75세 이상", "N1"), ("1", "2", "출혈", "", "N2"), ("1", "2", "졸림", "", "N1")))
    assert len(d) == 4 and set(d.condition) == {"", "75세 이상"} and set(d.notice) == {"N1", "N2"}


def test_두_기관의_규칙이_다르면_둘_다_남긴다():
    m = merge_pairs(tidy(raw(("1", "2", "출혈", "", "N1"), ("1", "3", "졸림", "", "N1")), "kids"),
                    tidy(raw(("2", "1", "출혈", "", "N1"), ("1", "3", "졸림", "48시간", "N1")), "hira"))
    assert sorted(zip(m.b, m.condition, m.source)) == [
        ("000000002", "", "both"), ("000000003", "", "kids"), ("000000003", "48시간", "hira")]
    assert not m.duplicated(RULE).any()


def test_행_수를_기록한다(db):
    con = sqlite3.connect(db)
    log = json.loads(con.execute("SELECT value FROM meta WHERE key = '행 수'").fetchone()[0])
    assert list(log.values()) == [4, 4, 4, 3]
    assert con.execute("SELECT count(*) FROM pair").fetchone()[0] == 4
    con.close()


def test_포장만_다른_표준코드는_한_품목으로_묶는다(db):
    con = sqlite3.connect(db)
    assert con.execute("SELECT count(*), max(in_dur) FROM drug WHERE name LIKE '가나주%'").fetchone() == (1, 1)
    assert con.execute("SELECT name, in_dur FROM drug WHERE listed = 0").fetchall() == [("사아캡슐(디)_(1캡슐)", 1)]
    con.close()
