"""고른 약들을 DUR 목록과 대조한다. 판정에는 AI를 쓰지 않는다.

결과가 비어 있어도 안전하다는 뜻이 아니다. 등록된 정보를 찾지 못했다는 뜻이다.
"""
import json
import sqlite3
from dataclasses import dataclass
from itertools import combinations

from . import DB_PATH
from .ingredient import base_ingredients

ELDERLY_AGE = 65
UNIT_YEARS = {"세": 1, "개월": 1 / 12, "주": 7 / 365.25}
SOURCES = {"both": "심평원·의약품안전관리원", "kids": "의약품안전관리원", "hira": "심평원"}

RULES = ("병용금기", "연령금기", "노인주의")
OVERLAPS = ("성분중복", "소염진통제 중복", "약효군 중복")
ORDER = ("병용금기", "연령금기", "성분중복", "소염진통제 중복", "약효군 중복", "노인주의")  # 먼저 물어볼 것부터
FOUND, NOT_FOUND, NO_DATA = ("DUR 규칙 해당 정보 발견", "현재 데이터에서 해당하는 DUR 규칙이 발견되지 않음",
                             "데이터 부족으로 확인 불가")
MIXED = ("20", "30")  # ATC에서 성분을 정하지 않은 복합제
PEER = " · 이 제품이 아니라 성분코드(성분·함량·제형)가 같은 다른 제품에 등록된 규칙"


@dataclass(frozen=True)
class Finding:
    kind: str        # RULES(DUR에 등록된 규칙) 또는 OVERLAPS(이 앱이 비교해 찾은 겹침)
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


def _peers(con, codes):
    """DUR 목록과 이어지지 않는 품목이면 성분코드가 같은 다른 제품의 코드를 돌려준다. 근거는 EXP-009."""
    row = con.execute(f"""SELECT d.ingredient_code FROM drug d JOIN drug_code c ON c.drug_id = d.id
                          WHERE d.peer = 2 AND c.code IN ({_marks(codes)})""", codes).fetchone()
    if not row:
        return []
    return [c for c, in con.execute("""SELECT c.code FROM drug d JOIN drug_code c ON c.drug_id = d.id
                                       WHERE d.ingredient_code = ? AND d.in_dur = 1""", row)]


def _profile(con, codes):
    """(성분 이름, 성분코드 앞 4자리, ATC 코드, 해열진통소염제 여부)"""
    m = _marks(codes)
    rows = con.execute(f"""SELECT DISTINCT d.ingredient, d.ingredient_code, d.atc FROM drug d
                           JOIN drug_code c ON c.drug_id = d.id WHERE c.code IN ({m})""", codes).fetchall()
    names = [r[0] for r in rows] + [r[0] for r in con.execute(
        f"SELECT ingredient FROM product WHERE code IN ({m})", codes)]
    nsaid = con.execute(f"SELECT 1 FROM elderly WHERE kind='해열진통소염제' AND code IN ({m})", codes).fetchone()
    atc = {r[2] for r in rows if r[2]}
    return (set().union(*map(base_ingredients, names)), {r[1][:4] for r in rows if r[1]}, atc,
            bool(nsaid) or any(a.startswith("M01A") for a in atc))


def _overlaps(con, drugs):
    """같은 성분이 들었거나 약효군이 같은 두 약. 병용금기와 달리 DUR에 등록된 규칙이 아니다."""
    info = [(name, *_profile(con, list(codes))) for name, codes in drugs]
    out = []
    for (n1, i1, c1, a1, s1), (n2, i2, c2, a2, s2) in combinations(info, 2):
        both = (n1, n2)
        group = {a[:5] for a in a1 if len(a) >= 5} & {a[:5] for a in a2 if len(a) >= 5}
        if same := sorted(i1 & i2):
            out.append(Finding("성분중복", both, f"두 약에 같은 성분이 있습니다: {', '.join(same)}", "", "성분명 비교"))
        elif not (i1 and i2) and (same := sorted(c1 & c2)):  # 이름이 둘 다 있는데 다르면 이름을 믿는다
            out.append(Finding("성분중복", both, f"두 약의 성분코드 앞 4자리가 같습니다: {same[0]}", "",
                               "의약품표준코드의 성분코드 비교"))
        elif not (i1 and i2) and (same := sorted(a for a in a1 & a2 if len(a) == 7 and a[5:] not in MIXED)):
            out.append(Finding("성분중복", both, f"두 약의 ATC 코드가 끝까지 같습니다: {same[0]}", "",
                               "의약품표준코드의 ATC 코드 비교"))
        elif s1 and s2:
            out.append(Finding("소염진통제 중복", both, "성분은 다르지만 두 약 모두 해열진통소염제로 분류됩니다.", "",
                               "심평원 DUR 해열진통소염제 목록과 ATC M01A"))
        elif same := sorted(g for g in group if not g.endswith("X")):  # X로 끝나면 '기타' 묶음이라 뜻이 없다
            out.append(Finding("약효군 중복", both, f"같은 약효군(ATC {same[0]})에 속합니다. 일부러 함께 쓰는 경우도 있습니다.",
                               "", "의약품표준코드의 ATC 코드 비교"))
    return out


def check(drugs, age=None, db=DB_PATH):
    """drugs: [(표시 이름, 제품코드 목록)], age: 만 나이 또는 None"""
    found = []
    con = sqlite3.connect(db)
    try:
        own = [(n, list(c)) for n, c in drugs]
        full = []
        for name, codes in own:
            peers = _peers(con, codes)
            full.append((name, codes + peers, PEER if peers else ""))
        for (n1, c1, p1), (n2, c2, p2) in combinations(full, 2):
            x, y = [int(c) for c in c1], [int(c) for c in c2]
            rows = con.execute(
                f"""SELECT DISTINCT r.text, r.condition, r.notice, p.source
                    FROM pair p JOIN reason r ON r.id = p.reason_id
                    WHERE (p.a IN ({_marks(x)}) AND p.b IN ({_marks(y)}))
                       OR (p.a IN ({_marks(y)}) AND p.b IN ({_marks(x)}))""", x + y + y + x)
            found += [Finding("병용금기", (n1, n2), t, c, f"{SOURCES[s]} DUR, 고시 {n}{p1 or p2}")
                      for t, c, n, s in rows]
        found += _overlaps(con, own)
        if age is not None:
            for name, codes, peer in full:
                for limit, unit, op, text, notice in con.execute(
                        f"""SELECT DISTINCT age, unit, op, text, notice FROM age_rule
                            WHERE code IN ({_marks(codes)})""", codes):
                    if age_applies(age, limit, unit, op):
                        found.append(Finding("연령금기", (name,), text, f"{limit:g}{unit} {op}",
                                             f"심평원 DUR, 고시 {notice}{peer}"))
                if age >= ELDERLY_AGE:
                    for text, kind in con.execute(
                            f"SELECT DISTINCT text, kind FROM elderly WHERE code IN ({_marks(codes)})", codes):
                        found.append(Finding("노인주의", (name,), text, "", f"심평원 DUR 노인주의({kind}){peer}"))
    finally:
        con.close()
    return found


def status(drug, name, findings):
    """약 하나의 점검 상태. drug은 search.Candidate. 규칙이 없다는 말과 확인하지 못했다는 말을 구분한다.

    성분을 모르는 약(복합 감기약 등)은 규칙도 겹치는 성분도 확인할 수 없으므로 데이터 부족으로 본다.
    """
    if any(f.kind in RULES and name in f.drugs for f in findings):
        return FOUND
    if drug.in_dur or drug.peer == 2 or (drug.ingredient and drug.peer == 0):
        return NOT_FOUND
    return NO_DATA


def as_of(db=DB_PATH):
    """{자료 이름: 기준 시점}"""
    con = sqlite3.connect(db)
    try:
        return json.loads(con.execute("SELECT value FROM meta WHERE key = '기준일'").fetchone()[0])
    finally:
        con.close()


def questions(findings, unknown=(), no_data=(), repeated=()):
    """약사에게 보여 줄 질문. 정해진 문장만 쓴다."""
    out = [f"[{r}] 같은 약을 두 번 받은 것 같습니다. 둘 다 먹는 것이 맞는지 확인해 주세요." for r in repeated]
    # 비슷한 질문이 되풀이되지 않도록 소염진통제와 노인주의는 약을 한데 모아 한 번만 묻는다
    asked = []
    for f in sorted(findings, key=lambda f: ORDER.index(f.kind)):
        if f.kind not in ("소염진통제 중복", "노인주의"):
            asked.append((f, " / ".join(f.drugs)))
        elif f.kind not in {x.kind for x, _ in asked}:
            asked.append((f, " / ".join(dict.fromkeys(d for x in findings if x.kind == f.kind for d in x.drugs))))
    for f, who in asked:
        out.append({
            "병용금기": f"[{who}] 두 약이 병용금기로 나옵니다. 함께 먹어도 되는 상황인지 확인해 주세요.",
            "성분중복": f"[{who}] 두 약에 같은 성분이 있습니다. 일부러 함께 처방된 것인지 확인해 주세요.",
            "소염진통제 중복": f"[{who}] 모두 소염진통제로 보입니다. 함께 먹어도 되는지 확인해 주세요.",
            "약효군 중복": f"[{who}] 같은 계열의 약으로 보입니다. 함께 처방된 것이 맞는지 확인해 주세요.",
            "연령금기": f"[{who}] 나이 조건({f.condition})에 걸립니다. 계속 먹어도 되는지 확인해 주세요.",
            "노인주의": f"[{who}] 고령자 주의 약으로 나옵니다. 조심할 증상이 있는지 알려 주세요.",
        }[f.kind])
    out += [f"[{u}] 이 약은 목록에서 찾지 못했습니다. 다른 약과 함께 먹어도 되는지 확인해 주세요." for u in unknown]
    out += [f"[{u}] 성분 정보가 부족해 금기나 겹치는 성분을 확인할 수 없었습니다. 함께 먹는 약과 괜찮은지 확인해 주세요." for u in no_data]
    return list(dict.fromkeys(out))
