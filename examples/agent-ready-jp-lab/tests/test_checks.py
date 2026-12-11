import unittest
from pathlib import Path

from agent_ready_lab import checks
from agent_ready_lab.fetch import FetchResult
from agent_ready_lab.parse import parse_html
from agent_ready_lab.score import diagnose  # noqa: F401  (import smoke)

FIXTURES = Path(__file__).parent / "fixtures"

EXPECTED_WEIGHTS = {
    "G1": 8, "G2": 8, "G3": 7, "G4": 8, "G5": 5, "G6": 4, "G7": 6, "G8": 4,
    "G9": 5, "G10": 5, "J1": 5, "J2": 5, "J3": 10, "J4": 4, "J5": 5, "J6": 6, "J7": 5,
}


def make_ctx(html, *, declared="utf-8", codec="utf-8", robots_text="", robots_status=200,
             llms_text="", llms_status=200, sitemap="found"):
    main = FetchResult(url="https://example.jp/", final_url="https://example.jp/",
                       status=200, text=html, raw=html.encode("utf-8"),
                       declared_charset=declared, used_codec=codec)
    robots = FetchResult(url="https://example.jp/robots.txt", status=robots_status, text=robots_text)
    llms = FetchResult(url="https://example.jp/llms.txt", status=llms_status, text=llms_text)
    return checks.Ctx(page=parse_html(html), main=main, robots=robots, llms=llms,
                      sitemap=sitemap, sitemap_detail="test")


def run_all(ctx):
    return {item.id: item for item in (fn(ctx) for fn in checks.ALL_CHECKS)}


GOOD_ROBOTS = "User-agent: *\nAllow: /\nSitemap: https://example.jp/sitemap.xml\n"
GOOD_LLMS = "# まるごと食品店\n\n> 国産食品のオンラインストア。\n\n## 主要リンク\n- 商品一覧 https://example.jp/items\n" * 2


class TestWeights(unittest.TestCase):
    def test_weights_sum_to_100(self):
        ctx = make_ctx("<html lang='ja'><body>テスト</body></html>")
        items = run_all(ctx)
        self.assertEqual({k: v.weight for k, v in items.items()}, EXPECTED_WEIGHTS)
        self.assertEqual(sum(EXPECTED_WEIGHTS.values()), 100)
        self.assertEqual(checks.TOTAL_WEIGHT, 100)

    def test_categories_split_60_40(self):
        ctx = make_ctx("<html></html>")
        items = run_all(ctx)
        general = sum(i.weight for i in items.values() if i.category == "general")
        japanese = sum(i.weight for i in items.values() if i.category == "japanese")
        self.assertEqual((general, japanese), (60, 40))


class TestGoodFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = (FIXTURES / "good.html").read_text(encoding="utf-8")
        cls.items = run_all(make_ctx(html, robots_text=GOOD_ROBOTS, llms_text=GOOD_LLMS))

    def test_key_items_pass(self):
        for item_id in ("G1", "G2", "G3", "G5", "G6", "J1", "J2", "J7"):
            self.assertEqual(self.items[item_id].status, "pass", item_id)

    def test_jp_form_checks_pass(self):
        self.assertEqual(self.items["J3"].status, "pass")
        self.assertEqual(self.items["G7"].status, "pass")

    def test_total_score_high(self):
        applicable = [i for i in self.items.values() if i.fraction is not None]
        score = round(100 * sum(i.points for i in applicable) / sum(i.weight for i in applicable))
        self.assertGreaterEqual(score, 85)


class TestBadFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = (FIXTURES / "bad.html").read_text(encoding="utf-8")
        robots = ("User-agent: GPTBot\nDisallow: /\n\nUser-agent: ClaudeBot\nDisallow: /\n\n"
                  "User-agent: *\nAllow: /\n")
        cls.items = run_all(make_ctx(html, declared="shift_jis", codec="cp932",
                                     robots_text=robots, llms_status=404, sitemap="absent"))

    def test_key_items_fail(self):
        for item_id in ("G1", "G3", "G5", "G6", "G8", "J4"):
            self.assertEqual(self.items[item_id].status, "fail", item_id)

    def test_robots_partial_block(self):
        g2 = self.items["G2"]
        self.assertEqual(g2.status, "partial")
        self.assertLess(g2.fraction, 1.0)

    def test_charset_legacy(self):
        self.assertEqual(self.items["J2"].fraction, 0.3)

    def test_lang_missing(self):
        self.assertEqual(self.items["J1"].status, "fail")

    def test_total_score_low(self):
        applicable = [i for i in self.items.values() if i.fraction is not None]
        score = round(100 * sum(i.points for i in applicable) / sum(i.weight for i in applicable))
        self.assertLessEqual(score, 50)


class TestUnknownHandling(unittest.TestCase):
    def test_no_form_means_unknown_and_excluded(self):
        html = "<html lang='ja'><body><p>フォームのないページです。これはテスト文章です。</p></body></html>"
        items = run_all(make_ctx(html))
        self.assertEqual(items["G7"].status, "unknown")
        self.assertEqual(items["J3"].status, "unknown")
        # No dates/phones and no commerce signals either: J6 and J7 are
        # unknown too, so the denominator loses 6+10+6+5 = 27 points.
        self.assertEqual(items["J6"].status, "unknown")
        self.assertEqual(items["J7"].status, "unknown")
        applicable_weight = sum(i.weight for i in items.values() if i.fraction is not None)
        self.assertEqual(applicable_weight, 100 - 6 - 10 - 6 - 5)

    def test_non_japanese_page_j1_unknown(self):
        html = "<html lang='en'><body><p>Hello world, this is an English page with enough text.</p></body></html>"
        items = run_all(make_ctx(html))
        self.assertEqual(items["J1"].status, "unknown")

    def test_no_commerce_j7_unknown(self):
        html = "<html lang='ja'><body><p>これは商店ではない普通の案内ページです。文章が続きます。</p></body></html>"
        items = run_all(make_ctx(html))
        self.assertEqual(items["J7"].status, "unknown")


class TestRobotsParsing(unittest.TestCase):
    def test_specific_group_beats_wildcard(self):
        groups = checks.parse_robots("User-agent: *\nAllow: /\n\nUser-agent: GPTBot\nDisallow: /\n")
        self.assertTrue(checks._bot_blocked(groups, "GPTBot"))
        self.assertFalse(checks._bot_blocked(groups, "ClaudeBot"))

    def test_partial_disallow_does_not_block_top(self):
        groups = checks.parse_robots("User-agent: *\nDisallow: /search/\n")
        self.assertFalse(checks._bot_blocked(groups, "GPTBot", "/"))

    def test_allow_longer_match_wins(self):
        groups = checks.parse_robots("User-agent: *\nDisallow: /\nAllow: /\n")
        # equal length: allow wins by the documented tie-break
        self.assertFalse(checks._bot_blocked(groups, "GPTBot", "/"))


if __name__ == "__main__":
    unittest.main()
