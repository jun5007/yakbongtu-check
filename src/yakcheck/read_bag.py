"""약봉투 사진에서 글자를 읽고 약 이름 후보를 고른다."""
import re
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Word:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float


def open_photo(file, max_side=2000):
    """휴대전화 사진의 회전 정보를 반영하고 너무 크면 줄인다."""
    import cv2
    import numpy as np
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(file)).convert("RGB")
    im.thumbnail((max_side, max_side))
    return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


@lru_cache
def _easyocr():
    import easyocr
    return easyocr.Reader(["ko", "en"], gpu=False, verbose=False)


def read_easyocr(image):
    out = []
    for box, text, _ in _easyocr().readtext(image):
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        out.append(Word(text, min(xs), min(ys), max(xs), max(ys)))
    return out


@lru_cache
def _paddle():
    from paddleocr import PaddleOCR
    return PaddleOCR(text_detection_model_name="PP-OCRv5_mobile_det",
                     text_recognition_model_name="korean_PP-OCRv5_mobile_rec",  # lang="korean"은 모델 이름을 지정하면 무시됨
                     use_doc_orientation_classify=False, use_doc_unwarping=False,
                     use_textline_orientation=False, enable_mkldnn=False)


def read_paddle(image):
    r = _paddle().predict(image)[0]
    return [Word(t, *map(float, b)) for t, b in zip(r["rec_texts"], r["rec_boxes"])]


def read_tesseract(image):
    import csv
    import io
    import subprocess

    import cv2
    png = cv2.imencode(".png", image)[1].tobytes()
    tsv = subprocess.run(["tesseract", "-", "-", "-l", "kor+eng", "--psm", "11", "tsv"],
                         input=png, capture_output=True, check=True).stdout.decode("utf-8")
    out = []
    for r in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        if (r["text"] or "").strip():
            x, y, w, h = (float(r[k]) for k in ("left", "top", "width", "height"))
            out.append(Word(r["text"], x, y, x + w, y + h))
    return out


ENGINES = {"EasyOCR": read_easyocr, "PaddleOCR": read_paddle, "Tesseract": read_tesseract}


def join_words(words):
    """한 이름이 여러 조각으로 읽히면 같은 줄에서 가까운 것끼리 붙인다."""
    lines = []
    for w in sorted(words, key=lambda w: w.x0):
        h = w.y1 - w.y0
        best = None
        for line in lines:
            last = line[-1]
            lh = last.y1 - last.y0
            same_row = abs((w.y0 + w.y1) - (last.y0 + last.y1)) / 2 < 0.5 * min(h, lh)
            if same_row and -0.5 * lh < w.x0 - last.x1 < 1.0 * max(h, lh):
                best = line
        if best is not None:
            best.append(w)
        else:
            lines.append([w])
    lines.sort(key=lambda ln: ln[0].y0)
    return ["".join(w.text for w in ln) for ln in lines]


HANGUL = re.compile(r"[가-힣]")
MIN_LINE_SCORE = 0.5  # 0.45 아래면 "실온 보관", "내복약"이 약으로 잡히고, 0.6부터는 약을 놓친다 (EXP-008)


def drug_lines(words, engine, min_score=MIN_LINE_SCORE):
    """읽은 줄 가운데 약 이름으로 보이는 것만 [(읽은 글자, 후보들)]로 돌려준다."""
    out = []
    for text in join_words(words):
        text = text.strip(" ·.-•*")
        if len(HANGUL.findall(text)) < 3:  # '캡슐' 같은 낱말로 거르면 '캠슐'로 읽힌 약을 놓친다
            continue
        cands = engine.find(text)
        if cands and cands[0].score >= min_score:
            out.append((text, cands))
    return out
