import unittest
from pathlib import Path

from agent_ready_lab.generate import build_llms_draft
from agent_ready_lab.parse import parse_html

FIXTURES = Path(__file__).parent / "fixtures"


class TestBuildLlmsDraft(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        page = parse_html((FIXTURES / "good.html").read_text(encoding="utf-8"))
        cls.draft = build_llms_draft("https://example.jp/", page)

    def test_marked_as_draft(self):
        self.assertIn("下書き", self.draft)

    def test_site_name_and_description(self):
        self.assertIn("# まるごと食品店", self.draft)
        self.assertIn("国産", self.draft)

    def test_required_pages_included(self):
        self.assertIn("特定商取引法に基づく表記", self.draft)
        self.assertIn("プライバシーポリシー", self.draft)
        self.assertIn("お問い合わせ", self.draft)

    def test_main_links_included(self):
        self.assertIn("商品一覧", self.draft)


if __name__ == "__main__":
    unittest.main()
