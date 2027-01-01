"""DUR 원본 파일을 조회용 SQLite로 정리한다.

병용금기는 심평원과 의약품안전관리원 목록이 조금 다르다. 놓치는 쪽이 더 위험하므로
두 목록을 합치고, 어느 목록에 있었는지 함께 저장한다.
"""
import io
import sqlite3
import zipfile
from pathlib import Path

import pandas as pd

from . import DB_PATH, ROOT

RAW = ROOT / "data" / "raw"
SCHEMA = """
CREATE TABLE product(code TEXT PRIMARY KEY, name TEXT NOT NULL, ingredient TEXT, company TEXT);
CREATE TABLE reason(id INTEGER PRIMARY KEY, text TEXT NOT NULL, condition TEXT NOT NULL,
                    notice TEXT NOT NULL, date TEXT NOT NULL);
CREATE TABLE pair(a INTEGER NOT NULL, b INTEGER NOT NULL, reason_id INTEGER NOT NULL,
                  source TEXT NOT NULL, PRIMARY KEY(a, b)) WITHOUT ROWID;
CREATE TABLE elderly(code TEXT NOT NULL, text TEXT NOT NULL, kind TEXT NOT NULL);
CREATE TABLE age_rule(code TEXT NOT NULL, age REAL NOT NULL, unit TEXT NOT NULL,
                      op TEXT NOT NULL, text TEXT NOT NULL, notice TEXT NOT NULL);
"""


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
    d = pd.DataFrame({
        "a": norm_code(df["제품코드A"]), "b": norm_code(df["제품코드B"]),
        "text": df[text], "condition": df["비고"], "notice": df[notice], "date": df[date],
    }).fillna("")
    swap = d.a > d.b
    d.loc[swap, ["a", "b"]] = d.loc[swap, ["b", "a"]].to_numpy()
    products = pd.concat([pd.DataFrame({
        "code": norm_code(df["제품코드" + s]), "name": df["제품명" + s],
        "ingredient": df["성분명" + s], "company": df[company + s]}) for s in "AB"])
    return d.drop_duplicates(["a", "b"]).assign(source=source), products.drop_duplicates("code")


def merge_pairs(new, old):
    """같은 쌍은 최신 목록(new)의 설명을 쓰고 출처를 'both'로 남긴다."""
    key_new, key_old = new.a + new.b, old.a + old.b
    new = new.assign(source=new.source.where(~key_new.isin(key_old), "both"))
    return pd.concat([new, old[~key_old.isin(key_new)]], ignore_index=True)


def simple_products(df, company):
    return pd.DataFrame({"code": norm_code(df["제품코드"]), "name": df["제품명"],
                         "ingredient": df["성분명"], "company": df[company]})


def build(raw=RAW, db=DB_PATH):
    raw, db = Path(raw), Path(db)
    m = zip_members(raw / "hira_dur.zip")
    kids, p1 = tidy_pairs(read_csv((raw / "kids_interactions.csv").read_bytes()),
                          "금기사유", "고시번호", "고시적용일", "업소명", "kids")
    hira, p2 = tidy_pairs(pick(m, "병용금기"), "상세정보", "고시번호", "고시일자", "업체명", "hira")
    pairs = merge_pairs(kids, hira)
    old = pick(m, "노인주의 품목").assign(kind="일반")
    nsaid = pick(m, "노인주의(해열진통소염제)").assign(kind="해열진통소염제")
    age = pick(m, "연령금기")

    products = pd.concat([p1, p2, simple_products(old, "업소명"), simple_products(nsaid, "업소명"),
                          simple_products(age, "업체명")]).drop_duplicates("code")
    cols = ["text", "condition", "notice", "date"]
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
    con.executescript("CREATE INDEX e ON elderly(code); CREATE INDEX g ON age_rule(code);")
    con.commit()
    counts = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
              for t in ("product", "pair", "elderly", "age_rule")}
    con.execute("VACUUM")
    con.close()
    tmp.replace(db)
    return counts
