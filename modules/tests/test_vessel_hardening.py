import os
import sys
import unittest

from modules.vessel_hardening import (
    AuthGate, CostMeter, Escrow, LoopbackTransport, RaftLite,
    SandboxPolicy, ed25519_keypair, ed25519_sign, ed25519_verify,
    install_plan, run_sandboxed, shamir_reconstruct, shamir_split,
    sign_skill_manifest, verify_install, verify_skill_manifest)

PY = sys.executable


class SandboxTests(unittest.TestCase):
    def test_runs_allowlisted(self):
        r = run_sandboxed([PY, "-c", "print(40+2)"],
                          SandboxPolicy(allowed_programs=("python3", "python",
                                                           os.path.basename(PY))))
        self.assertTrue(r["ok"], r)
        self.assertIn("42", r["stdout"])

    def test_refuses_non_allowlisted(self):
        r = run_sandboxed(["curl", "https://example.invalid"])
        self.assertFalse(r["ok"])
        self.assertIn("not allowlisted", r["refused"])

    def test_timeout(self):
        r = run_sandboxed([PY, "-c", "import time; time.sleep(5)"],
                          SandboxPolicy(
                              allowed_programs=(os.path.basename(PY),),
                              timeout_seconds=0.3))
        self.assertEqual(r["refused"], "timeout")

    def test_env_scrubbed(self):
        os.environ["CHIEF_TEST_SECRET"] = "leak-me-not"
        try:
            r = run_sandboxed(
                [PY, "-c", "import os; print(os.environ.get('CHIEF_TEST_SECRET'))"],
                SandboxPolicy(allowed_programs=(os.path.basename(PY),)))
        finally:
            del os.environ["CHIEF_TEST_SECRET"]
        self.assertIn("None", r["stdout"])


class ConsensusTests(unittest.TestCase):
    def _raft(self):
        t = LoopbackTransport(b"k" * 32)
        return RaftLite(["a", "b", "c"], t), t

    def test_elect_and_commit(self):
        raft, _ = self._raft()
        self.assertTrue(raft.elect("a"))
        r = raft.append("decision-1")
        self.assertTrue(r["ok"])
        self.assertEqual(raft.nodes["b"]["commit_index"], 0)

    def test_minority_partition_cannot_commit(self):
        raft, t = self._raft()
        self.assertTrue(raft.elect("a"))
        t.partition([{"a"}, {"b", "c"}])
        r = raft.append("decision-2")
        self.assertFalse(r["ok"])
        self.assertIn("no quorum", r["refused"])

    def test_no_leader_no_append(self):
        raft, _ = self._raft()
        self.assertFalse(raft.append("x")["ok"])

    def test_tampered_message_dropped(self):
        t = LoopbackTransport(b"k" * 32)
        t.register("a"); t.register("b")
        t.send("a", "b", {"type": "vote", "term": 1})
        t.inboxes["b"][0]["msg"]["term"] = 99
        self.assertEqual(t.drain("b"), [])


class EscrowTests(unittest.TestCase):
    def test_shamir_roundtrip_any_k(self):
        shares = shamir_split(b"secret-key-material", 2, 3)
        self.assertEqual(shamir_reconstruct([shares[0], shares[2]]),
                         b"secret-key-material")
        self.assertNotEqual(shamir_reconstruct([shares[0]]),
                            b"secret-key-material")

    def test_escrow_quorum_and_expiry(self):
        esc = Escrow(b"topsecret", 2, ["h1", "h2", "h3"], expires_at=100)
        shares = {h: esc.share_for(h) for h in ("h1", "h2")}
        self.assertFalse(esc.reconstruct(shares, now=50)["ok"])
        esc.approve("h1"); esc.approve("h2")
        r = esc.reconstruct(shares, now=50)
        self.assertTrue(r["ok"])
        self.assertEqual(r["secret"], b"topsecret")
        self.assertFalse(esc.reconstruct(shares, now=101)["ok"])


class AuthTests(unittest.TestCase):
    def test_bearer_and_session(self):
        gate = AuthGate("token-0123456789abcdef")
        self.assertTrue(gate.check_bearer("Bearer token-0123456789abcdef",
                                          now=0))
        self.assertFalse(gate.check_bearer("Bearer wrong", now=0))
        s = gate.issue_session(now=0)
        self.assertTrue(gate.check_session(s, now=10))
        self.assertFalse(gate.check_session(s, now=10 ** 9))
        self.assertFalse(gate.check_session(s + "x", now=10))

    def test_rate_limit(self):
        gate = AuthGate("token-0123456789abcdef", max_failures=3)
        for i in range(3):
            gate.check_bearer("Bearer wrong", source="1.2.3.4", now=i)
        self.assertFalse(gate.check_bearer(
            "Bearer token-0123456789abcdef", source="1.2.3.4", now=4))


class SigningTests(unittest.TestCase):
    def test_ed25519_rfc8032_vector(self):
        # RFC 8032 test vector 1 (empty message)
        seed = bytes.fromhex(
            "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
        _, public = ed25519_keypair(seed)
        self.assertEqual(public.hex(),
                         "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
        sig = ed25519_sign(seed, b"")
        self.assertTrue(ed25519_verify(public, b"", sig))
        self.assertFalse(ed25519_verify(public, b"x", sig))

    def test_skill_manifest_tamper_fails(self):
        seed, public = ed25519_keypair(b"s" * 32)
        signed = sign_skill_manifest(seed, {"name": "sales", "version": "1"})
        self.assertTrue(verify_skill_manifest(
            signed, trusted_public_hex=public.hex())["ok"])
        signed["manifest"]["version"] = "2"
        self.assertFalse(verify_skill_manifest(signed)["ok"])


class InstallerCostTests(unittest.TestCase):
    def test_verify_install_repo_root(self):
        root = os.path.dirname(os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))))
        self.assertTrue(verify_install(root)["ok"])
        self.assertFalse(install_plan(root)["network_required"])

    def test_cost_meter_actuals(self):
        m = CostMeter()
        m.record("executor", 800, 200, 2.0, True, est_tokens=900,
                 price_per_1k=0.01)
        m.record("executor", 500, 500, 1.0, False, est_tokens=1000,
                 price_per_1k=0.01)
        r = m.report()
        self.assertEqual(r["tokens_per_outcome"], 2000.0)
        self.assertEqual(r["cost_per_outcome"], 0.02)
        self.assertAlmostEqual(r["estimate_calibration_error"], 0.05)


if __name__ == "__main__":
    unittest.main()
