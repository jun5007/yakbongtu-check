"""EXP-007: 의약품 목록과 DUR 규칙이 얼마나 이어졌는지, 빠진 정보가 얼마나 되는지 센다."""
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from yakcheck import DB_PATH  # noqa: E402
from yakcheck.names import normalize, stem  # noqa: E402

con = sqlite3.connect(DB_PATH)
one = lambda q: con.execute(q).fetchone()[0]  # noqa: E731
print("규칙 행 수:", json.loads(one("SELECT value FROM meta WHERE key = '행 수'")))
d = pd.read_sql("SELECT * FROM drug WHERE listed = 1", con)
d["key"] = d.name.map(lambda n: normalize(stem(n)))
d["checkable"] = (d.in_dur == 1) | (d.peer == 2) | (d.ingredient.notna() & (d.peer == 0))
print("\n구분 | 허가 품목 | 이름으로 검색 | DUR 목록과 직접 연결 | 같은 성분코드로 연결 | 규칙 유무를 말할 수 있음 | 데이터 부족 | "
      "성분코드 없음 | 성분명 없음 | ATC 없음 | 제형 없음")
for kind, g in [("전체", d), *d.groupby("kind")]:
    p = [(g.key != "").mean(), g.in_dur.mean(), (g.peer == 2).mean(), g.checkable.mean(), (~g.checkable).mean(),
         g.ingredient_code.isna().mean(), g.ingredient.isna().mean(), g.atc.isna().mean(), g.form.isna().mean()]
    print(kind, f"{len(g):,}", *(f"{x:.1%}" for x in p), sep=" | ")
print("개수:", {"직접 연결": int(d.in_dur.sum()), "같은 성분코드": int((d.peer == 2).sum()),
              "함량·제형이 다른 제품만": int((d.peer == 1).sum()), "데이터 부족": int((~d.checkable).sum())})
g = d.groupby("key")
many = g.filter(lambda x: len(x) > 1)
print(f"\n이름이 같은 품목: {many.key.nunique()}개 이름, {len(many)}개 품목 ({len(many) / len(d):.1%}). "
      f"그중 성분코드가 서로 다른 이름 {(many.groupby('key').ingredient_code.nunique() > 1).sum()}개")
print("DUR 제품코드:", f"{one('SELECT count(*) FROM product'):,}개, 현재 허가 품목과 연결",
      f"{one('SELECT count(*) FROM product WHERE code IN (SELECT code FROM drug_code JOIN drug ON id = drug_id WHERE listed)'):,}개")
live = {int(c) for c, in con.execute("SELECT code FROM drug_code JOIN drug ON id = drug_id WHERE listed = 1 AND in_dur = 1")}
both = sum(a in live and b in live for a, b in con.execute("SELECT a, b FROM pair"))
print(f"양쪽 모두 현재 허가 품목인 병용금기: {both:,}개, 나머지는 취소된 제품이 낀 규칙")
