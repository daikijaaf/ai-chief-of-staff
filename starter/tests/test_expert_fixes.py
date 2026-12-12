"""Expert-review fixes v1.26: role permissions, authenticated human
identity, router premise judge, default-on privacy refusal,
template dialectic labeling, blind labeling pack. Synthetic only."""
import json, tempfile, unittest
from pathlib import Path

from chief import dialectic, labeling, thoughts
from chief.core import Register
from chief.identity import (ROLE_WRITE_PERMISSIONS, authenticate_owner,
                            check_write)
from chief.providers import Provider, ProviderError, Router
from chief.strength import RouterJudge, judge_premises

OWNER = authenticate_owner("tok", env={"CHIEF_OWNER_TOKEN": "tok"})


class IdentityRoleTest(unittest.TestCase):
    def setUp(self):
        self.reg = Register(":memory:")
        self.item, _ = self.reg.add_item("action", "synthetic task")

    def test_self_declared_owner_string_refused(self):
        with self.assertRaises(PermissionError):
            self.reg.add_label(self.item, "x", source="owner")
        with self.assertRaises(PermissionError):
            thoughts.add_thought(self.reg, "premise", "p", source="human")
        # authenticated owner works
        self.reg.add_label(self.item, "x", source="owner", principal=OWNER)

    def test_wrong_token_mints_nothing(self):
        self.assertIsNone(authenticate_owner(
            "nope", env={"CHIEF_OWNER_TOKEN": "tok"}))
        self.assertIsNone(authenticate_owner("", env={}))

    def test_role_write_permissions_enforced(self):
        self.assertEqual(len(ROLE_WRITE_PERMISSIONS), 12)
        with self.assertRaises(PermissionError):
            thoughts.add_thought(self.reg, "decision", "d",
                                 source="executor")
        with self.assertRaises(PermissionError):
            self.reg.add_label(self.item, "x", source="reporter")
        with self.assertRaises(PermissionError):
            self.reg.add_item("decision", "d", actor="reporter")
        thoughts.add_thought(self.reg, "decision", "d",
                             source="decision-proxy")
        self.reg.add_label(self.item, "x", source="labeler")


class RouterJudgeTest(unittest.TestCase):
    def _router(self, content='{"flag": true, "reason": "conflict", "confidence": 0.9}'):
        p = Provider("free-qwen", "https://example.invalid/v1", "m",
                     "qwen", "synthetic", signup="none")
        def transport(url, headers, body, timeout):
            return 200, {"model": "m", "choices": [
                {"message": {"content": content}}]}
        return Router(providers=[p], env={}, transport=transport)

    def test_router_judge_wired_into_premise_gate(self):
        reg = Register(":memory:")
        judge = RouterJudge(self._router(), executor_family="claude",
                            synthetic_declared=True)
        self.assertEqual(judge.family, "qwen")
        with self.assertRaises(Exception):
            judge_premises(reg, "synthetic proposal", judge=judge,
                           executor_family="claude")

    def test_router_judge_refuses_undeclared_private(self):
        judge = RouterJudge(self._router(), executor_family="claude")
        with self.assertRaises(RuntimeError):
            judge.judge("private text", [])

    def test_privacy_refusal_default_on(self):
        r = self._router()
        with self.assertRaises(ProviderError):
            r.chat([{"role": "user", "content": "maybe private"}])
        with self.assertRaises(ProviderError):
            r.chat([{"role": "user", "content": "x"}],
                   privacy="synthetic-only")  # no explicit declaration
        out = r.chat([{"role": "user", "content": "synthetic"}],
                     synthetic_declared=True)
        self.assertTrue(out["synthetic_declared"])


class TemplateDialecticTest(unittest.TestCase):
    def test_template_mode_labeled_non_intelligent(self):
        reg = Register(":memory:")
        result = dialectic.converse(reg, "synthetic topic", rounds=2)
        self.assertEqual(result["mode"], "template-non-intelligent")
        self.assertFalse(result["intelligent"])
        self.assertFalse(result["opinions_claim_allowed"])
        agg = dialectic.converse_aggregate(result)
        self.assertEqual(agg["mode"], "template-non-intelligent")
        self.assertFalse(agg["opinions_claim_allowed"])


class LabelingPackTest(unittest.TestCase):
    LINES = [f"synthetic line {i}: please review item {i} by Friday"
             for i in range(400)] + \
            ["contact a@example.com or https://example.com/x 090-1234-5678"]

    def test_pack_blind_frozen_and_scored_with_ci(self):
        queue, blind, manifest = labeling.build_pack(self.LINES, n=300)
        self.assertEqual(len(queue), 300)
        self.assertTrue(all("predicted" not in r for r in blind))
        self.assertEqual(manifest["labels_fabricated"], 0)
        self.assertNotIn("@example.com", json.dumps(queue))
        with tempfile.TemporaryDirectory() as d:
            labeling.write_pack(d, queue, blind, manifest)
            deck = Path(d, "deck.html").read_text()
            self.assertNotIn("predicted", deck)
            # UI is Japanese; internal label values unchanged.
            for kind, ja in labeling.KIND_LABELS_JA.items():
                self.assertIn(f"onclick=\"label('{kind}')\">{ja}<", deck)
            self.assertIn("迷ったら「なし」", deck)
            self.assertIn("結果を書き出す", deck)
            self.assertNotIn(">action<", deck)
        empty = labeling.score_pack(queue, [], manifest)
        self.assertEqual(empty["n_gold"], 0)
        self.assertIn("unmeasured", empty["status"])
        gold = [{"id": r["id"], "gold": r["predicted"] or "none"}
                for r in queue[:50]]
        scored = labeling.score_pack(queue, gold, manifest)
        self.assertEqual(scored["exact_rate"], 1.0)
        self.assertIsNotNone(scored["exact_ci95"])
        tampered = [dict(queue[0], line="changed")] + queue[1:]
        with self.assertRaises(ValueError):
            labeling.score_pack(tampered, gold, manifest)


if __name__ == "__main__":
    unittest.main()
