"""EXP-003: 가짜 약봉투로 OCR 도구를 비교한다. 실제 사진의 성능이 아니다.

사용: python scripts/eval_ocr.py EasyOCR PaddleOCR --bags 12 --start 2000
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from yakcheck.fake_bag import LEVELS, make_bag  # noqa: E402
from yakcheck.read_bag import ENGINES, MIN_LINE_SCORE, drug_lines  # noqa: E402
from yakcheck.search import ProductSearch  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("engines", nargs="+", choices=ENGINES)
p.add_argument("--bags", type=int, default=12)
p.add_argument("--start", type=int, default=2000, help="개발은 0번대, 평가는 2000번대(EXP-003)와 3000번대(EXP-008)")
p.add_argument("--min-score", type=float, default=MIN_LINE_SCORE)
p.add_argument("--show", action="store_true", help="틀린 것 보기")
a = p.parse_args()

search = ProductSearch()
print("도구 | 촬영 | 약 | 1순위 정답 | 3순위 안 정답 | 봉투당 엉뚱한 줄 | 장당 초")
for name in a.engines:
    read = ENGINES[name]
    read(make_bag(search.names, 0, "깨끗함").image)  # 모델을 미리 읽어 시간에서 뺀다
    for level in LEVELS:
        total = top1 = top3 = extra = 0
        spent = 0.0
        for seed in range(a.start, a.start + a.bags):
            bag = make_bag(search.names, seed, level)
            t = time.perf_counter()
            words = read(bag.image)
            spent += time.perf_counter() - t
            lines = drug_lines(words, search, a.min_score)
            firsts = {c[0].name for _, c in lines}
            anyof = {x.name for _, c in lines for x in c}
            total += len(bag.drugs)
            top1 += sum(d in firsts for d in bag.drugs)
            top3 += sum(d in anyof for d in bag.drugs)
            extra += sum(not {x.name for x in c} & set(bag.drugs) for _, c in lines)
            if a.show:
                for d in bag.drugs:
                    if d not in anyof:
                        print("   놓침", level, d, "| 줄:", [t for t, _ in lines][:8])
        print(f"{name} | {level} | {total} | {top1 / total:.1%} | {top3 / total:.1%} | "
              f"{extra / a.bags:.2f} | {spent / a.bags:.1f}", flush=True)
