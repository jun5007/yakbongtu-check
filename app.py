"""실행: streamlit run app.py"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))
from yakcheck import DB_PATH  # noqa: E402
from yakcheck.check import NO_DATA, OVERLAPS, as_of, check, questions, status  # noqa: E402
from yakcheck.read_bag import drug_lines, open_photo, read_paddle  # noqa: E402
from yakcheck.search import ProductSearch  # noqa: E402
from yakcheck.summary import make_html  # noqa: E402

NONE = "목록에 없음"
st.set_page_config(page_title="약봉투 통합 안전 점검", page_icon="💊")
st.title("약봉투 통합 안전 점검")
st.caption("여러 병원과 약국에서 받은 약을 한 목록으로 모으고, 공공데이터(DUR)에 등록된 금기와 주의 정보를 찾아 "
           "약사에게 물어볼 것을 정리합니다.")

if not DB_PATH.exists():
    st.error("데이터가 없습니다. README의 실행 방법 2번과 3번을 먼저 실행하세요.")
    st.stop()

engine = st.cache_resource(ProductSearch)()

photos = st.file_uploader("약봉투 사진 (여러 장 가능)", type=["jpg", "jpeg", "png"], accept_multiple_files=True,
                          help="이름과 병원은 가리고 찍어 주세요. 사진은 저장하지 않습니다.")
seen = st.session_state.setdefault("seen", {})  # 같은 사진을 다시 읽지 않도록 읽은 글자만 잠시 보관
for gone in set(seen) - {p.file_id for p in photos}:
    del seen[gone]
from_photo = []
for n, p in enumerate(photos, 1):
    if p.file_id not in seen:
        try:
            with st.spinner(f"{p.name} 읽는 중 (처음에는 모델을 내려받느라 오래 걸립니다)"):
                seen[p.file_id] = [t for t, _ in drug_lines(read_paddle(open_photo(p)), engine)]
        except ImportError:
            st.error("사진 인식 도구가 없습니다. `pip install -r requirements-ocr.txt`를 실행하세요.")
            break
    if not seen[p.file_id]:
        st.warning(f"{p.name}: 약 이름을 찾지 못했습니다. 아래에 직접 적어 주세요.")
    from_photo += [(x, f"사진 {n}") for x in seen[p.file_id]]
if from_photo:
    st.info(f"사진에서 약 이름으로 보이는 줄 {len(from_photo)}개를 읽었습니다. "
            "빠진 약이 없는지 약봉투와 꼭 비교하고, 빠졌으면 아래에 적어 주세요.")

text = st.text_area("약 이름을 한 줄에 하나씩 적어 주세요", height=200, placeholder="#내과\n사이폴주\n#정형외과\n로슈바정20mg",
                    help="받은 곳을 나누려면 그 위에 '#내과'처럼 적으세요. 이름이나 연락처는 적지 마세요.")
age = st.number_input("드시는 분의 만 나이", 0, 120, value=None, placeholder="예: 72")

entries, place = list(from_photo), "직접 입력"  # [(적힌 이름, 받은 곳)]
for row in filter(None, map(str.strip, text.splitlines())):
    if row.startswith("#"):
        place = row.lstrip("# ") or "직접 입력"
    else:
        entries.append((row, place))
photo_lines = {x for x, _ in from_photo}
places = {}
for line, where in entries:
    places.setdefault(line, []).append(where)


def describe(c):
    return " · ".join(x for x in (c.kind, c.form, c.spec, c.ingredient, "" if c.listed else "현재 허가 목록에 없음") if x)


def label(c, cands):
    """같은 이름이 여럿이면 회사, 그래도 같으면 규격과 번호까지 적어 구분한다."""
    same = [x for x in cands if x.name == c.name]
    if len(same) == 1:
        return c.name
    if sum(x.company == c.company for x in same) == 1:
        return f"{c.name} ({c.company})"
    return f"{c.name} ({c.company}, {c.spec or '규격 정보 없음'}, 목록 번호 {c.id})"


if places:
    st.subheader("이 약이 맞나요?")
    st.caption("약봉투에 적힌 이름과 용량까지 같은 것을 골라 주세요. 없으면 '목록에 없음'을 고르세요.")
picked, unknown, waiting = {}, [], []  # picked: {표시 이름: (후보, 받은 곳들)}
for line, where in places.items():
    cands = engine.find(line)
    options = {label(c, cands): c for c in cands}
    # 사진은 '5mg'을 '2.5mg'처럼 잘못 읽을 수 있으므로 이름이 같아도 사람이 고르게 한다
    sure = line not in photo_lines and engine.sure(line) is not None
    state = "의약품 확인 완료" if sure else "후보 여러 개" if cands else "식별 불가"
    choice = st.radio(f"{line} [{state}]", [*options, NONE], index=0 if sure or not cands else None, key=f"pick-{line}",
                      captions=[*map(describe, options.values()), "이 약은 점검하지 못합니다"])
    if choice is None:
        waiting.append(line)
    elif choice == NONE:
        unknown.append(line)
    else:
        picked.setdefault(choice, (options[choice], []))[1].extend(where)

if waiting:
    st.info("아직 고르지 않은 약이 있습니다: " + ", ".join(waiting))
elif places and st.button("점검하기", type="primary"):
    found = check([(name, c.codes) for name, (c, _) in picked.items()], age)
    rows = [(name, ", ".join(dict.fromkeys(where)), status(c, name, found)) for name, (c, where) in picked.items()]
    no_data = [name for name, _, s in rows if s == NO_DATA]
    repeated = [name for name, (_, where) in picked.items() if len(where) > 1]
    rows += [(line, ", ".join(dict.fromkeys(places[line])), "식별 불가") for line in unknown]
    asks = questions(found, unknown, no_data, repeated)

    st.subheader("모은 약 목록")
    st.table({"약": [r[0] for r in rows], "받은 곳": [r[1] for r in rows], "점검 상태": [r[2] for r in rows]})
    if age is None:
        st.warning("나이를 적지 않아 연령금기와 노인주의는 점검하지 않았습니다.")
    for name in repeated:
        st.warning(f"{name}: 같은 약이 두 번 이상 적혀 있습니다. 중복 처방인지 약사에게 확인하세요.")
    if unknown:
        st.warning("목록에 없어 점검하지 못했습니다: " + ", ".join(unknown))
    if no_data:
        st.warning("제품은 확인했지만 성분 정보가 부족해 금기나 겹치는 성분을 확인하지 못했습니다: " + ", ".join(no_data))

    def show(title, note, items):
        if items:
            st.subheader(title)
            st.caption(note)
        cautions = [f for f in items if f.kind == "노인주의"]
        for f in items:
            if f in cautions:
                continue
            with st.container(border=True):
                st.markdown(f"**{f.kind}**")
                st.text(" + ".join(f.drugs))
                st.text(f.reason)
                if f.condition:
                    st.text(f"적용 조건: {f.condition}")
                st.caption(f"근거: {f.basis}")
        if cautions:  # 문구가 서로 비슷하므로 한 상자에 모은다
            with st.container(border=True):
                st.markdown(f"**노인주의** {len({f.drugs for f in cautions})}개 약")
                for f in cautions:
                    st.text(f"{f.drugs[0]}: {f.reason}")
                    st.caption(f"근거: {f.basis}")
    rules = [f for f in found if f.kind not in OVERLAPS]
    show("DUR에 등록된 금기와 주의", "공공데이터에 적힌 내용을 그대로 옮겼습니다.", rules)
    show("겹치는 약", "성분이나 약효군을 비교해 찾은 것이며 병용금기와는 다릅니다.", [f for f in found if f.kind in OVERLAPS])
    if not rules:
        st.info("현재 데이터에서 해당하는 금기·주의 규칙이 발견되지 않았습니다. 안전하다는 뜻은 아닙니다.")
    if asks:
        st.subheader("약사에게 물어볼 것")
        st.text("\n".join(f"{i}. {q}" for i, q in enumerate(asks, 1)))
    st.download_button("상담용 요약 내려받기 (인쇄용)", make_html(rows, found, asks, age, as_of()), "약_목록_상담_요약.html",
                       "text/html", help="브라우저에서 열어 인쇄할 수 있습니다. 적은 이름과 나이, 점검 결과만 들어갑니다.")

st.divider()
st.caption("이 서비스는 진단이나 처방을 하지 않습니다. 복용을 임의로 중단하지 말고 의사나 약사와 상담하세요. "
           "입력한 내용은 저장하지 않습니다. 데이터: 건강보험심사평가원, 한국의약품안전관리원(공공데이터포털). "
           + "기준일: " + ", ".join(f"{k} {v}" for k, v in as_of().items()))
