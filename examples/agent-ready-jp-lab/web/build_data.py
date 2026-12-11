"""Regenerate the browser app's bundled data files.

    python web/build_data.py

- web/samples_data.js  <- results/measurement.json (the Python-side
  measured results, shown in the app as 「実測済みサンプル」)
- web/fixtures_data.js <- tests/fixtures/*.html plus the same stub
  well-known files the Python tests use (tests/test_checks.py), so the
  in-app fixture self-diagnosis scores exactly what the Python tests
  score.

Both outputs are generated files; do not edit them by hand.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_checks import GOOD_LLMS, GOOD_ROBOTS  # noqa: E402

# Mirrors the bad-fixture stub in tests/test_checks.py (TestBadFixture).
BAD_ROBOTS = ("User-agent: GPTBot\nDisallow: /\n\n"
              "User-agent: ClaudeBot\nDisallow: /\n\n"
              "User-agent: *\nAllow: /\n")


def build_samples() -> None:
    data = json.loads((ROOT / "results" / "measurement.json")
                      .read_text(encoding="utf-8"))
    out = (
        "/* Generated from results/measurement.json by the Python measurement run.\n"
        " * Do not edit by hand. Regenerate: python -m agent_ready_lab batch,\n"
        " * then python web/build_data.py (see README: web/samples_data.js). */\n"
        "window.MEASUREMENT_DATA = "
        + json.dumps(data, ensure_ascii=False) + ";\n"
    )
    (WEB / "samples_data.js").write_text(out, encoding="utf-8")
    print(f"wrote web/samples_data.js ({len(data)} entries)")


def _optimize_expectation(html, declared, robots_text, robots_status,
                          llms_text, llms_status, sitemap):
    """Run the Python optimizer on a fixture and record the expected
    before / after / after-pack scores and change items, so the
    browser app's optimize self-diagnosis can compare its JavaScript
    port against the definition of record."""
    from agent_ready_lab.fetch import FetchResult
    from agent_ready_lab.generate import build_llms_draft
    from agent_ready_lab.optimize import (apply_robots_proposal,
                                          diagnose_parts, optimize_html)
    from agent_ready_lab.parse import parse_html

    def fr(status, text):
        return FetchResult(url="https://example.jp/", status=status, text=text)

    robots = fr(robots_status, robots_text)
    llms = fr(llms_status, llms_text)
    before = diagnose_parts("https://example.jp/", html,
                            declared_charset=declared, robots=robots,
                            llms=llms, sitemap=sitemap)
    opt = optimize_html(html, url="https://example.jp/",
                        declared_charset=declared)
    after_charset = "utf-8" if (opt.converted_from or opt.declaration_added) \
        else declared
    after = diagnose_parts("https://example.jp/", opt.html,
                           declared_charset=after_charset, robots=robots,
                           llms=llms, sitemap=sitemap)
    draft = build_llms_draft("https://example.jp/", parse_html(html))
    robots2 = fr(200, apply_robots_proposal(robots_text if robots_status == 200 else ""))
    pack = diagnose_parts("https://example.jp/", opt.html,
                          declared_charset=after_charset, robots=robots2,
                          llms=fr(200, draft), sitemap=sitemap)
    return {"beforeScore": before.score, "afterScore": after.score,
            "afterPackScore": pack.score,
            "changeItems": sorted(c.item for c in opt.changes),
            "convertedFrom": opt.converted_from}


def build_fixtures() -> None:
    good_html = (ROOT / "tests" / "fixtures" / "good.html").read_text(encoding="utf-8")
    bad_html = (ROOT / "tests" / "fixtures" / "bad.html").read_text(encoding="utf-8")
    fixtures = {
        "good": {
            "html": good_html,
            "robotsStatus": 200,
            "robotsText": GOOD_ROBOTS,
            "llmsStatus": 200,
            "llmsText": GOOD_LLMS,
            "sitemap": "found",
            "declaredCharset": "utf-8",
            "expected": {"min": 85,
                         "note": "良い例: スコア 85 以上が期待値（Python 側テストと同一）"},
            "optimize": _optimize_expectation(
                good_html, "utf-8", GOOD_ROBOTS, 200, GOOD_LLMS, 200, "found"),
        },
        "bad": {
            "html": bad_html,
            "robotsStatus": 200,
            "robotsText": BAD_ROBOTS,
            "llmsStatus": 404,
            "llmsText": "",
            "sitemap": "absent",
            "declaredCharset": "shift_jis",
            "expected": {"max": 50,
                         "note": "悪い例: スコア 50 以下が期待値（Python 側テストと同一）"},
            "optimize": _optimize_expectation(
                bad_html, "shift_jis", BAD_ROBOTS, 200, "", 404, "absent"),
        },
    }
    out = (
        "/* Generated from tests/fixtures/*.html and the stub well-known files used by\n"
        " * tests/test_checks.py. Do not edit by hand. Regenerate: python web/build_data.py. */\n"
        "window.FIXTURES = "
        + json.dumps(fixtures, ensure_ascii=False) + ";\n"
    )
    (WEB / "fixtures_data.js").write_text(out, encoding="utf-8")
    print("wrote web/fixtures_data.js")


if __name__ == "__main__":
    build_samples()
    build_fixtures()
