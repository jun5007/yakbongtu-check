"""실행: streamlit run app.py"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))
from yakcheck import DB_PATH  # noqa: E402
from yakcheck.check import check, questions  # noqa: E402
from yakcheck.search import ProductSearch  # noqa: E402

NONE = "목록에 없음"
st.set_page_config(page_title="약봉투 통합 안전 점검", page_icon="💊")
st.title("약봉투 통합 안전 점검")
st.caption("여러 병원에서 받은 약을 한 번에 적으면, 공공데이터(DUR)에 등록된 금기와 주의 정보를 찾아 드립니다.")

if not DB_PATH.exists():
    st.error("데이터가 없습니다. README의 실행 방법 2번과 3번을 먼저 실행하세요.")
    st.stop()

engine = st.cache_resource(ProductSearch)()

text = st.text_area("약 이름을 한 줄에 하나씩 적어 주세요", height=160,
                    placeholder="사이폴주\n로슈바정20mg")
age = st.number_input("드시는 분의 만 나이", 0, 120, value=None, placeholder="예: 72")

typed = [x.strip() for x in text.splitlines() if x.strip()]
lines = list(dict.fromkeys(typed))
if lines:
    st.subheader("이 약이 맞나요?")
    st.caption("약봉투에 적힌 이름과 용량까지 같은 것을 골라 주세요. 없으면 '목록에 없음'을 고르세요.")
picked, unknown, waiting = [], [], []
for line in lines:
    cands = engine.find(line)
    labels = {c.name: c for c in cands}
    exact = bool(cands) and cands[0].score == 1.0
    choice = st.radio(line, [*labels, NONE], index=0 if exact else None, key=f"pick-{line}",
                      captions=[*(c.ingredient for c in cands), "이 약은 점검하지 못합니다"])
    if choice is None:
        waiting.append(line)
    elif choice == NONE:
        unknown.append(line)
    else:
        picked.append((choice, labels[choice].codes))

if waiting:
    st.info("아직 고르지 않은 약이 있습니다: " + ", ".join(waiting))
elif lines and st.button("점검하기", type="primary"):
    names = [name for name, _ in picked]
    repeated = {n for n in names if names.count(n) > 1} | {x for x in lines if typed.count(x) > 1}
    picked = list(dict(picked).items())
    found = check(picked, age)
    st.subheader("점검 결과")
    if age is None:
        st.warning("나이를 적지 않아 연령금기와 노인주의는 점검하지 않았습니다.")
    for name in sorted(repeated):
        st.warning(f"{name}: 같은 약이 두 번 이상 적혀 있습니다. 중복 처방인지 약사에게 확인하세요.")
    for name in unknown:
        st.warning(f"{name}: 목록에 없어 점검하지 못했습니다.")
    if not found:
        st.info("등록된 금기·주의 정보를 찾지 못했습니다. 안전하다는 뜻은 아닙니다.")
    for f in found:
        with st.container(border=True):
            st.markdown(f"**{f.kind}**")
            st.text(" + ".join(f.drugs))
            st.text(f.reason)
            if f.condition:
                st.text(f"적용 조건: {f.condition}")
            st.caption(f"근거: {f.basis}")
    asks = questions(found, unknown)
    if asks:
        st.subheader("약사에게 물어볼 것")
        st.text("\n".join(f"{i}. {q}" for i, q in enumerate(asks, 1)))

st.divider()
st.caption("이 서비스는 진단이나 처방을 하지 않습니다. 복용을 임의로 중단하지 말고 의사나 약사와 상담하세요. "
           "입력한 내용은 저장하지 않습니다. 데이터: 건강보험심사평가원, 한국의약품안전관리원(공공데이터포털).")
