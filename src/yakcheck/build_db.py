"""공공데이터 원본을 조회용 SQLite로 정리한다.

의약품 목록과 DUR 규칙을 나눠 담는다.
- drug, drug_code: 심평원 의약품표준코드의 허가 품목과 그 제품코드. 이름 찾기에 쓴다.
- product, pair, elderly, age_rule: DUR 목록에 실린 제품과 규칙. 점검에 쓴다.
두 쪽은 9자리 제품코드로 이어진다.

병용금기는 두 기관의 목록이 조금 다르다. 놓치는 쪽이 더 위험하므로 합치고, 설명이나 조건이 다르면 둘 다 남긴다.
"""
import io
import json
import sqlite3
import zipfile
from collections import defaultdict
from pathlib import Path

import pandas as pd

from . import DB_PATH, ROOT
from .ingredient import base_ingredients
from .names import stem

RAW = ROOT / "data" / "raw"
SCHEMA = """
CREATE TABLE drug(id INTEGER PRIMARY KEY, item TEXT, name TEXT NOT NULL, company TEXT, kind TEXT, form TEXT,
                  spec TEXT, ingredient_code TEXT, atc TEXT, ingredient TEXT,
                  listed INTEGER NOT NULL,     -- 1: 현재 허가 목록에 있음
                  in_dur INTEGER NOT NULL,     -- 1: DUR 목록과 제품코드가 이어짐
                  peer INTEGER NOT NULL);      -- 이어지지 않은 품목만. 2: 성분코드가 같은 다른 제품이 DUR 목록에 있음
                                               -- 1: 성분(앞 4자리)은 같지만 함량, 투여 경로, 제형이 다른 제품만 있음
CREATE TABLE drug_code(drug_id INTEGER NOT NULL, code TEXT NOT NULL, PRIMARY KEY(drug_id, code)) WITHOUT ROWID;
CREATE TABLE product(code TEXT PRIMARY KEY, name TEXT NOT NULL, ingredient TEXT, company TEXT);
CREATE TABLE reason(id INTEGER PRIMARY KEY, text TEXT NOT NULL, condition TEXT NOT NULL,
                    notice TEXT NOT NULL, date TEXT NOT NULL);
CREATE TABLE pair(a INTEGER NOT NULL, b INTEGER NOT NULL, reason_id INTEGER NOT NULL,
                  source TEXT NOT NULL, PRIMARY KEY(a, b, reason_id)) WITHOUT ROWID;
CREATE TABLE elderly(code TEXT NOT NULL, text TEXT NOT NULL, kind TEXT NOT NULL);
CREATE TABLE age_rule(code TEXT NOT NULL, age REAL NOT NULL, unit TEXT NOT NULL,
                      op TEXT NOT NULL, text TEXT NOT NULL, notice TEXT NOT NULL);
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
RULE = ["a", "b", "text", "condition", "notice", "date"]
# 파일 이름이나 게시 페이지에 적힌 기준 시점. 원본을 새로 받으면 함께 고친다
AS_OF = {"심평원 DUR 목록": "2026-06", "의약품안전관리원 병용금기": "2026-07", "심평원 의약품표준코드": "2026-11-30"}


def norm_code(s):
    """제품코드는 9자리다. 의약품안전관리원 CSV는 앞의 0이 빠져 8자리인 것이 있다."""
    return s.str.strip().str.zfill(9)


def read_csv(data):
    enc = "utf-8-sig" if data[:3] == b"\xef\xbb\xbf" else "cp949"
    return pd.read_csv(io.BytesIO(data), encoding=enc, dtype=str).dropna(how="all")


def zip_members(path):
    out = {}
    with zipfile.ZipFile(path) as z:
        for i in z.infolist():
            if i.is_dir():
                continue
            name = i.filename
            if not i.flag_bits & 0x800:  # UTF-8 표시가 없으면 한글 윈도우 압축
                name = name.encode("cp437").decode("cp949")
            out[name.rsplit("/", 1)[-1]] = z.read(i)
    return out


def pick(members, word):
    hit = [n for n in members if word in n]
    if len(hit) != 1:
        raise ValueError(f"'{word}' 파일이 {len(hit)}개입니다: {list(members)}")
    return read_csv(members[hit[0]])


def tidy_pairs(df, text, notice, date, company, source):
    """두 약의 순서를 맞추고 완전히 같은 행만 지운다. 설명, 조건, 고시가 하나라도 다르면 남는다."""
    d = pd.DataFrame({
        "a": norm_code(df["제품코드A"]), "b": norm_code(df["제품코드B"]),
        "text": df[text], "condition": df["비고"], "notice": df[notice], "date": df[date],
    }).fillna("")
    for c in RULE[2:]:  # 앞뒤 빈칸만 다른 설명은 같은 규칙으로 본다
        d[c] = d[c].str.replace(r"\s+", " ", regex=True).str.strip()
    swap = d.a > d.b
    d.loc[swap, ["a", "b"]] = d.loc[swap, ["b", "a"]].to_numpy()
    products = pd.concat([pd.DataFrame({
        "code": norm_code(df["제품코드" + s]), "name": df["제품명" + s],
        "ingredient": df["성분명" + s], "company": df[company + s]}) for s in "AB"])
    return d.drop_duplicates(RULE).assign(source=source), products.drop_duplicates("code")


def merge_pairs(x, y):
    """내용이 모두 같은 규칙은 하나로 합쳐 출처를 'both'로, 다르면 둘 다 남긴다."""
    both = pd.concat([x, y], ignore_index=True)
    twice = both.duplicated(RULE, keep=False)
    both.loc[twice, "source"] = "both"
    return both.drop_duplicates(RULE).reset_index(drop=True)


def simple_products(df, company):
    return pd.DataFrame({"code": norm_code(df["제품코드"]), "name": df["제품명"],
                         "ingredient": df["성분명"], "company": df[company]})


def ingredient_names(members):
    """성분코드 -> 성분명. 의약품표준코드 파일에는 성분명이 없어 DUR 목록에서 가져온다."""
    parts = []
    for name, data in members.items():
        if not name.lower().endswith(".csv"):
            continue
        d = read_csv(data)
        for s in ("A", "B") if "성분코드A" in d else ("",):
            parts.append(d[["성분코드" + s, "성분명" + s]].set_axis(["code", "name"], axis=1).drop_duplicates())
    best = {}
    for code, name in pd.concat(parts).dropna().drop_duplicates().itertuples(index=False):
        if code not in best or len(base_ingredients(name)) > len(base_ingredients(best[code])):
            best[code] = name  # 복합제는 성분이 더 많이 적힌 쪽
    # 함량과 제형만 다른 코드는 앞 4자리가 같다. 그 안에서 성분이 하나로 모일 때만 넓혀 쓴다
    wide = defaultdict(list)
    for code, name in best.items():
        wide[code[:4]].append(name)
    wide = {k: v[0] for k, v in wide.items() if len({frozenset(base_ingredients(n)) for n in v}) == 1}
    return lambda code: best.get(code) or wide.get(code[:4]) if code else None


NOT_SOLD = r"비매품|수출용|견본"


def first(s):
    s = s.dropna()
    return s.iloc[0] if len(s) else None


def read_master(path):
    """허가가 살아 있는 전문·일반의약품을 품목기준코드로 묶는다. 포장만 다른 표준코드가 한 품목이 된다."""
    d = read_csv(Path(path).read_bytes())
    d = d[d["취소일자"].isna() & d["전문일반구분"].isin(["전문의약품", "일반의약품"])
          & (d["일련번호생략사유"] != "수출용의약품")]
    d = d.assign(sample=d["한글상품명"].str.contains(NOT_SOLD)).sort_values(
        ["품목기준코드", "sample", "표준코드"], kind="stable")
    g = d.groupby("품목기준코드", sort=True)
    items = pd.DataFrame({
        "name": g["한글상품명"].first(), "company": g["업체명"].first(), "kind": g["전문일반구분"].first(),
        "form": g["제형구분"].first(),
        "spec": g["약품규격"].agg(lambda s: s.iloc[0] if s.nunique() == 1 and s.iloc[0] != "없음" else None),
        "ingredient_code": g["일반명코드(성분명코드)"].first(), "atc": g["국제표준코드(ATC코드)"].first(),
    }).reset_index(names="item")
    # 표준코드 13자리 = 국가 3 + 업체와 품목 9 + 검사숫자 1. 가운데 9자리가 제품코드와 같은 체계다
    codes = pd.concat([pd.DataFrame({"item": d["품목기준코드"], "code": c}) for c in (
        d["표준코드"].str[3:12], d["대표코드"].str[3:12], norm_code(d["제품코드(개정후)"].dropna()))])
    return items, codes.dropna().drop_duplicates()


def build_drugs(con, items, codes, products, name_of):
    """허가 품목에 DUR 목록에만 있는 제품(허가 취소 등)을 더해 이름 찾기용 목록을 만든다."""
    dur = set(products.code)
    linked = set(codes.item[codes.code.isin(dur)])
    peers = set(items.ingredient_code[items.item.isin(linked)].dropna())
    peers4 = {c[:4] for c in peers}
    ids, rows = {}, []
    for n, r in enumerate(items.astype(object).where(items.notna(), None).itertuples(index=False), 1):
        ids[r.item] = n
        hit, ic = r.item in linked, r.ingredient_code
        peer = 0 if hit or not ic else 2 if ic in peers else int(ic[:4] in peers4)
        rows.append((n, r.item, r.name, r.company, r.kind, r.form, r.spec, r.ingredient_code, r.atc,
                     name_of(r.ingredient_code), 1, int(hit), peer))
    links = [(ids[i], c) for i, c in codes.itertuples(index=False)]
    rest = products[~products.code.isin(set(codes.code))]
    ing = dict(zip(products.code, products.ingredient))
    # 이어진 품목은 제품코드로 바로 연결된 DUR 성분명을 먼저 쓴다
    direct = {}
    for i, c in links:
        if isinstance(ing.get(c), str):
            direct.setdefault(i, ing[c])
    rows = [r[:9] + (max(filter(None, (r[9], direct.get(r[0]))), key=lambda x: len(base_ingredients(x)),
                         default=None),) + r[10:] for r in rows]
    for n, (_, g) in enumerate(rest.groupby(rest.name.map(stem), sort=True), len(rows) + 1):
        rows.append((n, None, g.name.iloc[0], first(g.company), None, None, None, None, None,
                     first(g.ingredient), 0, 1, 0))
        links += [(n, c) for c in g.code]
    con.executemany(f"INSERT INTO drug VALUES({','.join('?' * 13)})", rows)
    con.executemany("INSERT OR IGNORE INTO drug_code VALUES(?,?)", links)


def build(raw=RAW, db=DB_PATH):
    raw, db = Path(raw), Path(db)
    m = zip_members(raw / "hira_dur.zip")
    kids_raw, hira_raw = read_csv((raw / "kids_interactions.csv").read_bytes()), pick(m, "병용금기")
    kids, p1 = tidy_pairs(kids_raw, "금기사유", "고시번호", "고시적용일", "업소명", "kids")
    hira, p2 = tidy_pairs(hira_raw, "상세정보", "고시번호", "고시일자", "업체명", "hira")
    pairs = merge_pairs(kids, hira)
    old = pick(m, "노인주의 품목").assign(kind="일반")
    nsaid = pick(m, "노인주의(해열진통소염제)").assign(kind="해열진통소염제")
    age = pick(m, "연령금기")
    products = pd.concat([p1, p2, simple_products(old, "업소명"), simple_products(nsaid, "업소명"),
                          simple_products(age, "업체명")]).drop_duplicates("code")
    log = {"병용금기 원본 행": len(kids_raw) + len(hira_raw), "목록별 완전 중복 제거 뒤": len(kids) + len(hira),
           "두 목록을 합친 규칙": len(pairs), "서로 다른 약 쌍": len(pairs[["a", "b"]].drop_duplicates())}

    cols = RULE[2:]
    reasons = pairs[cols].drop_duplicates().reset_index(drop=True)
    reasons["id"] = reasons.index
    pairs = pairs.merge(reasons, on=cols)

    db.parent.mkdir(parents=True, exist_ok=True)
    tmp = db.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO product VALUES(?,?,?,?)",
                    products.astype(object).where(products.notna(), None).itertuples(index=False))
    con.executemany("INSERT INTO reason VALUES(?,?,?,?,?)",
                    reasons[["id"] + cols].itertuples(index=False))
    con.executemany("INSERT INTO pair VALUES(?,?,?,?)", zip(
        pairs.a.astype(int).tolist(), pairs.b.astype(int).tolist(),
        pairs.id.tolist(), pairs.source))
    for d in (old, nsaid):
        con.executemany("INSERT INTO elderly VALUES(?,?,?)", zip(
            norm_code(d["제품코드"]), d["약품상세정보"].fillna("원본에 설명 없음"), d["kind"]))
    con.executemany("INSERT INTO age_rule VALUES(?,?,?,?,?,?)", zip(
        norm_code(age["제품코드"]), age["특정연령"].astype(float),
        age["특정연령단위"].str.split().str[0], age["연령처리조건"].str.split().str[0],
        age["상세정보"].fillna("원본에 설명 없음"), age["고시번호"].fillna("")))
    build_drugs(con, *read_master(raw / "standard_codes.csv"), products, ingredient_names(m))
    con.executemany("INSERT INTO meta VALUES(?,?)", [("기준일", json.dumps(AS_OF, ensure_ascii=False)),
                                                    ("행 수", json.dumps(log, ensure_ascii=False))])
    con.executescript("CREATE INDEX e ON elderly(code); CREATE INDEX g ON age_rule(code);"
                      "CREATE INDEX c ON drug_code(code); CREATE INDEX i ON drug(ingredient_code) WHERE in_dur = 1;")
    con.commit()
    counts = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
              for t in ("drug", "drug_code", "product", "pair", "elderly", "age_rule")}
    con.execute("VACUUM")
    con.close()
    tmp.replace(db)
    return {**log, **counts}
