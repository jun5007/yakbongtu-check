"""EXP-009: 성분코드가 같은 다른 제품의 규칙을 빌려 써도 되는지 확인한다.

DUR 목록에 직접 연결된 품목을 골라, 그 품목이 없다고 치고 같은 성분코드의 다른 제품만으로 규칙을 되살려 비교한다.
이어서 ATC 코드가 같은 두 약이 실제로 성분을 나눠 갖는지 센다.
"""
import random
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from yakcheck import DB_PATH  # noqa: E402
from yakcheck.check import MIXED  # noqa: E402
from yakcheck.ingredient import base_ingredients  # noqa: E402

N = 1500
con = sqlite3.connect(DB_PATH)
codes, partner, other = defaultdict(set), defaultdict(set), {k: defaultdict(set) for k in ("노인주의", "연령금기")}
for i, c in con.execute("SELECT drug_id, code FROM drug_code"):
    codes[i].add(c)
for a, b in con.execute("SELECT a, b FROM pair"):
    partner[f"{a:09d}"].add(b)
    partner[f"{b:09d}"].add(a)
for c, kind in con.execute("SELECT code, kind FROM elderly"):
    other["노인주의"][c].add(kind)
for c, *r in con.execute("SELECT code, age, unit, op FROM age_rule"):
    other["연령금기"][c].add(tuple(r))
groups = defaultdict(list)
for i, code in con.execute("SELECT id, ingredient_code FROM drug WHERE in_dur = 1 AND ingredient_code IS NOT NULL"):
    groups[code].append(i)
items = [(k, i) for k, v in groups.items() if len(v) > 1 for i in v]
rng = random.Random(0)


def rules(table, ids):
    return set().union(*(table[c] for i in ids for c in codes[i]))


hit = own = lent = 0
same = dict.fromkeys(other, 0)
for k, i in rng.sample(items, N):
    rest = [j for j in groups[k] if j != i]
    a, b = rules(partner, [i]), rules(partner, rest)
    hit, own, lent = hit + len(a & b), own + len(a), lent + len(b)
    for name, t in other.items():
        same[name] += rules(t, [i]) == rules(t, rest)
print(f"대상 {len(items):,}개 중 {N:,}개. 병용금기 상대: 되살린 비율 {hit / own:.4%}, 빌려 온 것 중 맞는 비율 {hit / lent:.4%}")
for name, n in same.items():
    print(f"{name} 규칙이 똑같음: {n}/{N}")

atc = defaultdict(list)
for code, ing in con.execute("SELECT atc, ingredient FROM drug WHERE length(atc) = 7 AND ingredient IS NOT NULL"):
    if code[5:] not in MIXED:
        atc[code].append(base_ingredients(ing))
n = ok = 0
for v in atc.values():
    for _ in range(min(20, len(v) * (len(v) - 1) // 2)):
        a, b = rng.sample(v, 2)
        n, ok = n + 1, ok + bool(a & b)
print(f"ATC 7자리가 같은 두 약이 성분을 나눠 가짐: {ok:,}/{n:,}")
