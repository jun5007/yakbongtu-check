"""틀리게 적히거나 잘못 읽힌 약 이름으로 제품 후보를 찾는다.

1단계: 글자와 자모 조각의 TF-IDF로 가까운 50개를 고른다.
2단계: 자모 단위 편집 거리를 섞어 다시 줄 세운다.
방법을 고른 근거는 docs/04_experiments/EXPERIMENT_TRACKING.md의 EXP-006에 있다.
"""
import sqlite3
import unicodedata
from collections import defaultdict
from dataclasses import dataclass

from rapidfuzz import fuzz
from sklearn.feature_extraction.text import TfidfVectorizer

from . import DB_PATH
from .names import normalize, stem

MIN_SCORE = 0.35  # 이보다 낮으면 관계없는 이름으로 본다
POOL = 50
TFIDF_WEIGHT = 0.7  # 나머지 0.3은 편집 거리. 개발용 이름으로 고른 값


@dataclass(frozen=True)
class Candidate:
    id: int
    name: str          # 괄호 앞의 제품명
    codes: tuple       # 이 품목의 제품코드 (포장 차이 포함)
    score: float       # 0~1, 1이면 이름이 같음
    company: str = ""
    kind: str = ""
    form: str = ""
    spec: str = ""
    ingredient_code: str = ""
    atc: str = ""
    ingredient: str = ""
    listed: bool = True
    in_dur: bool = False
    peer: int = 0


def _pieces(s, sizes):
    s = f" {s} "
    return [g for n in sizes for i in range(len(s) - n + 1) if (g := s[i:i + n]).strip()]


def jamo(key):
    return unicodedata.normalize("NFD", key)


def grams(key):
    """글자 1~3개 조각과 자모 3개 조각. 사진에서는 '렉'을 '텍'으로 읽는 식으로 자모만 틀리는 일이 많다."""
    return _pieces(key, (1, 2, 3)) + ["j" + g for g in _pieces(jamo(key), (3,))]


class ProductSearch:
    def __init__(self, db=DB_PATH):
        con = sqlite3.connect(db)
        codes = defaultdict(list)
        for i, c in con.execute("SELECT drug_id, code FROM drug_code ORDER BY code"):
            codes[i].append(c)
        self.drugs = [Candidate(i, stem(name), tuple(codes[i]), 0.0, *(x or "" for x in rest[:7]), bool(rest[7]), bool(rest[8]), rest[9])
                      for i, name, *rest in con.execute(
                          "SELECT id, name, company, kind, form, spec, ingredient_code, atc, ingredient,"
                          " listed, in_dur, peer FROM drug ORDER BY id")]
        con.close()
        self.names = sorted({d.name for d in self.drugs})
        self.keys = [normalize(d.name) for d in self.drugs]
        self.jamo = [jamo(k) for k in self.keys]
        self.same = defaultdict(list)
        for i, k in enumerate(self.keys):
            self.same[k].append(i)
        self.vec = TfidfVectorizer(analyzer=grams)
        self.matrix = self.vec.fit_transform(self.keys)

    def near(self, key):
        """TF-IDF 점수가 높은 순서의 번호와 전체 점수."""
        scores = (self.matrix @ self.vec.transform([key]).T).toarray().ravel()
        return scores.argsort()[::-1][:POOL].tolist(), scores

    def sure(self, query):
        """적은 이름과 똑같은 품목이 하나뿐일 때만 그 품목. 그 밖에는 사람이 골라야 한다."""
        hit = [c for c in self.find(query, k=2) if c.score == 1.0]
        return hit[0] if len(hit) == 1 else None

    def find(self, query, k=3):
        """이름이 같은 품목이 여럿이면 k보다 많아도 모두 돌려준다. 함량이나 회사가 다를 수 있기 때문이다."""
        key = normalize(stem(query))
        if not key:
            return []
        exact = self.same.get(key, [])
        pool, scores = self.near(key)
        q = jamo(key)

        def score(i):
            return TFIDF_WEIGHT * float(scores[i]) + (1 - TFIDF_WEIGHT) * fuzz.ratio(q, self.jamo[i]) / 100
        ranked = sorted(((score(i), i) for i in pool if i not in set(exact)), key=lambda x: (-x[0], self.keys[x[1]], x[1]))
        out = [(1.0, i) for i in exact]
        out += [(min(s, 0.99), i) for s, i in ranked if s >= MIN_SCORE][:max(0, k - len(out))]
        return [Candidate(**{**self.drugs[i].__dict__, "score": s}) for s, i in out]
