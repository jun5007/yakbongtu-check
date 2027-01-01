"""틀리게 적히거나 잘못 읽힌 약 이름으로 제품 후보를 찾는다."""
import re
import sqlite3
import unicodedata
from collections import defaultdict
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer

from . import DB_PATH


MIN_SCORE = 0.15   # 이보다 낮으면 관계없는 이름으로 본다


@dataclass(frozen=True)
class Candidate:
    name: str          # 괄호 앞의 제품명
    codes: tuple       # 이 이름을 쓰는 제품코드 전체 (포장과 함량 차이 포함)
    ingredient: str
    score: float       # 0~1, 1이면 이름이 같음


def stem(name):
    """'로슈바정20mg(로수바스타틴칼슘)_(20.8mg/1정)' -> '로슈바정20mg'"""
    return re.split(r"[_(]", name, maxsplit=1)[0].strip() or name.strip()


def normalize(text):
    t = unicodedata.normalize("NFKC", text).lower()
    t = re.sub(r"밀리그[램람]", "mg", t)
    t = re.sub(r"마이크로그[램람]|[µμ]g", "ug", t)
    return re.sub(r"[^0-9a-z가-힣.]", "", t)


def _pieces(s, sizes):
    s = f" {s} "
    return [g for n in sizes for i in range(len(s) - n + 1) if (g := s[i:i + n]).strip()]


def grams(key):
    """글자 1~3개 조각과 자모 3개 조각. 사진에서는 '렉'을 '텍'으로 읽는 식으로 자모만 틀리는 일이 많다."""
    jamo = unicodedata.normalize("NFD", key)
    return _pieces(key, (1, 2, 3)) + ["j" + g for g in _pieces(jamo, (3,))]


class ProductSearch:
    def __init__(self, db=DB_PATH):
        groups, ingredient = defaultdict(list), {}
        con = sqlite3.connect(db)
        for code, name, ing in con.execute("SELECT code, name, ingredient FROM product ORDER BY code"):
            groups[stem(name)].append(code)
            ingredient.setdefault(stem(name), ing or "")
        con.close()
        self.names = sorted(groups)
        self.groups, self.ingredient = groups, ingredient
        self.keys = [normalize(n) for n in self.names]
        self.vec = TfidfVectorizer(analyzer=grams)
        self.matrix = self.vec.fit_transform(self.keys)

    def find(self, query, k=3):
        key = normalize(query)
        if not key:
            return []
        scores = (self.matrix @ self.vec.transform([key]).T).toarray().ravel()
        near = scores.argsort()[::-1][:50].tolist()  # 점수순 50개 안에서 동점을 정리
        order = sorted(near, key=lambda i: (self.keys[i] != key, -scores[i], self.names[i]))
        return [Candidate(self.names[i], tuple(self.groups[self.names[i]]), self.ingredient[self.names[i]],
                          1.0 if self.keys[i] == key else min(float(scores[i]), 0.99))
                for i in order[:k] if scores[i] >= MIN_SCORE]
