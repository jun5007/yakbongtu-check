"""Read-only audit of a locally authorized ingredient export, before integration.

Input CSV is a normalized, UTF-8 export with item,ingredient columns. The
preparer must check official provenance and completeness; this is not an
API client or a medication-safety validator. No rules or DB are changed.
"""
import argparse
import csv
import json
import re
import sqlite3
from collections import defaultdict, Counter
from pathlib import Path

ITEM = re.compile(r"[0-9]{9}")

def audit(db: Path, csv_path: Path) -> dict:
    names = defaultdict(set)
    invalid = blank = rows = 0
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or not {"item", "ingredient"}.issubset(reader.fieldnames):
            raise ValueError("Required CSV columns: item,ingredient")
        for row in reader:
            rows += 1
            item = (row.get("item") or "").strip()
            name = " ".join((row.get("ingredient") or "").split())
            if not ITEM.fullmatch(item):
                invalid += 1
            elif not name:
                blank += 1
            else:
                names[item].add(name)
    with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as con:
        con.execute("PRAGMA query_only=ON")
        data = con.execute("SELECT item, kind, ingredient FROM drug WHERE listed=1").fetchall()
    kinds = defaultdict(Counter)
    db_items = Counter(item for item, _, _ in data if item)
    for item, kind, ingredient in data:
        count = kinds[kind or "unknown"]
        count["listed_products"] += 1
        existing = " ".join((ingredient or "").split())
        if existing:
            count["existing_ingredient"] += 1
        else:
            count["missing_ingredient"] += 1
        candidates = names.get(item, set())
        if db_items[item] != 1 or not ITEM.fullmatch(item or ""):
            count["ambiguous_or_invalid_product_id"] += 1
        elif len(candidates) > 1:
            count["ambiguous_export"] += 1
        elif not candidates:
            count["unmatched"] += 1
        else:
            count["unique_exact_id_match"] += 1
            value = next(iter(candidates))
            if not existing:
                count["potential_missing_fill"] += 1
            elif value != existing:
                count["existing_text_differs_review_required"] += 1
            else:
                count["existing_text_matches"] += 1
    keys = ("listed_products", "existing_ingredient", "missing_ingredient", "ambiguous_or_invalid_product_id",
            "ambiguous_export", "unmatched", "unique_exact_id_match", "potential_missing_fill",
            "existing_text_differs_review_required", "existing_text_matches")
    def summarize(c):
        return {k: c[k] for k in keys}
    return {"scope": "read-only candidate audit; exact product IDs only; no ingredient update, no clinical validation",
            "input_rows": rows, "invalid_item_rows": invalid, "blank_ingredient_rows": blank,
            "unique_input_ids": len(names), "conflicting_input_ids": sum(len(v)>1 for v in names.values()),
            "unknown_input_ids": len(set(names) - set(db_items)),
            "by_kind": {k: summarize(v) for k, v in sorted(kinds.items())},
            "all": summarize(sum(kinds.values(), Counter()))}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--csv", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.db, args.csv), ensure_ascii=False, indent=2))
