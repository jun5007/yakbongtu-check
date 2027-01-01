"""병원과 약국에 보여 줄 수 있는 한 장짜리 요약을 만든다. 이름이나 사진 같은 개인정보는 받지도 넣지도 않는다."""
from html import escape

CAUTION = ("이 요약은 진단이나 처방이 아닙니다. 규칙이 발견되지 않은 약도 안전하다는 뜻이 아닙니다. "
           "복용을 임의로 중단하지 말고 의사나 약사와 상담하세요.")
STYLE = """body{font-family:'Malgun Gothic','Apple SD Gothic Neo','NanumGothic',sans-serif;max-width:820px;margin:24px auto;
padding:0 16px;color:#111;line-height:1.5}table{border-collapse:collapse;width:100%}
th,td{border:1px solid #999;padding:6px 8px;text-align:left;vertical-align:top}th{background:#eee}
li{margin:6px 0}small{color:#444}.box{border:1px solid #999;padding:8px 12px;margin:8px 0;break-inside:avoid}
@media print{body{margin:0}}"""


def make_html(rows, findings, asks, age, as_of):
    """rows: [(약 이름, 받은 곳, 상태)]. 브라우저에서 열어 그대로 인쇄할 수 있는 HTML을 돌려준다."""
    e = escape
    table = "".join(f"<tr>{''.join(f'<td>{e(x)}</td>' for x in r)}</tr>" for r in rows)
    boxes = "".join(
        f"<div class='box'><b>{e(f.kind)}</b> {e(' + '.join(f.drugs))}<br>{e(f.reason)}"
        + (f"<br>적용 조건: {e(f.condition)}" if f.condition else "")
        + f"<br><small>근거: {e(f.basis)}</small></div>" for f in findings)
    dates = ", ".join(f"{k} {v}" for k, v in as_of.items())
    return f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>약 목록 상담 요약</title>
<style>{STYLE}</style></head><body><h1>약 목록 상담 요약</h1>
<p>{e(CAUTION)}</p><p>만 나이: {"적지 않음(연령금기와 노인주의는 점검하지 않음)" if age is None else f"{age}세"}</p>
<h2>먹는 약</h2><table><tr><th>약</th><th>받은 곳</th><th>점검 상태</th></tr>{table}</table>
<h2>발견한 정보</h2>{boxes or "<p>등록된 금기·주의 정보를 찾지 못했습니다.</p>"}
<h2>약사에게 물어볼 것</h2><ol>{"".join(f"<li>{e(q)}</li>" for q in asks)}</ol>
<p><small>데이터 기준일: {e(dates)}. 출처: 건강보험심사평가원, 한국의약품안전관리원(공공데이터포털).</small></p></body></html>"""
