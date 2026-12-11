import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bootstrap  # noqa: F401,E402  (builds generated artifacts if absent)

from openpyxl import load_workbook  # noqa: E402

from spend_lab import explorer, model, verify, workbook  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class TestExplorerAndWorkbook(unittest.TestCase):
    def test_explorer_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = explorer.build(ROOT / "data", ROOT / "output", Path(tmp))
            html = path.read_text(encoding="utf-8")
            counts = json.loads((ROOT / "data" / "hierarchy.json").read_text(encoding="utf-8"))["counts"]
            self.assertIn(str(counts["leaves"]), html)
            self.assertIn("再計算", html)
            self.assertIn("係数", html)

    def test_workbook_sheets_and_leaf_rows(self):
        anchors, hierarchy, coefficients = model.load_inputs()
        built = model.build_model(ROOT / "data", ROOT / "output")
        verification = verify.run(ROOT / "data", ROOT / "output")
        from spend_lab import classify, evaluate
        evaluation = evaluate.run(ROOT / "data" / "gold.json", hierarchy, classify.classify_record)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "wb.xlsx"
            workbook.build(built, hierarchy, anchors, coefficients, verification, evaluation, path)
            wb = load_workbook(path)
            self.assertEqual(
                wb.sheetnames,
                ["Summary", "Anchors", "Hierarchy", "Leaves", "Attributes", "Coefficients", "Verification"],
            )
            self.assertEqual(wb["Leaves"].max_row - 1, hierarchy["counts"]["leaves"])
            self.assertEqual(wb["Anchors"].max_row - 1, 70)


if __name__ == "__main__":
    unittest.main()
