"""개발용 가짜 약봉투 이미지를 만든다.

약 이름만 DUR 목록의 실제 제품명이고 환자, 약국, 날짜, 용법은 모두 지어낸 것이다.
진짜로 오해하지 않도록 모든 이미지에 가짜라고 적는다.
"""
import random
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1100, 1500
LEVELS = ("깨끗함", "보통", "어려움")
FONT_FILES = [  # (보통, 굵게)
    ("/usr/share/fonts/truetype/nanum/NanumGothic.ttf", "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"),
    ("/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf", "/usr/share/fonts/truetype/nanum/NanumBarunGothicBold.ttf"),
    ("/usr/share/fonts/truetype/nanum/NanumSquareR.ttf", "/usr/share/fonts/truetype/nanum/NanumSquareB.ttf"),
    ("C:/Windows/Fonts/malgun.ttf", "C:/Windows/Fonts/malgunbd.ttf"),
    ("/System/Library/Fonts/AppleSDGothicNeo.ttc", "/System/Library/Fonts/AppleSDGothicNeo.ttc"),
]


@dataclass(frozen=True)
class Bag:
    image: np.ndarray   # BGR
    drugs: tuple        # 정답 제품명


def _fonts(rng):
    found = [f for f in FONT_FILES if all(Path(p).exists() for p in f)]
    if not found:
        raise RuntimeError("한글 글꼴을 찾지 못했습니다. 나눔글꼴을 설치하세요.")
    regular, bold = rng.choice(found)
    return lambda size, b=False: ImageFont.truetype(bold if b else regular, size)


def _fit(draw, text, font, size, width, bold=False):
    """칸보다 길면 글자를 줄인다. 실제 약봉투도 긴 이름은 작게 찍힌다."""
    while size > 18 and draw.textlength(text, font=font(size, bold)) > width:
        size -= 1
    return font(size, bold)


def draw_bag(names, rng):
    """왜곡이 없는 약봉투 한 장을 그린다."""
    f = _fonts(rng)
    paper = rng.choice([(255, 255, 255), (253, 251, 243), (244, 249, 253)])
    ink = rng.choice([(25, 25, 30), (20, 40, 110), (20, 90, 70)])
    im = Image.new("RGB", (WIDTH, HEIGHT), paper)
    d = ImageDraw.Draw(im)
    d.text((WIDTH / 2, 90), rng.choice(["내 복 약", "약 봉 투", "조제약"]), font=f(64, True), fill=ink, anchor="mm")
    d.text((WIDTH / 2, 150), "연습용 가짜 약봉투 (실제 처방 아님)", font=f(24), fill=(150, 60, 60), anchor="mm")
    days = rng.choice([3, 5, 7, 14, 30])
    d.text((70, 200), f"성명  {rng.choice(['김가상', '이연습', '박예시', '최견본'])} 님", font=f(32, True), fill=(20, 20, 20))
    d.text((620, 200), f"조제일자  2027-01-{rng.randint(1, 28):02d}", font=f(26), fill=(20, 20, 20))
    d.text((70, 255), f"하루 {rng.choice([1, 2, 3])}회  {days}일분  식후 30분", font=f(28), fill=(20, 20, 20))

    top, left, right = 330, 60, WIDTH - 60
    ruled = rng.random() < 0.6
    cols = [(left + 15, "약품명"), (720, "투약량"), (850, "횟수"), (960, "일수")]
    d.rectangle((left, top, right, top + 50), fill=ink)
    for x, t in cols:
        d.text((x, top + 25), t, font=f(25, True), fill="white", anchor="lm")
    size, row = rng.choice([28, 31, 34]), rng.choice([105, 120])
    y = top + 50
    for name in names:
        label = (rng.choice(["", "", "· "]) + name)
        d.text((left + 15, y + 38), label, font=_fit(d, label, f, size, 625, True), fill=(15, 15, 15), anchor="lm")
        d.text((left + 20, y + 78), rng.choice(["충분한 물과 함께 복용하세요", "정해진 시간에 드세요", "실온 보관"]),
               font=f(20), fill=(90, 90, 90), anchor="lm")
        for (x, _), v in zip(cols[1:], ("1", str(rng.choice([1, 2, 3])), str(days))):
            d.text((x + 20, y + 42), v, font=f(27), fill=(20, 20, 20), anchor="lm")
        y += row
        if ruled:
            d.line((left, y, right, y), fill=(170, 170, 170), width=2)
    d.rectangle((left, top, right, y), outline=ink, width=3)
    d.text((WIDTH / 2, HEIGHT - 120), "가상약국", font=f(40, True), fill=ink, anchor="mm")
    d.text((WIDTH / 2, HEIGHT - 70), "가상시 연습구 예시로 1   전화 000-0000-0000", font=f(22), fill=(60, 60, 60), anchor="mm")
    return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


def photograph(image, level, rng):
    """휴대전화로 찍은 것처럼 기울기, 원근, 그림자, 흐림, 잡음을 넣는다."""
    if level == "깨끗함":
        return image
    hard = level == "어려움"
    noise = np.random.default_rng(rng.randrange(2**32))
    h, w = image.shape[:2]
    pad = 90
    shift = 55 if hard else 18
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([[x + pad + rng.uniform(-shift, shift), y + pad + rng.uniform(-shift, shift)] for x, y in src])
    turn = cv2.getRotationMatrix2D((w / 2 + pad, h / 2 + pad), rng.uniform(-5, 5) if hard else rng.uniform(-2, 2), 1)
    m = np.vstack([turn, [0, 0, 1]]) @ cv2.getPerspectiveTransform(src, dst)
    desk = tuple(rng.randint(70, 160) for _ in range(3))
    out = cv2.warpPerspective(image, m, (w + 2 * pad, h + 2 * pad), borderValue=desk).astype(np.float32)
    hh, ww = out.shape[:2]
    a = rng.uniform(0, 2 * np.pi)
    yy, xx = np.mgrid[0:hh, 0:ww]
    ramp = (xx / ww - .5) * np.cos(a) + (yy / hh - .5) * np.sin(a)
    strength = 0.55 if hard else 0.25
    out *= (1 - strength * (ramp - ramp.min()) / np.ptp(ramp))[..., None]
    if hard:  # 손 그림자처럼 경계가 있는 어두운 띠
        edge = 1 / (1 + np.exp(-(ramp - rng.uniform(-.2, .2)) * 60))
        out *= (1 - 0.3 * edge)[..., None]
    out = cv2.GaussianBlur(out, (0, 0), rng.uniform(1.3, 1.9) if hard else rng.uniform(.6, 1))
    out += noise.normal(0, 9 if hard else 4, out.shape)
    out = np.clip(out, 0, 255).astype(np.uint8)
    _, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 45 if hard else 75])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def make_bag(all_names, seed, level):
    """같은 seed면 정도(level)가 달라도 같은 약봉투다. 그래야 촬영 조건만 비교할 수 있다."""
    rng = random.Random(seed)
    oral = [n for n in all_names if ("정" in n or "캡슐" in n) and "주사" not in n and len(n) <= 28]
    names = rng.sample(oral, rng.randint(3, 6))
    clean = draw_bag(names, rng)
    return Bag(photograph(clean, level, random.Random(f"{seed}-{level}")), tuple(names))
