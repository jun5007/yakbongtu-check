"""약 이름을 비교할 수 있는 꼴로 바꾼다."""
import re
import unicodedata


def stem(name):
    """'로슈바정20mg(로수바스타틴칼슘)_(20.8mg/1정)' -> '로슈바정20mg'"""
    return re.split(r"[_(]", name, maxsplit=1)[0].strip() or name.strip()


def normalize(text):
    t = unicodedata.normalize("NFKC", text).lower()
    t = re.sub(r"밀리그[램람]", "mg", t)
    t = re.sub(r"마이크로그[램람]|[µμ]g", "ug", t)
    return re.sub(r"[^0-9a-z가-힣.]", "", t)
