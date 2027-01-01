"""EXP-006: 이름 찾기 방법을 오류 유형별로 비교한다. 오류는 인위적으로 만든 것이며 실제 사진 성능이 아니다.

사용: python scripts/eval_search.py --split dev   (방법과 기준값을 고를 때)
      python scripts/eval_search.py --split test  (고른 뒤 한 번만)
"""
import argparse
import random
import sys
import time
import unicodedata
from pathlib import Path

import numpy as np
from rapidfuzz import fuzz, process
from rapidfuzz.distance import JaroWinkler
from sklearn.feature_extraction.text import TfidfVectorizer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from yakcheck.names import normalize, stem  # noqa: E402
from yakcheck.search import _pieces, jamo, ProductSearch  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--split", choices=["dev", "test"], default="dev")
p.add_argument("--n", type=int, default=200, help="오류 유형마다 쓸 품목 수")
a = p.parse_args()

E = ProductSearch()
KEYS = E.keys
order = [i for i, d in enumerate(E.drugs) if d.listed]
random.Random(0).shuffle(order)
half = len(order) // 2
pool = order[:half] if a.split == "dev" else order[half:]   # 개발과 평가에 쓰는 품목이 겹치지 않는다
rng = random.Random(1 if a.split == "dev" else 2)

LOOKS = [("렉", "텍"), ("캡", "캠"), ("슐", "술"), ("록", "룩"), ("로", "르"), ("세", "새"), ("에", "애"), ("페", "폐"),
         ("티", "타"), ("프", "포"), ("트", "드"), ("린", "련"), ("0", "O"), ("1", "l"), ("5", "S"), ("정", "점"),
         ("신", "산"), ("라", "리"), ("스", "즈"), ("브", "보")]
FORMS = [("서방정", "정"), ("연질캡슐", "캡슐"), ("캡슐", "정"), ("건조시럽", "시럽"), ("시럽", "현탁액"),
         ("크림", "연고"), ("연고", "크림"), ("정", "캡슐")]


def hangul(s):
    return [i for i, c in enumerate(s) if "가" <= c <= "힣"]


def typo(s):
    i = rng.choice(hangul(s))
    c = ord(s[i]) - 0xAC00
    lead, vowel, tail = c // 588, c % 588 // 28, c % 28
    part = rng.randrange(3)
    if part == 0:
        lead = rng.choice([x for x in range(19) if x != lead])
    elif part == 1:
        vowel = rng.choice([x for x in range(21) if x != vowel])
    else:
        tail = rng.choice([x for x in (0, 1, 4, 8, 16, 17, 19, 21) if x != tail])
    return s[:i] + chr(0xAC00 + lead * 588 + vowel * 28 + tail) + s[i + 1:]


def drop(s):
    i = rng.choice(hangul(s))
    return s[:i] + s[i + 1:]


def looks(s):
    hit = [(x, y) for p in LOOKS for x, y in (p, p[::-1]) if x in s]
    for x, y in rng.sample(hit, min(len(hit), 2)):
        s = s.replace(x, y, 1)
    return s if hit else None


def digit(s):
    i = [i for i, c in enumerate(s) if c.isdigit()]
    if not i:
        return None
    i = rng.choice(i)
    return s[:i] + rng.choice([x for x in "0123456789" if x != s[i]]) + s[i + 1:]


def form(s):
    for x, y in FORMS:
        if x in s:
            return s.replace(x, y, 1)


def similar(s, i):
    """자모 한두 개만 다른 다른 제품이 있는 이름에 오타를 낸다."""
    me = jamo(KEYS[i])
    near = process.extract(me, E.jamo, scorer=fuzz.ratio, limit=6)
    return typo(s) if any(90 <= sc < 100 for _, sc, _ in near) else None


def company(s, i):
    c = E.drugs[i].company.replace("(주)", "").replace("주식회사", "").strip()
    return f"{c} {s}" if c else None


CASES = {
    "원래 이름": lambda s, i: s,
    "띄어쓰기와 단위 표기": lambda s, i: " ".join(s.replace("밀리그램", "mg").replace("밀리그람", "MG")),
    "한글 오타 1개": lambda s, i: typo(s),
    "글자 누락 1개": lambda s, i: drop(s),
    "비슷한 모양 혼동 2개": lambda s, i: looks(s),
    "숫자·함량 오류": lambda s, i: digit(s),
    "비슷한 제품이 있는 이름의 오타": similar,
    "제형 혼동": lambda s, i: form(s),
    "앞에 제조사 이름": company,
}


def char_grams(k):
    return _pieces(k, (1, 2, 3))


vec = TfidfVectorizer(analyzer=char_grams)
M = vec.fit_transform(KEYS)


def same(key):
    return [(1.0, i) for i in E.same.get(key, [])]


def ranked(scores, key):
    top = np.argsort(-scores, kind="stable")[:10].tolist()
    ex = same(key)
    got = {i for _, i in ex}
    return ex + [(float(scores[i]), i) for i in top if i not in got and scores[i] > 0]


RAW_NAMES = {}
for i, d in enumerate(E.drugs):
    RAW_NAMES.setdefault(d.name, []).append(i)
INDEX = {d.id: i for i, d in enumerate(E.drugs)}


def fuzzy(scorer, units, unit):
    def run(q):
        key = normalize(stem(q))
        got = process.extract(unit(key), units, scorer=scorer, limit=10)
        ex = same(key)
        seen = {i for _, i in ex}
        return ex + [(s, i) for _, s, i in got if i not in seen and s > 0]
    return run


METHODS = {
    "글자 그대로 일치": lambda q: [(1.0, i) for i in RAW_NAMES.get(q, [])],
    "정규화 후 일치": lambda q: same(normalize(stem(q))),
    "TF-IDF 글자": lambda q: ranked((M @ vec.transform([normalize(stem(q))]).T).toarray().ravel(), normalize(stem(q))),
    "TF-IDF 글자+자모 (V1)": lambda q: ranked(E.near(normalize(stem(q)))[1], normalize(stem(q))),
    "편집 거리 (자모)": fuzzy(fuzz.ratio, E.jamo, jamo),
    "Jaro-Winkler (자모)": fuzzy(JaroWinkler.normalized_similarity, E.jamo, jamo),
    "TF-IDF + 편집 거리 (V2)": lambda q: [(c.score, INDEX[c.id]) for c in E.find(q, k=10)],
}

queries = []
for name, make in CASES.items():
    n = 0
    for i in rng.sample(pool, len(pool)):
        s = E.drugs[i].name
        if len(hangul(s)) < 3:
            continue
        q = make(s, i)
        if q is None or (name != "원래 이름" and q == s):
            continue
        queries.append((name, q, i))
        n += 1
        if n == a.n:
            break
    print(f"{name}: {n}개, 예: {E.drugs[queries[-1][2]].name} -> {queries[-1][1]}")

print(f"\n{a.split}, 전체 {len(E.drugs):,}개 품목에서 찾음. 이름이 같은 품목은 같은 답으로 봄")
print("방법 | 오류 유형 | 1순위 | 3순위 | MRR | 후보 없음 | 다른 약과 이름이 똑같음 | 평균 ms | p95 ms")
for m, run in METHODS.items():
    rows = []
    for case, q, i in queries:
        t = time.perf_counter()
        got = run(q)
        ms = (time.perf_counter() - t) * 1000
        keys = list(dict.fromkeys(KEYS[j] for _, j in got))
        rank = keys.index(KEYS[i]) + 1 if KEYS[i] in keys else 0
        # 앱이 자동으로 고를 수 있는 것은 이름이 완전히 같을 때뿐이다. 그때 다른 약이면 잘못된 자동 선택이다
        wrong = bool(got) and got[0][0] == 1.0 and KEYS[got[0][1]] != KEYS[i]
        rows.append((case, rank == 1, 0 < rank <= 3, 1 / rank if rank else 0, not got, wrong, ms))
    for case in ["전체", *CASES]:
        r = [x[1:] for x in rows if case in ("전체", x[0])]
        if r:
            x = np.array(r, float)
            print(f"{m} | {case} | {x[:, 0].mean():.1%} | {x[:, 1].mean():.1%} | {x[:, 2].mean():.3f} | {x[:, 3].mean():.1%} | "
                  f"{x[:, 4].mean():.1%} | {x[:, 5].mean():.1f} | {np.percentile(x[:, 5], 95):.1f}", flush=True)
