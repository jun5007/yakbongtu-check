"""약봉투 통합 안전 점검: DUR 공공데이터 조회."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "processed" / "dur.sqlite"
