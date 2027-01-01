"""공공데이터포털에서 DUR 목록과 의약품표준코드 원본 파일을 내려받는다. 로그인과 인증키가 필요 없다."""
import http.client
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
BASE = "https://www.data.go.kr"
FILES = {"15127983": "hira_dur.zip", "15089525": "kids_interactions.csv",
         "15067462": "standard_codes.csv"}


def get(url, tries=12):
    """연결이 자주 끊기는 서버라서 여러 번 다시 시도한다."""
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except (OSError, http.client.HTTPException) as e:
            print(f"  다시 시도 {n + 1}/{tries}: {e}")
            time.sleep(min(2 * (n + 1), 10))
    raise SystemExit(f"내려받지 못했습니다: {url}")


def download(pk, name):
    target = RAW / name
    if target.exists() and "--force" not in sys.argv:
        print(f"{name}: 이미 있음")
        return
    page = get(f"{BASE}/data/{pk}/fileData.do").decode("utf-8", "replace")
    m = re.search(r"fn_fileDataDown\('\d+',\s*'([^']*)',\s*'[^']*',\s*'([^']*)'", page)
    if not m:
        raise SystemExit(f"{pk}: 페이지 구조가 바뀌었습니다. 직접 내려받아 {target}로 저장하세요.")
    info = json.loads(get(
        f"{BASE}/tcs/dss/selectFileDataDownload.do"
        f"?publicDataPk={pk}&publicDataDetailPk={m[1]}&fileDetailSn={m[2]}"))
    body = get(f"{BASE}/cmm/cmm/fileDownload.do"
               f"?atchFileId={info['atchFileId']}&fileDetailSn={info.get('fileDetailSn') or 1}")
    if len(body) < 1_000_000:
        raise SystemExit(f"{pk}: 파일이 너무 작습니다({len(body)}바이트). 오류 페이지일 수 있습니다.")
    RAW.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(".part")
    part.write_bytes(body)
    part.replace(target)
    print(f"{name}: {len(body):,}바이트")


if __name__ == "__main__":
    for pk, name in FILES.items():
        download(pk, name)
