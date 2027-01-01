"""EXP-005: 허가가 살아 있는 의약품 중 이 앱에서 이름을 찾을 수 있는 비율과, 노인주의 문구가 얼마나 겹치는지 센다.

심평원 의약품표준코드 파일(data.go.kr 15067462, 약 55MB)이 필요하다. 없으면 내려받는다. 앱 실행에는 필요 없다.
"""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from download_data import RAW, download  # noqa: E402
from yakcheck import DB_PATH  # noqa: E402
from yakcheck.build_db import norm_code, read_csv  # noqa: E402

download("15067462", "standard_codes.csv")
d = read_csv((RAW / "standard_codes.csv").read_bytes())
d = d[d["취소일자"].isna() & d["전문일반구분"].isin(["전문의약품", "일반의약품"])
      & (d["일련번호생략사유"] != "수출용의약품")]
con = sqlite3.connect(DB_PATH)
known = {c for c, in con.execute("SELECT code FROM product")}
# 표준코드 13자리 = 국가 3 + 업체와 품목 9 + 검사숫자 1. 제품코드는 가운데 9자리와 같은 체계다
hit = (d["표준코드"].str[3:12].isin(known) | d["대표코드"].str[3:12].isin(known)
       | norm_code(d["제품코드(개정후)"].fillna("")).isin(known))
item = d.assign(hit=hit).groupby("품목기준코드").agg(
    hit=("hit", "any"), kind=("전문일반구분", "first"), name=("한글상품명", "first"))
print(f"앱의 제품 {len(known):,}개 중 표준코드 파일에서 확인된 것 "
      f"{len(known & (set(d['표준코드'].str[3:12]) | set(d['대표코드'].str[3:12]) | set(norm_code(d['제품코드(개정후)'].fillna('')))) ):,}개")
for kind, g in [("전체", item), *item.groupby("kind")]:
    print(f"{kind}: 품목 {len(g):,}개 중 찾을 수 있음 {g.hit.sum():,}개 ({g.hit.mean():.1%})")
print("못 찾는 예:", item[~item.hit].name.sample(8, random_state=0).tolist())
print("노인주의", con.execute("SELECT count(*), count(DISTINCT text) FROM elderly").fetchone(), "(약 수, 서로 다른 문구 수)")
