"""Diagnosis orchestration: fetch a page and its well-known files,
run every check, and aggregate the score.

Score definition (public, also in the README):

    score = round(100 * earned_points / applicable_weight)

where items judged 判定不能 (unknown) are removed from the denominator
instead of being guessed. The report always shows the earned points,
the applicable weight and the list of unknown items next to the score.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import checks
from .fetch import USER_AGENT, fetch, sibling_url
from .parse import parse_html

_SITEMAP_LINE = re.compile(r"^\s*sitemap:\s*(\S+)", re.IGNORECASE | re.MULTILINE)


class FetchFailed(Exception):
    """The top page itself could not be fetched well enough to score."""

    def __init__(self, url: str, status, error: str):
        super().__init__(f"{url}: status={status} error={error}")
        self.url = url
        self.status = status
        self.error = error


@dataclass
class Report:
    url: str
    final_url: str
    fetched_at: str
    http_status: int | None
    user_agent: str
    items: list
    earned: float
    applicable_weight: int
    score: int | None
    html_bytes: int
    text_chars: int

    def to_dict(self) -> dict:
        return {
            "url": self.url,
            "final_url": self.final_url,
            "fetched_at": self.fetched_at,
            "http_status": self.http_status,
            "user_agent": self.user_agent,
            "score": self.score,
            "earned_points": self.earned,
            "applicable_weight": self.applicable_weight,
            "html_bytes": self.html_bytes,
            "text_chars": self.text_chars,
            "items": [item.to_dict() for item in self.items],
        }


def probe_sitemap(page_url: str, robots_text: str) -> tuple[str, str]:
    """Return (state, detail): found / absent / unknown for the sitemap."""
    candidates = _SITEMAP_LINE.findall(robots_text or "")
    candidates.append(sibling_url(page_url, "sitemap.xml"))
    saw_404 = False
    for cand in candidates:
        r = fetch(cand)
        if r.ok:
            return "found", f"サイトマップが取得できます: {cand}"
        if r.status == 404:
            saw_404 = True
        elif r.error:
            continue
    if saw_404:
        return "absent", "robots.txt の Sitemap 行も /sitemap.xml も見つかりません"
    return "unknown", "サイトマップの取得結果が不確定でした"


def diagnose(url: str) -> Report:
    """Fetch *url* and run the full check set. Raises FetchFailed."""
    main = fetch(url)
    if main.error or main.status is None or main.status >= 400:
        raise FetchFailed(url, main.status, main.error or f"HTTP {main.status}")
    page = parse_html(main.text)
    robots = fetch(sibling_url(url, "robots.txt"))
    llms = fetch(sibling_url(url, "llms.txt"))
    sitemap_state, sitemap_detail = probe_sitemap(url, robots.text if robots.ok else "")
    ctx = checks.Ctx(page=page, main=main, robots=robots, llms=llms,
                     sitemap=sitemap_state, sitemap_detail=sitemap_detail)
    items = [fn(ctx) for fn in checks.ALL_CHECKS]
    applicable = [i for i in items if i.fraction is not None]
    applicable_weight = sum(i.weight for i in applicable)
    earned = round(sum(i.points for i in applicable), 2)
    score = round(100 * earned / applicable_weight) if applicable_weight else None
    return Report(
        url=url,
        final_url=main.final_url,
        fetched_at=datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        http_status=main.status,
        user_agent=USER_AGENT,
        items=items,
        earned=earned,
        applicable_weight=applicable_weight,
        score=score,
        html_bytes=len(main.raw),
        text_chars=len(page.text),
    )
