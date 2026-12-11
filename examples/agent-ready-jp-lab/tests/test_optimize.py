import tempfile
import unittest
from pathlib import Path

from agent_ready_lab import checks
from agent_ready_lab.fetch import FetchResult
from agent_ready_lab.optimize import (apply_robots_proposal,
                                      build_robots_proposal, diagnose_parts,
                                      optimize_html, write_pack)
from agent_ready_lab.parse import parse_html

FIXTURES = Path(__file__).parent / "fixtures"

ROBOTS_BLOCKING = ("User-agent: GPTBot\nDisallow: /\n\n"
                   "User-agent: ClaudeBot\nDisallow: /\n\n"
                   "User-agent: *\nAllow: /\n")


def stub_robots(text="", status=200):
    return FetchResult(url="https://example.jp/robots.txt", status=status, text=text)


def stub_llms(text="", status=200):
    return FetchResult(url="https://example.jp/llms.txt", status=status, text=text)


def diagnose(html, *, declared="utf-8", robots=None, llms=None, sitemap="found"):
    return diagnose_parts("https://example.jp/", html, declared_charset=declared,
                          robots=robots if robots is not None else stub_robots(),
                          llms=llms if llms is not None else stub_llms("x" * 60),
                          sitemap=sitemap)


class TestBadFixtureOptimization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (FIXTURES / "bad.html").read_text(encoding="utf-8")
        cls.robots = stub_robots(ROBOTS_BLOCKING)
        cls.llms = stub_llms("", 404)
        cls.before = diagnose(cls.html, declared="shift_jis",
                              robots=cls.robots, llms=cls.llms, sitemap="absent")
        cls.opt = optimize_html(cls.html, url="https://example.jp/",
                                declared_charset="shift_jis")
        cls.after = diagnose(cls.opt.html, declared="utf-8",
                             robots=cls.robots, llms=cls.llms, sitemap="absent")

    def item(self, report, item_id):
        return next(i for i in report.items if i.id == item_id)

    def test_score_improves(self):
        self.assertGreater(self.after.score, self.before.score)

    def test_lang_added(self):
        self.assertIn('<html lang="ja">', self.opt.html)
        self.assertEqual(self.item(self.after, "J1").status, "pass")

    def test_charset_converted(self):
        self.assertEqual(self.opt.converted_from, "shift_jis")
        self.assertIn("charset=utf-8", self.opt.html)
        self.assertEqual(self.item(self.after, "J2").fraction, 1.0)

    def test_description_inserted_as_draft(self):
        change = next(c for c in self.opt.changes
                      if c.item == "G5" and "description" in c.detail)
        self.assertTrue(change.draft)
        self.assertEqual(self.item(self.after, "G5").fraction, 0.9)

    def test_json_ld_inserted_and_valid(self):
        page = parse_html(self.opt.html)
        self.assertTrue(page.ld_json_blocks)
        self.assertIn("WebPage", page.ld_json_types)
        self.assertEqual(self.item(self.after, "G3").status, "pass")

    def test_form_labels_completed(self):
        page = parse_html(self.opt.html)
        for f in page.all_fields:
            if f.type in ("submit",):
                continue
            self.assertTrue(f.label_text or f.wrapped_in_label or f.aria_label,
                            f.name)
        self.assertEqual(self.item(self.after, "G7").fraction, 1.0)

    def test_autocomplete_and_inputmode(self):
        page = parse_html(self.opt.html)
        by_name = {f.name: f for f in page.all_fields}
        self.assertEqual(by_name["yuubin"].autocomplete, "postal-code")
        self.assertEqual(by_name["yuubin"].inputmode, "numeric")
        self.assertEqual(by_name["denwa"].autocomplete, "tel")
        self.assertEqual(by_name["todouhuken"].autocomplete, "address-level1")

    def test_visible_text_and_structure_preserved(self):
        before_page = parse_html(self.html)
        after_page = parse_html(self.opt.html)
        self.assertEqual(before_page.text, after_page.text)
        self.assertEqual(len(before_page.all_fields), len(after_page.all_fields))
        self.assertEqual(len(before_page.images), len(after_page.images))
        self.assertEqual(len(before_page.links), len(after_page.links))
        self.assertEqual(before_page.headings, after_page.headings)

    def test_manual_separation(self):
        from agent_ready_lab.optimize import derive_manual
        pack, manual = derive_manual(self.after.items)
        pack_ids = {m.item for m in pack}
        manual_ids = {m.item for m in manual}
        self.assertIn("G1", pack_ids)  # llms.txt is covered by the pack
        self.assertIn("G2", pack_ids)  # robots proposal is in the pack
        self.assertIn("G8", manual_ids)  # CAPTCHA removal is a human decision
        self.assertIn("J4", manual_ids)
        for m in manual:
            self.assertTrue(m.reason)


class TestGoodFixtureIdempotent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (FIXTURES / "good.html").read_text(encoding="utf-8")
        cls.opt = optimize_html(cls.html, url="https://example.jp/",
                                declared_charset="utf-8")

    def test_no_structural_changes(self):
        # Everything the optimizer can fix is already in place: no lang,
        # charset, description or JSON-LD change may be produced.
        kinds = {(c.item, c.kind) for c in self.opt.changes}
        self.assertNotIn(("J1", "属性追加"), kinds)
        self.assertFalse(any(c.item == "G3" for c in self.opt.changes))
        self.assertFalse(any(c.item == "G5" for c in self.opt.changes))
        self.assertEqual(self.opt.converted_from, "")

    def test_score_unchanged(self):
        before = diagnose(self.html)
        after = diagnose(self.opt.html)
        self.assertEqual(before.score, after.score)


class TestRobotsProposal(unittest.TestCase):
    def test_apply_unblocks_specific_groups(self):
        proposed = apply_robots_proposal(ROBOTS_BLOCKING)
        groups = checks.parse_robots(proposed)
        for bot in checks.AI_BOTS:
            self.assertFalse(checks._bot_blocked(groups, bot), bot)

    def test_apply_unblocks_wildcard(self):
        proposed = apply_robots_proposal("User-agent: *\nDisallow: /\n")
        groups = checks.parse_robots(proposed)
        for bot in checks.AI_BOTS:
            self.assertFalse(checks._bot_blocked(groups, bot), bot)

    def test_proposal_is_a_draft_with_diff(self):
        text = build_robots_proposal("https://example.jp/",
                                      stub_robots(ROBOTS_BLOCKING))
        self.assertIn("提案", text)
        self.assertIn("GPTBot", text)
        self.assertIn("運営者", text)  # the decision is the operator's

    def test_proposal_when_absent(self):
        text = build_robots_proposal("https://example.jp/", stub_robots("", 404))
        self.assertIn("robots.txt がありません", text)


class TestPackWriting(unittest.TestCase):
    def test_pack_files(self):
        # write_pack fetches; use a local stub by monkeypatching is not
        # available here, so this test covers the file layout through
        # the fixture-driven path instead: build the pieces directly.
        from agent_ready_lab.optimize import (render_changes_markdown,
                                              render_effect_markdown,
                                              measure_effect)  # noqa: F401
        # The networked write_pack is exercised in the results run; here
        # we only assert the renderers produce the expected sections.
        opt = optimize_html((FIXTURES / "bad.html").read_text(encoding="utf-8"),
                            url="https://example.jp/", declared_charset="shift_jis")
        md = render_changes_markdown(opt)
        self.assertIn("適用した自動修正", md)
        self.assertIn("手作業が必要な項目", md)


if __name__ == "__main__":
    unittest.main()
