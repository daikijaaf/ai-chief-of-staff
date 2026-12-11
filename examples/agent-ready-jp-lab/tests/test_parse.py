import unittest
from pathlib import Path

from agent_ready_lab.parse import parse_html

FIXTURES = Path(__file__).parent / "fixtures"


def load(name):
    return parse_html((FIXTURES / name).read_text(encoding="utf-8"))


class TestParseGood(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = load("good.html")

    def test_lang_and_title(self):
        self.assertEqual(self.page.html_lang, "ja")
        self.assertIn("まるごと食品店", self.page.title)

    def test_meta(self):
        self.assertTrue(self.page.meta.get("description"))
        self.assertEqual(self.page.meta.get("og:title"), "まるごと食品店")

    def test_ld_json_types(self):
        self.assertIn("OnlineStore", self.page.ld_json_types)
        self.assertEqual(len(self.page.ld_json_blocks), 1)

    def test_landmarks(self):
        for lm in ("header", "nav", "main", "footer"):
            self.assertIn(lm, self.page.landmarks)

    def test_single_h1(self):
        h1 = [t for lv, t in self.page.headings if lv == 1]
        self.assertEqual(len(h1), 1)

    def test_labels_associated(self):
        by_name = {f.name: f for f in self.page.all_fields}
        self.assertEqual(by_name["name"].label_text, "氏名")
        self.assertEqual(by_name["zip"].inputmode, "numeric")
        self.assertEqual(by_name["email"].type, "email")

    def test_prefecture_select(self):
        pref = [f for f in self.page.all_fields if f.name == "pref"][0]
        self.assertEqual(pref.tag, "select")
        self.assertGreaterEqual(len(pref.options), 47)

    def test_images_have_alt(self):
        self.assertTrue(self.page.images)
        self.assertTrue(all(alt for _, alt in self.page.images))


class TestParseBad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = load("bad.html")

    def test_no_lang(self):
        self.assertEqual(self.page.html_lang, "")

    def test_captcha_marker(self):
        self.assertIn("recaptcha", self.page.captcha_markers)

    def test_fields_have_no_labels(self):
        fields = [f for f in self.page.all_fields if f.type not in ("submit",)]
        self.assertTrue(fields)
        self.assertTrue(all(not f.label_text and not f.wrapped_in_label for f in fields))


if __name__ == "__main__":
    unittest.main()
