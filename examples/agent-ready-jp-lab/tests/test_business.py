import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from agent_ready_lab.business import citations as cit
from agent_ready_lab.business import evidence as ev
from agent_ready_lab.business import fees as fees_mod
from agent_ready_lab.business import measure as measure_mod
from agent_ready_lab.business import tasks as tasks_mod
from agent_ready_lab.business.engagements import Contract, Engagement, Store
from agent_ready_lab.fetch import FetchResult


def make_contract(**kw):
    base = dict(fixed_fee_jpy=100_000,
                unit_prices_jpy={"task_completion": 5_000,
                                 "citation_recommendation": 8_000},
                cap_jpy=300_000, period_start="2026-12-01",
                period_end="2027-03-31")
    base.update(kw)
    return Contract(**base)


def make_comparison(task_delta=10.0, cit_delta=5.0, comparable=True):
    return {"comparable": comparable,
            "hard_warnings": [] if comparable else ["版が違います"],
            "warnings": [],
            "deltas": {"diagnosis_score": 3,
                       "task_completion_points": task_delta,
                       "citation_recommendation_points": cit_delta,
                       "citation_mention_points": cit_delta},
            "values": {}}


class TestEngagements(unittest.TestCase):
    def test_create_get_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(tmp)
            eng = Engagement(id="acme", client="Acme", site_url="https://example.jp/",
                             industry="ec", brand_terms=["Acme", "acme.example.jp"],
                             contract=make_contract())
            store.create(eng)
            got = store.get("acme")
            self.assertEqual(got.client, "Acme")
            self.assertEqual(got.contract.unit_price("task_completion"), 5_000)
            self.assertEqual(len(store.list()), 1)
            with self.assertRaises(ValueError):
                store.create(eng)  # duplicate id

    def test_evidence_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(tmp)
            store.create(Engagement(id="acme", client="A",
                                    site_url="https://example.jp/",
                                    industry="saas", brand_terms=["A"]))
            ev.append_evidence(store, "acme", "note", "テスト記録", {"x": 1})
            entries = ev.read_evidence(store, "acme")
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["summary"], "テスト記録")


class TestRecordOptimization(unittest.TestCase):
    def test_entries_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(tmp)
            store.create(Engagement(id="acme", client="A",
                                    site_url="https://example.jp/",
                                    industry="saas", brand_terms=["A"]))
            change = SimpleNamespace(item="G7", kind="属性追加", target="フォーム",
                                     detail="label を補完", draft=True)
            effect = SimpleNamespace(
                final_url="https://example.jp/",
                before=SimpleNamespace(score=50),
                after_html=SimpleNamespace(score=70),
                after_pack=SimpleNamespace(score=80),
                optimization=SimpleNamespace(changes=[change], manual=[],
                                             review=[]),
                pack_items=[])
            ev.record_optimization(store, "acme", effect)
            entries = ev.read_evidence(store, "acme")
            kinds = [e["kind"] for e in entries]
            self.assertIn("optimization_applied", kinds)
            applied = next(e for e in entries if e["kind"] == "optimization_applied")
            self.assertEqual(applied["detail"]["changes"][0]["expected_metric"],
                             "task_completion")


FAKE_SITE = {
    "https://example.jp/": """
        <html lang="ja"><head><title>テスト商店</title></head><body>
        <a href="/item/1">商品ページ</a>
        <a href="/order">注文フォーム</a>
        <a href="/tokushoho">特定商取引法に基づく表記</a>
        <a href="/contact">お問い合わせ</a>
        </body></html>""",
    "https://example.jp/item/1": """
        <html lang="ja"><head><title>商品A</title></head><body>
        <h1>商品A</h1><p>価格は 3,000円 です。カートに入れる。</p></body></html>""",
    "https://example.jp/order": """
        <html lang="ja"><head><title>注文</title></head><body>
        <form action="/order" method="post">
          <input type="text" name="namae">
          <input type="text" name="yuubin">
          <input type="submit" value="注文する">
        </form></body></html>""",
    "https://example.jp/tokushoho": """
        <html lang="ja"><head><title>特定商取引法に基づく表記</title></head>
        <body><p>販売事業者: テスト商店</p></body></html>""",
    "https://example.jp/contact": """
        <html lang="ja"><head><title>お問い合わせ</title></head><body>
        <a href="tel:+81300000000">03-0000-0000</a></body></html>""",
}


def fake_fetch(url):
    html = FAKE_SITE.get(url)
    if html is None:
        return FetchResult(url=url, status=404, text="")
    return FetchResult(url=url, final_url=url, status=200, text=html,
                       raw=html.encode("utf-8"))


class TestTaskSimulator(unittest.TestCase):
    def test_ec_template_rates(self):
        run = tasks_mod.run_tasks("https://example.jp/", "ec",
                                  fetcher=fake_fetch, max_pages=10)
        by_id = {r.task_id: r for r in run.results}
        self.assertEqual(by_id["product_detail"].status, "pass")
        self.assertEqual(by_id["tokushoho"].status, "pass")
        self.assertEqual(by_id["contact"].status, "pass")
        # The order form's fields have no labels: an agent cannot
        # identify them, so the form task must fail with evidence.
        self.assertEqual(by_id["application_form"].status, "fail")
        self.assertTrue(by_id["application_form"].evidence)
        self.assertEqual(run.rate, 0.75)

    def test_labeled_form_passes(self):
        site = dict(FAKE_SITE)
        site["https://example.jp/order"] = """
            <html lang="ja"><head><title>注文</title></head><body>
            <form action="/order" method="post">
              <label for="n">氏名</label><input type="text" id="n" name="namae">
              <label for="z">郵便番号</label><input type="text" id="z" name="yuubin">
            </form></body></html>"""

        def fetch2(url):
            html = site.get(url)
            if html is None:
                return FetchResult(url=url, status=404, text="")
            return FetchResult(url=url, final_url=url, status=200,
                               text=html, raw=html.encode("utf-8"))

        run = tasks_mod.run_tasks("https://example.jp/", "ec",
                                  fetcher=fetch2, max_pages=10)
        by_id = {r.task_id: r for r in run.results}
        self.assertEqual(by_id["application_form"].status, "pass")
        self.assertEqual(run.rate, 1.0)


class TestCitations(unittest.TestCase):
    def test_panels_have_20_questions(self):
        for industry in ("ec", "saas", "travel"):
            panel = cit.load_panel(industry)
            self.assertEqual(len(panel.questions), 20, industry)
            self.assertTrue(panel.version)

    def test_judge_answer(self):
        j = cit.judge_answer("おすすめは SampleSaaS です。多くの会社で使われています。",
                             ["SampleSaaS", "sample-saas.example.jp"])
        self.assertTrue(j["mentioned"])
        self.assertTrue(j["recommended"])
        j2 = cit.judge_answer("SampleSaaS というサービスもあります。詳細は公式サイトで。",
                              ["SampleSaaS"])
        self.assertTrue(j2["mentioned"])
        self.assertFalse(j2["recommended"])
        j3 = cit.judge_answer("弥生会計が定番です。", ["SampleSaaS"])
        self.assertFalse(j3["mentioned"])

    def test_dryrun_rates(self):
        panel = cit.load_panel("saas")
        answers = [{"question_id": q["id"],
                    "answer": "SampleSaaS がおすすめです。"} for q in panel.questions[:10]]
        answers += [{"question_id": q["id"], "answer": "分かりません。"}
                    for q in panel.questions[10:]]
        run = cit.run_panel_dryrun(panel, ["SampleSaaS"], answers)
        self.assertEqual(run["mention_rate"], 0.5)
        self.assertEqual(run["recommend_rate"], 0.5)
        self.assertEqual(run["cost"]["actual_usd"], 0.0)

    def test_estimate_within_budget(self):
        panel = cit.load_panel("saas")
        est = cit.estimate_cost(panel, max_tokens=400)
        self.assertGreater(est["estimated_usd_upper"], 0)
        self.assertLess(est["estimated_usd_upper"], 1.0)


class TestFees(unittest.TestCase):
    def test_normal_calculation(self):
        fee = fees_mod.calculate_fee(make_contract(), make_comparison(),
                                     "2027-01-15")
        self.assertEqual(fee["status"], "ok")
        # 100,000 + 10pt*5,000 + 5pt*8,000 = 190,000
        self.assertEqual(fee["total_jpy"], 190_000)
        self.assertTrue(fee["trace"])

    def test_cap_applies(self):
        fee = fees_mod.calculate_fee(
            make_contract(), make_comparison(task_delta=100.0, cit_delta=100.0),
            "2027-01-15")
        self.assertTrue(fee["cap_applied"])
        self.assertEqual(fee["total_jpy"], 300_000)

    def test_decline_bills_nothing(self):
        fee = fees_mod.calculate_fee(
            make_contract(), make_comparison(task_delta=-5.0, cit_delta=0.0),
            "2027-01-15")
        self.assertEqual(fee["total_jpy"], 100_000)

    def test_not_comparable_refused(self):
        fee = fees_mod.calculate_fee(
            make_contract(), make_comparison(comparable=False), "2027-01-15")
        self.assertEqual(fee["status"], "not_computable")
        self.assertEqual(fee["total_jpy"], 0)

    def test_out_of_period(self):
        fee = fees_mod.calculate_fee(make_contract(), make_comparison(),
                                     "2027-05-01")
        self.assertEqual(fee["status"], "out_of_period")
        self.assertEqual(fee["total_jpy"], 0)


class TestCompare(unittest.TestCase):
    def _bundle(self, *, checks_version="checks-x", panel_version="1.0",
                max_pages=30, score=50, task_rate=0.5, rec=0.2, men=0.4,
                model="m1", citations=True, override=False):
        return {"measured_at": "2026-12-07T00:00:00+09:00",
                "conditions": {"checks_version": checks_version,
                               "panel_version": panel_version,
                               "max_pages": max_pages,
                               "top_page_override": override},
                "diagnosis": {"score": score},
                "tasks": {"rate": task_rate},
                "citations": ({"recommend_rate": rec, "mention_rate": men,
                               "model": model} if citations else None)}

    def test_deltas(self):
        cmp_ = measure_mod.compare(
            self._bundle(),
            self._bundle(score=60, task_rate=0.75, rec=0.35, men=0.5))
        self.assertTrue(cmp_["comparable"])
        self.assertEqual(cmp_["deltas"]["task_completion_points"], 25.0)
        self.assertEqual(cmp_["deltas"]["citation_recommendation_points"], 15.0)
        self.assertEqual(cmp_["deltas"]["diagnosis_score"], 10)

    def test_version_mismatch_not_comparable(self):
        cmp_ = measure_mod.compare(self._bundle(),
                                   self._bundle(panel_version="2.0"))
        self.assertFalse(cmp_["comparable"])
        self.assertTrue(cmp_["hard_warnings"])

    def test_checks_version_stable(self):
        v1 = measure_mod.checks_version()
        v2 = measure_mod.checks_version()
        self.assertEqual(v1, v2)
        self.assertTrue(v1.startswith("checks-"))


if __name__ == "__main__":
    unittest.main()
