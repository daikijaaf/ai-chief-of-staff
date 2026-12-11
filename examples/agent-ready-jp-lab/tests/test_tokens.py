import unittest

from agent_ready_lab.tokens import estimate_tokens, kana_ratio


class TestEstimateTokens(unittest.TestCase):
    def test_cjk_counts_one_per_char(self):
        self.assertEqual(estimate_tokens("あいうえお"), 5)
        self.assertEqual(estimate_tokens("日本語テスト"), 6)

    def test_latin_runs_four_chars_per_token(self):
        self.assertEqual(estimate_tokens("abcd"), 1)
        self.assertEqual(estimate_tokens("abcdefgh"), 2)
        self.assertEqual(estimate_tokens("ab cd"), 2)

    def test_mixed(self):
        # 2 CJK (2) + run "abc" (1) + space + run "de" (1)
        self.assertEqual(estimate_tokens("日本abc de"), 4)

    def test_empty(self):
        self.assertEqual(estimate_tokens(""), 0)

    def test_kana_ratio(self):
        self.assertEqual(kana_ratio(""), 0.0)
        self.assertGreater(kana_ratio("これはテストです"), 0.5)
        self.assertEqual(kana_ratio("hello world"), 0.0)


if __name__ == "__main__":
    unittest.main()
