import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path
from scripts.audit_ingredient_export import audit

class IngredientExportAuditTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name)/"demo.sqlite"
        self.csv = Path(temp.name)/"demo.csv"
        with sqlite3.connect(self.db) as db:
            db.execute("CREATE TABLE drug(item TEXT,kind TEXT,ingredient TEXT,listed INTEGER)")
            db.executemany("INSERT INTO drug VALUES(?,?,?,?)", [
                ("000000001","OTC",None,1), ("000000002","OTC","existing",1),
                ("000000003","Rx",None,1), ("000000004","Rx",None,1),
                ("000000004","Rx",None,1), ("000000005","Rx","known",1),
                ("000000006","Rx",None,0)])
        self.csv.write_text("item,ingredient\n000000001,alpha\n000000001,alpha\n"
                            "000000002,different\n000000003,x\n000000003,y\n"
                            "000000004,z\n000000005,known\n000000006,outside\n"
                            "000000007,\n123,bad\n", encoding="utf-8")
    def test_exact_match_only_and_database_unchanged(self):
        before = hashlib.sha256(self.db.read_bytes()).hexdigest()
        r = audit(self.db,self.csv)
        self.assertEqual(r["all"]["listed_products"],6)
        self.assertEqual(r["all"]["potential_missing_fill"],1)
        self.assertEqual(r["all"]["existing_text_differs_review_required"],1)
        self.assertEqual(r["all"]["ambiguous_export"],1)
        self.assertEqual(r["all"]["ambiguous_or_invalid_product_id"],2)
        self.assertEqual(r["all"]["existing_text_matches"],1)
        self.assertEqual(r["unknown_input_ids"],1)
        self.assertEqual(r["invalid_item_rows"],1)
        self.assertEqual(r["blank_ingredient_rows"],1)
        self.assertEqual(hashlib.sha256(self.db.read_bytes()).hexdigest(),before)
    def test_bad_schema_rejected(self):
        self.csv.write_text("name,ingredient\nabc,xyz\n")
        with self.assertRaises(ValueError):
            audit(self.db,self.csv)
    def test_missing_db_never_created(self):
        p = self.db.with_name("missing.sqlite")
        with self.assertRaises(sqlite3.OperationalError):
            audit(p,self.csv)
        self.assertFalse(p.exists())
