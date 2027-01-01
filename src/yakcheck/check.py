"""고른 약들을 DUR 목록과 대조한다. 판정에는 AI를 쓰지 않는다.

결과가 비어 있어도 안전하다는 뜻이 아니다. 등록된 정보를 찾지 못했다는 뜻이다.
"""
import sqlite3
from dataclasses import dataclass
from itertools import combinations

from . import DB_PATH
from .ingredient import base_ingredients

ELDERLY_AGE = 65
UNIT_YEARS = {"세": 1, "개월": 1 / 12, "주": 7 / 365.25}
SOURCES = {"both": "심평원·의약품안전관리원", "kids": "의약품안전관리원", "hira": "심평원"}


@dataclass(frozen=True)
class Finding:
    kind: str        # 병용금기 / 성분중복 / 소염진통제 중복 / 연령금기 / 노인주의
    drugs: tuple
    reason: str
    condition: str   # 적용 조건. 비어 있으면 원본에 조건이 없음
    basis: str       # 출처와 고시번호


def age_applies(age, limit, unit, op):
    """만 나이는 한 살 폭이 있으므로 해당될 가능성이 있으면 알린다."""
    bound = limit * UNIT_YEARS[unit]
    if op == "미만":
        return age < bound
    if op == "이하":
        return age <= bound
    if op == "이상":
        return age + 1 > bound
    if op == "초과":
        return age + 1 > bound
    raise ValueError(f"모르는 연령 조건: {op}")


def _marks(codes):
    return ",".join("?" * len(codes))


def _overlaps(con, drugs):
    """서로 다른 이름의 약에 같은 성분이 있거나, 둘 다 소염진통제 목록에 있는 경우.

    DUR의 효능군중복 목록은 파일로 공개된 것을 찾지 못해 소염진통제만 본다.
    """
    info = []
    for name, codes in drugs:
        codes = list(codes)
        rows = con.execute(f"SELECT ingredient FROM product WHERE code IN ({_marks(codes)})", codes)
        ingredients = set().union(*(base_ingredients(r[0]) for r in rows))
        nsaid = con.execute(f"SELECT 1 FROM elderly WHERE kind='해열진통소염제' AND code IN ({_marks(codes)})",
                            codes).fetchone()
        info.append((name, ingredients, nsaid))
    out = []
    for (n1, i1, s1), (n2, i2, s2) in combinations(info, 2):
        if same := sorted(i1 & i2):
            out.append(Finding("성분중복", (n1, n2), f"두 약에 같은 성분이 있습니다: {', '.join(same)}", "",
                               "DUR 목록의 성분명 비교"))
        elif s1 and s2:
            out.append(Finding("소염진통제 중복", (n1, n2), "성분은 다르지만 두 약 모두 해열진통소염제 목록에 있습니다.", "",
                               "심평원 DUR 노인주의(해열진통소염제) 목록 비교"))
    return out


def check(drugs, age=None, db=DB_PATH):
    """drugs: [(표시 이름, 제품코드 목록)], age: 만 나이 또는 None"""
    found = []
    con = sqlite3.connect(db)
    try:
        for (n1, c1), (n2, c2) in combinations(drugs, 2):
            x, y = [int(c) for c in c1], [int(c) for c in c2]
            rows = con.execute(
                f"""SELECT DISTINCT r.text, r.condition, r.notice, p.source
                    FROM pair p JOIN reason r ON r.id = p.reason_id
                    WHERE (p.a IN ({_marks(x)}) AND p.b IN ({_marks(y)}))
                       OR (p.a IN ({_marks(y)}) AND p.b IN ({_marks(x)}))""", x + y + y + x)
            found += [Finding("병용금기", (n1, n2), t, c, f"{SOURCES[s]} DUR, 고시 {n}")
                      for t, c, n, s in rows]
        found += _overlaps(con, drugs)
        if age is not None:
            for name, codes in drugs:
                codes = list(codes)
                for limit, unit, op, text, notice in con.execute(
                        f"""SELECT DISTINCT age, unit, op, text, notice FROM age_rule
                            WHERE code IN ({_marks(codes)})""", codes):
                    if age_applies(age, limit, unit, op):
                        found.append(Finding("연령금기", (name,), text, f"{limit:g}{unit} {op}",
                                             f"심평원 DUR, 고시 {notice}"))
                if age >= ELDERLY_AGE:
                    for text, kind in con.execute(
                            f"SELECT DISTINCT text, kind FROM elderly WHERE code IN ({_marks(codes)})", codes):
                        found.append(Finding("노인주의", (name,), text, "", f"심평원 DUR 노인주의({kind})"))
    finally:
        con.close()
    return found


def questions(findings, unknown=()):
    """약사에게 보여 줄 질문. 정해진 문장만 쓴다."""
    out = []
    for f in findings:
        who = " / ".join(f.drugs)
        out.append({
            "병용금기": f"[{who}] 두 약이 병용금기로 나옵니다. 함께 먹어도 되는 상황인지 확인해 주세요.",
            "성분중복": f"[{who}] 두 약에 같은 성분이 있습니다. 일부러 함께 처방된 것인지 확인해 주세요.",
            "소염진통제 중복": f"[{who}] 둘 다 소염진통제로 보입니다. 함께 먹어도 되는지 확인해 주세요.",
            "연령금기": f"[{who}] 나이 조건({f.condition})에 걸립니다. 계속 먹어도 되는지 확인해 주세요.",
            "노인주의": f"[{who}] 고령자 주의 약으로 나옵니다. 조심할 증상이 있는지 알려 주세요.",
        }[f.kind])
    out += [f"[{u}] 이 약은 목록에서 찾지 못했습니다. 다른 약과 함께 먹어도 되는지 확인해 주세요." for u in unknown]
    return list(dict.fromkeys(out))
