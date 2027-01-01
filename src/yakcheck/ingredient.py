"""DUR 성분명에서 염과 함량 표기를 떼어 같은 성분인지 비교한다.

'loxoprofen sodium hydrate (as loxoprofen sodium)' -> {'loxoprofen'}
표기가 많이 다르면 놓칠 수 있다. 다른 성분을 같다고 하지 않는 쪽을 택했다.
"""
import re

# 이름 끝에서만 뗀다. 'potassium chloride'처럼 염 자체가 약이면 통째로 둔다
SALTS = set("""hydrochloride hcl hci sodium potassium calcium magnesium disodium maleate tartrate fumarate succinate
mesylate mesilate besylate besilate phosphate sulfate bisulfate hydrobromide citrate acetate aspartate tosylate
ditosylate orotate camsylate nitrate lysine arginine tromethamine medoxomil hydrate monohydrate dihydrate trihydrate
hemihydrate sesquihydrate pentahydrate anhydrous micronized granule granules coated dihydrochloride propanediol
d.c. 함유제제 dipivoxil cilexetil etexilate disoproxil alafenamide""".split())
PREFIX = {"micronized", "microemulsion"}
MINERALS = {"sodium", "potassium", "calcium", "magnesium", "ammonium", "lithium", "zinc", "ferrous", "aluminum",
            "monobasic", "dibasic", "anhydrous"}
SAME = {"paracetamol": "acetaminophen", "diphenylhydantoin": "phenytoin",
        "divalproex": "valproate", "sodium valproate": "valproate", "valproic acid": "valproate", "esomeprazol": "esomeprazole",
        "methylephedrin": "methylephedrine", "dl-methylephedrine": "methylephedrine"}


def base_ingredients(text):
    out = set()
    # 괄호 안의 쉼표와 더하기는 성분 구분이 아니다
    for part in re.split(r"[+,](?![^()]*\))", (text or "").lower()):
        inner = re.search(r"\(as ([^()]*)", part)
        name = inner[1] if inner else re.sub(r"\(.*", "", part)
        words = re.sub(r"\s\d[\d.]*\s*(mg|g|ug|μg|%).*", "", " " + name).split()
        while len(words) > 1 and words[0] in PREFIX:
            words.pop(0)
        while len(words) > 1 and words[-1] in SALTS and words[0] not in MINERALS:
            words.pop()
        if name := " ".join(words):
            out.add(SAME.get(name, name))
    return out
