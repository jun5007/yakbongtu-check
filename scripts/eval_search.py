"""EXP-001: 약 이름을 일부러 망가뜨린 뒤 원래 제품을 찾는지 잰다. 실제 사진 인식 성능이 아니다."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from yakcheck.search import ProductSearch, normalize  # noqa: E402

rng = random.Random(0)


def damage(s, times):
    s = list(s)
    for _ in range(times):
        i, op = rng.randrange(len(s)), rng.choice("dsr")
        if op == "d" and len(s) > 3:
            del s[i]
        elif op == "s" and i < len(s) - 1:
            s[i], s[i + 1] = s[i + 1], s[i]
        else:  # 모양이 비슷한 다른 글자로 바꿈
            s[i] = chr(min(ord(s[i]) + rng.choice([1, 4, 28]), 0xD7A3)) if "가" <= s[i] <= "힣" else "0"
    return "".join(s)


engine = ProductSearch()
exact = set(engine.keys)
sample = rng.sample(engine.names, 1000)
print(f"제품명 {len(engine.names):,}개 중 {len(sample):,}개")
print("망가뜨린 횟수 | 정확히 일치만 | 1순위 정답 | 3순위 안 정답")
for times in (0, 1, 2, 3):
    plain = top1 = top3 = 0
    for name in sample:
        q = damage(name, times)
        plain += normalize(q) == normalize(name)
        names = [c.name for c in engine.find(q)]
        top1 += names[:1] == [name]
        top3 += name in names
    print(f"{times} | {plain / 10:.1f}% | {top1 / 10:.1f}% | {top3 / 10:.1f}%")
