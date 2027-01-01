from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import yakcheck
from yakcheck import check as check_mod
from yakcheck import search as search_mod

APP = str(Path(__file__).parents[1] / "app.py")


@pytest.fixture
def app(db, monkeypatch):
    import streamlit as st
    st.cache_resource.clear()
    monkeypatch.setattr(yakcheck, "DB_PATH", db)
    monkeypatch.setattr(search_mod.ProductSearch.__init__, "__defaults__", (db,))
    monkeypatch.setattr(check_mod.check, "__defaults__", (None, db))
    monkeypatch.setattr(check_mod.as_of, "__defaults__", (db,))
    return AppTest.from_file(APP, default_timeout=20).run()


def shown(at):
    return " ".join(e.value for k in ("text", "info", "warning") for e in getattr(at, k)) + " ".join(
        str(t.value.to_dict()) for t in at.table)


def select_candidates(app):
    """사용자 선택을 명시적으로 모사한다."""
    for radio in app.radio:
        if radio.value is None:
            radio.set_value(radio.options[0]).run()


def test_정확히_일치해도_직접_선택해야_한다(app):
    app.text_area[0].set_value("가나주\n다라정20mg").run()
    assert all(radio.value is None for radio in app.radio)
    assert not app.button
    app.radio[0].set_value(app.radio[0].options[0]).run()
    assert app.radio[1].value is None and not app.button
    app.radio[1].set_value(app.radio[1].options[0]).run()
    assert app.button


def test_금기를_찾아_보여준다(app):
    app.text_area[0].set_value("가나주\n다라정20mg").run()
    select_candidates(app)
    app.button[0].click().run()
    assert not app.exception
    assert "새 설명" in shown(app) and "나이를 적지 않아" in shown(app)


def test_틀린_이름은_사용자가_골라야_점검한다(app):
    app.text_area[0].set_value("다리정20mg").run()
    assert app.radio[0].value is None and not app.button
    app.radio[0].set_value("목록에 없음").run()
    app.button[0].click().run()
    assert "점검하지 못했습니다" in shown(app) and "안전하다는 뜻은 아닙니다" in shown(app)


def test_같은_약을_두_번_적으면_알린다(app):
    app.text_area[0].set_value("가나주\n가나주").run()
    select_candidates(app)
    app.button[0].click().run()
    assert "두 번 이상" in shown(app)


def test_사진에서_읽은_약은_이름이_같아도_직접_고르게_한다(app, monkeypatch):
    pytest.importorskip("cv2")  # requirements-ocr.txt를 설치했을 때만
    import io

    from PIL import Image

    from yakcheck import read_bag
    monkeypatch.setattr(read_bag, "read_paddle", lambda image: [
        read_bag.Word("가나주(에이)정", 0, 0, 90, 20), read_bag.Word("다라정20mg", 0, 50, 90, 70)])
    buf = io.BytesIO()
    Image.new("RGB", (50, 50)).save(buf, "PNG")
    app.file_uploader[0].upload("bag.png", buf.getvalue(), "image/png").run()
    assert not app.exception
    assert any(r.label.startswith("다라정20mg [") and r.value is None for r in app.radio)
    assert not app.button


def test_받은_곳을_나눠_적으면_목록에_함께_나온다(app):
    app.text_area[0].set_value("#내과\n가나주\n# 정형외과\n가나주\n하거시럽").run()
    select_candidates(app)
    app.button[0].click().run()
    assert not app.exception
    out = shown(app)
    assert "내과, 정형외과" in out and "두 번 이상" in out
    assert "데이터 부족으로 확인 불가" in out and "현재 데이터에서 해당하는 DUR 규칙이 발견되지 않음" in out


def test_이름이_같은_약이_여럿이면_회사를_보고_고르게_한다(app):
    app.text_area[0].set_value("타파정").run()
    assert app.radio[0].options == ["타파정 (갑)", "타파정 (을)", "목록에 없음"] and app.radio[0].value is None


def test_후보가_없으면_식별_불가(app):
    app.text_area[0].set_value("zzz").run()
    assert "식별 불가" in app.radio[0].label
