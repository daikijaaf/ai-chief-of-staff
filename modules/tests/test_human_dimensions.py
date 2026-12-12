import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import human_dimensions as hd
from language import detect_language, has_negation, register_check

class T(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(hd.counts(), {"languages":10,"religions":6,"countries":173,
            "disciplines":25,"domains":18,"dimensions":13,"sources":8})
    def test_country_uncertainty(self):
        j = hd.country("Japan")
        self.assertEqual(j["languages"], ["ja"]); self.assertIn("shinto", j["religions"])
        self.assertIn("never apply", j["uncertainty"])
        self.assertIsNone(hd.country("Atlantis"))
    def test_templates_all_langs(self):
        for lang in hd.LANGS:
            for kind, per in hd.TEMPLATES.items():
                self.assertEqual(hd.classify_kind(per[lang], lang)[0], kind, (lang, kind))
    def test_gap_candidates(self):
        self.assertEqual(hd.gap_candidates(["ja","Klingon","mathematics"]), ["Klingon"])
    def test_new_language_detection(self):
        self.assertEqual(detect_language("예산을 확인해 주세요")[0], "ko")
        self.assertEqual(detect_language("कृपया बजट देखें")[0], "hi")
        self.assertEqual(detect_language("Bitte prüfen Sie das Budget mit uns")[0], "de")
        self.assertEqual(detect_language("Si prega di verificare il budget con noi")[0], "it")
        self.assertTrue(has_negation("Nicht senden", "de"))
        self.assertIn("de-informal-address-in-business", register_check("Kannst du das machen?", "de"))
    def test_non_inference_dimension(self):
        self.assertIn("self-declared", hd.DIMENSIONS["religion"])
        self.assertIn("never infer", hd.DIMENSIONS["nationality-citizenship"])
if __name__ == "__main__":
    unittest.main()
