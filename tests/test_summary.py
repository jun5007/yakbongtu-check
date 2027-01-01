from yakcheck.check import Finding
from yakcheck.summary import CAUTION, make_html


def test_요약에_목록과_근거와_주의_문구가_들어간다():
    f = Finding("병용금기", ("가나주", "다라정"), "출혈 위험", "75세 이상", "고시 N1")
    page = make_html([("가나주", "내과", "확인")], [f], ["물어볼 것"], 72, {"목록": "2026-06"})
    assert all(x in page for x in ("가나주 + 다라정", "내과", "75세 이상", "고시 N1", "물어볼 것", "72세", "2026-06", CAUTION))


def test_적은_글자가_HTML로_실행되지_않는다():
    page = make_html([("<script>x</script>", "<b>", "")], [], ["<img src=x>"], None, {})
    assert "<script>" not in page and "<img" not in page and "점검하지 않음" in page
