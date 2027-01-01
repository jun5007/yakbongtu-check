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
    return AppTest.from_file(APP, default_timeout=20).run()


def shown(at):
    return " ".join(e.value for k in ("text", "info", "warning") for e in getattr(at, k))


def test_금기를_찾아_보여준다(app):
    app.text_area[0].set_value("가나주\n다라정20mg").run()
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
    app.button[0].click().run()
    assert "두 번 이상" in shown(app)
