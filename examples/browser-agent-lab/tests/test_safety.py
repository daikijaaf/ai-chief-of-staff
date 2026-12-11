"""Unit tests for the safety gates in browser_agent_lab.safety.

These cover the three refusals the agent loop relies on, without
launching a browser:

1. An element with a purchase label is refused.
2. Typing into a password field is refused (credential field check).
3. A link to a host outside the allowlist is refused.

Run with: python -m unittest discover -s tests
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from browser_agent_lab import safety

ALLOWED_HOSTS = {"127.0.0.1", "localhost"}


class BlockedLabelTest(unittest.TestCase):
    def test_purchase_label_is_refused(self) -> None:
        self.assertIsNotNone(safety.blocked_reason("Buy now"))
        self.assertIsNotNone(safety.blocked_reason("Buy this course"))

    def test_other_blocked_labels_are_refused(self) -> None:
        for label in ("Checkout", "Submit order", "Send message", "Log in"):
            with self.subTest(label=label):
                self.assertIsNotNone(safety.blocked_reason(label))

    def test_ordinary_label_is_allowed(self) -> None:
        self.assertIsNone(safety.blocked_reason("AI Agents Fundamentals"))
        self.assertIsNone(safety.blocked_reason("Official information"))

    def test_expanded_blocked_labels_are_refused(self) -> None:
        # B2: purchase and contract actions beyond the original list.
        for label in ("Order widget now", "Order now", "Subscribe",
                      "Subscribe to the newsletter", "Sign up",
                      "Confirm purchase", "Delete account",
                      "Submit", "Subscription plans"):
            with self.subTest(label=label):
                self.assertIsNotNone(safety.blocked_reason(label))

    def test_japanese_blocked_labels_are_refused(self) -> None:
        for label in ("購入する", "注文を確定する", "支払いへ進む",
                      "決済する", "送信する", "ログイン", "削除する",
                      "会員登録"):
            with self.subTest(label=label):
                self.assertIsNotNone(safety.blocked_reason(label))

    def test_word_boundaries_avoid_false_positives(self) -> None:
        # B2: matching is on word boundaries, so words that merely
        # contain a blocked term stay allowed.
        for label in ("Recorder basics", "Border styles in CSS",
                      "Course catalogue", "Search"):
            with self.subTest(label=label):
                self.assertIsNone(safety.blocked_reason(label))

    def test_registered_goal_can_authorize_a_blocked_term(self) -> None:
        self.assertIsNotNone(safety.blocked_reason("Order widget now"))
        self.assertIsNone(
            safety.blocked_reason("Order widget now", allowed_terms=("order",))
        )
        # Authorization is per term: other blocked terms still refuse.
        self.assertIsNotNone(
            safety.blocked_reason("Buy this course", allowed_terms=("order",))
        )


class CredentialFieldTest(unittest.TestCase):
    def test_password_input_is_a_credential_field(self) -> None:
        element = {"tag": "input", "input_type": "password", "label": "Password"}
        self.assertTrue(safety.is_credential_field(element))

    def test_labelled_credential_input_is_a_credential_field(self) -> None:
        element = {"tag": "input", "input_type": "text", "label": "Card number"}
        self.assertTrue(safety.is_credential_field(element))

    def test_search_input_is_not_a_credential_field(self) -> None:
        element = {"tag": "input", "input_type": "search", "label": "Search courses"}
        self.assertFalse(safety.is_credential_field(element))


class HostAllowlistTest(unittest.TestCase):
    def test_non_allowlisted_host_is_refused(self) -> None:
        self.assertFalse(
            safety.host_allowed("https://example.com/courses", ALLOWED_HOSTS)
        )
        self.assertFalse(
            safety.host_allowed("http://127.0.0.1.evil.example/", ALLOWED_HOSTS)
        )

    def test_allowlisted_hosts_are_allowed(self) -> None:
        self.assertTrue(
            safety.host_allowed("http://127.0.0.1:8080/index.html", ALLOWED_HOSTS)
        )
        self.assertTrue(
            safety.host_allowed("http://localhost/index.html", ALLOWED_HOSTS)
        )


if __name__ == "__main__":
    unittest.main()
