import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language import detect_language, has_negation, register_check

class T(unittest.TestCase):
    def test_detect(self):
        self.assertEqual(detect_language("予算を確認してください")[0], "ja")
        self.assertEqual(detect_language("يرجى مراجعة الميزانية")[0], "ar")
        self.assertEqual(detect_language("请检查预算")[0], "zh")
        self.assertEqual(detect_language("Merci de vérifier le budget avec nous")[0], "fr")
        self.assertEqual(detect_language("Gracias por revisar el presupuesto con nosotros")[0], "es")
        self.assertEqual(detect_language("Please review the budget with us")[0], "en")
    def test_tunisian_marker(self):
        self.assertIn("tunisian", detect_language("شنوة هذا برشا")[2])
    def test_negation(self):
        self.assertTrue(has_negation("送信しないでください"))
        self.assertTrue(has_negation("Do not send this"))
        self.assertFalse(has_negation("Please send this"))
    def test_register(self):
        self.assertIn("ja-plain-form-in-business", register_check("これは決定だ。"))
        self.assertIn("ja-em-dash-ai-feel", register_check("確認です—お願いします"))
        self.assertEqual(register_check("ご確認いただけますか。"), [])
        self.assertIn("ar-tunisian-dialect-in-business-msa-expected",
                      register_check("شنوة هذا برشا"))
if __name__ == "__main__":
    unittest.main()
