import unittest

from chief.providers import (PRIVACY_PRIVATE, PRIVACY_SYNTHETIC, Provider,
                             ProviderError, Router)

MSG = [{"role": "user", "content": "synthetic"}]


def ok_transport(served="served-model"):
    def transport(url, headers, body, timeout):
        return 200, {"model": served,
                     "choices": [{"message": {"content": '{"ok":true}'}}]}
    return transport


class RouterTests(unittest.TestCase):
    def test_no_account_providers_eligible_without_keys(self):
        names = [p.name for p in Router(env={}).candidates()]
        self.assertEqual(names, ["ovh", "ai-horde", "blockrun",
                                 "pollinations", "kilo"])

    def test_key_providers_need_env_key(self):
        r = Router(env={"GROQ_API_KEY": "x"})
        self.assertIn("groq", [p.name for p in r.candidates()])
        self.assertNotIn("cohere", [p.name for p in r.candidates()])

    def test_private_payload_refused_on_free_tiers(self):
        r = Router(env={"GROQ_API_KEY": "x"}, transport=ok_transport())
        with self.assertRaises(ProviderError):
            r.chat(MSG, privacy=PRIVACY_PRIVATE)

    def test_judge_must_be_different_family(self):
        env = {"GOOGLE_AI_STUDIO_API_KEY": "x", "GROQ_API_KEY": "x"}
        r = Router(env=env)
        fams = [p.family for p in r.candidates(role="judge",
                                               executor_family="gemini")]
        self.assertNotIn("gemini", fams)
        self.assertNotIn("mixed-gateway", fams)  # family unknowable
        self.assertIn("gpt-oss", fams)

    def test_judge_requires_executor_family(self):
        with self.assertRaises(ProviderError):
            Router(env={}).candidates(role="judge")

    def test_failover_on_429_and_timeout(self):
        calls = []

        def transport(url, headers, body, timeout):
            calls.append(url)
            if "ovh" in url or "aihorde" in url or "blockrun" in url:
                return 429, {}
            if "pollinations" in url or "kilo" in url:
                raise TimeoutError()
            return 200, {"model": "m",
                         "choices": [{"message": {"content": "hi"}}]}

        r = Router(env={"GROQ_API_KEY": "x"}, transport=transport)
        out = r.chat(MSG, synthetic_declared=True)
        self.assertEqual(out["provider"], "groq")
        self.assertEqual(len(out["attempts"]), 6)

    def test_served_model_recorded_when_substituted(self):
        r = Router(env={}, transport=ok_transport("other-model"))
        out = r.chat(MSG, synthetic_declared=True)
        self.assertEqual(out["served_model"], "other-model")
        self.assertNotEqual(out["requested_model"], out["served_model"])

    def test_empty_content_fails_over(self):
        def transport(url, headers, body, timeout):
            if "ovh" in url:
                return 200, {"model": "m",
                             "choices": [{"message": {"content": ""}}]}
            return 200, {"model": "m",
                         "choices": [{"message": {"content": "hi"}}]}

        out = Router(env={}, transport=transport).chat(MSG, synthetic_declared=True)
        self.assertEqual(out["provider"], "ai-horde")

    def test_no_account_judge_families(self):
        # Judge pool without any signup: qwen, llama, nemotron.
        # Mixed gateways (pollinations, kilo) are excluded.
        fams = [p.family for p in Router(env={}).candidates(
            role="judge", executor_family="claude")]
        self.assertEqual(fams, ["qwen", "llama", "nemotron"])

    def test_anonymous_static_key_and_attribution_sent(self):
        seen = {}

        def transport(url, headers, body, timeout):
            seen.update(headers)
            return 200, {"model": body["model"],
                         "choices": [{"message": {"content": "hi"}}]}

        horde = [p for p in Router(env={}).candidates()
                 if p.name == "ai-horde"]
        Router(providers=horde, env={}, transport=transport).chat(MSG, synthetic_declared=True)
        self.assertEqual(seen["Authorization"], "Bearer 0000000000")
        self.assertIn("X-Title", seen)

    def test_cloudflare_needs_account_id(self):
        r = Router(env={"CLOUDFLARE_WORKERS_AI_API_KEY": "x"})
        self.assertNotIn("cloudflare", [p.name for p in r.candidates()])
        r2 = Router(env={"CLOUDFLARE_WORKERS_AI_API_KEY": "x",
                         "CLOUDFLARE_ACCOUNT_ID": "acct"})
        cf = [p for p in r2.candidates() if p.name == "cloudflare"][0]
        self.assertIn("/accounts/acct/", cf.url(r2.env))

    def test_private_ok_provider_can_serve_private(self):
        p = Provider("local", "http://localhost:11434/v1", "m", "local",
                     "unlimited", privacy_tier=PRIVACY_PRIVATE,
                     signup="none")
        r = Router(providers=[p], env={}, transport=ok_transport())
        self.assertEqual(r.chat(MSG, privacy=PRIVACY_PRIVATE)["content"],
                         '{"ok":true}')


if __name__ == "__main__":
    unittest.main()
