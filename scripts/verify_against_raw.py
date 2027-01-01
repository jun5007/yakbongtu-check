"""앱의 점검 결과를 원본 CSV와 대조한다. pandas 없이 원본을 따로 읽어 확인한다."""
import csv
import io
import random
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from yakcheck.check import check  # noqa: E402

N = 300


def rows():
    with open(ROOT / "data/raw/kids_interactions.csv", encoding="cp949", newline="") as f:
        yield from ((r["제품코드A"], r["제품코드B"], r["금기사유"]) for r in csv.DictReader(f))
    with zipfile.ZipFile(ROOT / "data/raw/hira_dur.zip") as z:
        for i in z.infolist():
            name = i.filename if i.flag_bits & 0x800 else i.filename.encode("cp437").decode("cp949")
            if "병용금기" in name:
                head = z.open(i).read(3)
                enc = "utf-8-sig" if head == b"\xef\xbb\xbf" else "cp949"
                with z.open(i) as f:
                    for r in csv.DictReader(io.TextIOWrapper(f, enc, newline="")):
                        if r["제품코드A"]:
                            yield r["제품코드A"], r["제품코드B"], r["상세정보"]


truth = {}
for a, b, reason in rows():
    truth.setdefault(frozenset((a.zfill(9), b.zfill(9))), set()).add(reason.strip())
rng = random.Random(0)
codes = sorted({c for p in truth for c in p})
pairs = rng.sample(sorted(truth, key=sorted), N)
clean = []
while len(clean) < N:
    p = frozenset(rng.sample(codes, 2))
    if p not in truth:
        clean.append(p)


def run(p):
    a, b = sorted(p)
    return [f for f in check([(a, (a,)), (b, (b,))]) if f.kind == "병용금기"]


hit = sum(bool(run(p)) and run(p)[0].reason.strip() in truth[p] for p in pairs)
quiet = sum(not run(p) for p in clean)
print(f"원본의 금기 쌍 {len(truth):,}개, 설명이 둘 이상인 쌍 {sum(len(v) > 1 for v in truth.values()):,}개")
print(f"금기 쌍을 찾고 사유도 원본과 같음: {hit}/{N}")
print(f"금기가 아닌 쌍에서 조용함: {quiet}/{N}")
sys.exit(hit != N or quiet != N)
