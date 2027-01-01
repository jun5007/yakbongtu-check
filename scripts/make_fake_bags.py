"""가짜 약봉투 이미지를 data/processed/fake_bags에 만든다. 앱에 올려 시험해 볼 때 쓴다."""
import json
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from yakcheck.fake_bag import LEVELS, make_bag  # noqa: E402
from yakcheck.search import ProductSearch  # noqa: E402

out = ROOT / "data/processed/fake_bags"
out.mkdir(parents=True, exist_ok=True)
names, answers = ProductSearch().names, {}
for seed in range(int(sys.argv[1]) if len(sys.argv) > 1 else 5):
    for n, level in enumerate(LEVELS):
        bag = make_bag(names, seed, level)
        file = f"bag{seed:03d}_{n}.jpg"  # 0 깨끗함, 1 보통, 2 어려움
        (out / file).write_bytes(cv2.imencode(".jpg", bag.image)[1].tobytes())
        answers[file] = bag.drugs
(out / "answers.json").write_text(json.dumps(answers, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{len(answers)}장을 {out}에 만들었습니다.")
