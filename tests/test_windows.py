from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_설치_파일에는_한글을_쓰지_않는다():
    """한국어 윈도우의 pip는 이 파일을 cp949로 읽어서 UTF-8 한글이 있으면 설치가 멈춘다."""
    for name in ("requirements.txt", "requirements-ocr.txt", "pytest.ini"):
        assert (ROOT / name).read_bytes().isascii(), name
