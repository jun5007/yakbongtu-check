"""EXP-004: 성분중복 알림을 DUR 원본의 성분코드와 대조한다.

성분코드의 앞 4자리는 같은 성분 구성끼리 같다. 앱은 이 코드를 쓰지 않으므로 독립된 기준이 된다.
"""
import random
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from yakcheck import DB_PATH  # noqa: E402
from yakcheck.build_db import RAW, norm_code, pick, zip_members  # noqa: E402
from yakcheck.ingredient import base_ingredients  # noqa: E402

m = zip_members(RAW / "hira_dur.zip")
d = pick(m, "병용금기")
code = pd.concat([d[["제품코드" + s, "성분코드" + s]].set_axis(["p", "c"], axis=1) for s in "AB"]
                 + [pick(m, w)[["제품코드", "성분코드"]].set_axis(["p", "c"], axis=1)
                    for w in ("노인주의 품목", "노인주의(해열진통소염제)", "연령금기")]).dropna()
code = dict(zip(norm_code(code.p), code.c.str[:4]))
con = sqlite3.connect(DB_PATH)
items = [(code[p], base_ingredients(i)) for p, i in con.execute("SELECT code, ingredient FROM product") if p in code]
groups = defaultdict(list)
for c, ing in items:
    groups[c].append(ing)
rng = random.Random(0)
many = [c for c in groups if len(groups[c]) > 1]
n, missed = 0, defaultdict(int)
for c in many:  # 성분 구성마다 최대 20쌍. 흔한 성분이 결과를 지배하지 않게 한다
    for _ in range(min(20, len(groups[c]) * (len(groups[c]) - 1) // 2)):
        a, b = rng.sample(groups[c], 2)
        n += 1
        if not a & b:
            missed[c, tuple(sorted({*a, *b}))] += 1
print(f"제품 {len(items):,}개, 성분 구성 {len(groups)}가지")
print(f"성분코드가 같은 쌍 {n:,}개 중 알림 {n - sum(missed.values()):,}개")
for k, v in missed.items():
    print("  놓침", v, k)
names = defaultdict(set)
for c, ing in items:
    if len(ing) == 1:
        names[next(iter(ing))].add(c)
print("코드가 다른데 같은 성분으로 본 단일 성분:", {k: sorted(v) for k, v in names.items() if len(v) > 1})
