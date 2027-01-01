"""내려받은 원본으로 data/processed/dur.sqlite를 만든다."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from yakcheck.build_db import build  # noqa: E402

if __name__ == "__main__":
    for table, n in build().items():
        print(f"{table}: {n:,}")
