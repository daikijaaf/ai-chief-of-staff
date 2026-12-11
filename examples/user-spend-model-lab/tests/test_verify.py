import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bootstrap  # noqa: F401,E402  (builds generated artifacts if absent)

from spend_lab import verify  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class TestVerify(unittest.TestCase):
    def test_saved_model_matches_recomputation(self):
        result = verify.run(ROOT / "data", ROOT / "output")
        self.assertGreaterEqual(result["checked"], 6800)
        self.assertTrue(result["all_matched"], result["mismatches"][:3])
        self.assertEqual(result["display"], f"{result['checked']}/{result['checked']}")

    def test_tampered_value_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            outdir = Path(tmp)
            model = json.loads((ROOT / "output" / "model_v2.json").read_text(encoding="utf-8"))
            first_leaf = sorted(model["leaves"])[0]
            model["leaves"][first_leaf]["amount_2plus_yen"] += 1000
            (outdir / "model_v2.json").write_text(json.dumps(model), encoding="utf-8")
            result = verify.run(ROOT / "data", outdir)
            self.assertFalse(result["all_matched"])
            self.assertTrue(any(first_leaf in m["check"] for m in result["mismatches"]))


if __name__ == "__main__":
    unittest.main()
