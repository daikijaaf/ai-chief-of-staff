"""Agent task-completion simulator (outcome metric A).

Question answered: can an agent, starting from the site's top page,
actually complete the tasks the business cares about — reach a
product's details, reach a form *and identify every required field*,
reach the legally required pages, find the contact point?

Method (deterministic, reproducible):

- Bounded crawl from the top page: same-origin links only, GET only,
  at most ``max_pages`` pages (default 30). Links whose text looks
  like a required/important page (特定商取引法, 料金, 申込, …) are
  queued first so the budget is spent where the tasks look.
- Each task is judged from the crawled pages alone, and every
  judgement records its evidence: which page, and what on it matched.
- A task is pass / fail / unknown. Unknown means the crawl could not
  establish the answer (for example no form exists in reach) — it is
  excluded from the rate's denominator, the same rule as the
  diagnosis checks. The rate is pass / (pass + fail).

This is a static proxy: it proves reachability and machine
identifiability in the served HTML, not a live agent's task success.
That limit is stated wherever the number is used.
"""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass, field
from urllib.parse import urldefrag, urljoin, urlsplit

from ..fetch import FetchResult, fetch
from ..parse import Page, parse_html

_SKIP_EXT = (".jpg", ".jpeg", ".png", ".gif", ".svg", ".css", ".js",
             ".zip", ".pdf", ".ico", ".woff", ".woff2", ".mp4", ".webp")
_PRIORITY_HINTS = ("特定商取引法", "特商法", "プライバシー", "お問い合わせ", "問い合わせ",
                   "料金", "プラン", "申込", "申し込み", "登録", "予約", "ヘルプ",
                   "サポート", "ドキュメント", "キャンセル", "規約", "約款",
                   "商品", "カート", "購入", "contact", "pricing", "signup",
                   "register", "support", "docs", "terms", "cancel")
_EXCLUDED_FIELD_TYPES = {"hidden", "submit", "button", "reset", "image"}


@dataclass
class CrawledPage:
    url: str
    status: int | None
    page: Page | None
    error: str = ""


@dataclass
class TaskResult:
    task_id: str
    name: str
    status: str  # pass | fail | unknown
    evidence: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"task_id": self.task_id, "name": self.name,
                "status": self.status, "evidence": self.evidence}


@dataclass
class TaskRun:
    start_url: str
    industry: str
    max_pages: int
    crawled: list  # [{url, status}]
    results: list  # [TaskResult]
    rate: float | None  # pass / (pass + fail); None if nothing judged

    def to_dict(self) -> dict:
        return {"start_url": self.start_url, "industry": self.industry,
                "max_pages": self.max_pages,
                "crawled": self.crawled,
                "results": [r.to_dict() for r in self.results],
                "rate": self.rate}


def _normalize(base: str, href: str) -> str | None:
    if not href:
        return None
    joined, _frag = urldefrag(urljoin(base, href))
    parts = urlsplit(joined)
    if parts.scheme not in ("http", "https"):
        return None
    if parts.path.lower().endswith(_SKIP_EXT):
        return None
    return joined


def crawl(start_url: str, *, max_pages: int = 30, fetcher=fetch,
          overrides: dict | None = None) -> list:
    """Breadth-first crawl, priority to important-looking links."""
    overrides = overrides or {}
    origin = urlsplit(start_url).netloc
    seen: set[str] = set()
    pages: list[CrawledPage] = []
    queue: deque = deque([start_url])
    seen.add(start_url)
    while queue and len(pages) < max_pages:
        url = queue.popleft()
        if url in overrides:
            html = overrides[url]
            pages.append(CrawledPage(url, 200, parse_html(html)))
            result_text = html
            current = pages[-1]
        else:
            r: FetchResult = fetcher(url)
            if r.error or r.status is None or r.status >= 400 or not r.text:
                pages.append(CrawledPage(url, r.status, None,
                                         r.error or f"HTTP {r.status}"))
                continue
            current = CrawledPage(r.final_url or url, r.status, parse_html(r.text))
            pages.append(current)
            result_text = r.text
        if current.page is None:
            continue
        links = []
        for href, label in current.page.links:
            nxt = _normalize(current.url, href)
            if nxt is None or nxt in seen:
                continue
            if urlsplit(nxt).netloc != origin:
                continue
            seen.add(nxt)
            links.append((nxt, label))
        links.sort(key=lambda kv: 0 if any(h in kv[1] for h in _PRIORITY_HINTS) else 1)
        for nxt, _label in links:
            queue.append(nxt)
    return pages


# ---------------------------------------------------------------------------
# Shared judges
# ---------------------------------------------------------------------------


def _pages_with(pages: list, *patterns: str) -> list:
    out = []
    rx = [re.compile(p, re.IGNORECASE) for p in patterns]
    for cp in pages:
        if cp.page is None:
            continue
        blob = cp.url + " " + cp.page.title + " " + cp.page.text[:400]
        if any(r.search(blob) for r in rx):
            out.append(cp)
    return out


def _reachable(pages: list, task_id: str, name: str, patterns: list,
               what: str) -> TaskResult:
    hits = _pages_with(pages, *patterns)
    if hits:
        cp = hits[0]
        return TaskResult(task_id, name, "pass",
                          [f"{what}に該当するページを取得できました: {cp.url}",
                           f"根拠: タイトル「{cp.page.title}」または URL・本文に "
                           f"{patterns[0]} 等の手がかり"])
    # Weaker evidence: a link pointing at it exists but the page itself
    # was not fetched within the crawl budget.
    link_rx = [re.compile(p, re.IGNORECASE) for p in patterns]
    for cp in pages:
        if cp.page is None:
            continue
        for href, label in cp.page.links:
            if any(r.search(label) or r.search(href) for r in link_rx):
                return TaskResult(task_id, name, "unknown",
                                  [f"{what}へのリンクは {cp.url} にありますが、"
                                   "クロールの上限内でそのページ自体は取得できませんでした"])
    return TaskResult(task_id, name, "fail",
                      [f"クロールした {len(pages)} ページの範囲に{what}が見当たりません"])


def _judge_form(pages: list, task_id: str, name: str,
                keywords: list) -> TaskResult:
    """A form counts as completable when an agent can identify every
    user-facing field: each has a label (element, wrapping, or aria)."""
    candidates = []
    for cp in pages:
        if cp.page is None:
            continue
        blob = (cp.url + " " + cp.page.title).lower()
        for form in cp.page.forms:
            user_fields = [f for f in form.fields
                           if f.type not in _EXCLUDED_FIELD_TYPES]
            if len(user_fields) < 2:
                continue
            relevance = 1 if any(k in blob or k in (form.action or "").lower()
                                 for k in keywords) else 0
            candidates.append((relevance, len(user_fields), cp, form, user_fields))
    if not candidates:
        return TaskResult(task_id, name, "unknown",
                          ["クロール範囲に、項目 2 件以上のフォームが見つかりませんでした"
                           "（到達できない、またはログインの先にある可能性があります）"])
    candidates.sort(key=lambda c: (-c[0], -c[1]))
    _rel, _n, cp, _form, user_fields = candidates[0]
    unlabeled = [f for f in user_fields
                 if not (f.label_text or f.wrapped_in_label
                         or f.aria_label or f.aria_labelledby)]
    if not unlabeled:
        return TaskResult(task_id, name, "pass",
                          [f"フォームのあるページ: {cp.url}",
                           f"項目 {len(user_fields)} 件すべてに label（要素・内包・aria）が"
                           "関連付いており、機械が各項目の意味を識別できます"])
    names = ", ".join(f.name or f.id or f.type for f in unlabeled[:8])
    return TaskResult(task_id, name, "fail",
                      [f"フォームのあるページ: {cp.url}",
                       f"項目 {len(user_fields)} 件中 {len(unlabeled)} 件に label が"
                       f"関連付いておらず、機械が意味を識別できません: {names}"])


def _judge_contact(pages: list) -> TaskResult:
    for cp in pages:
        if cp.page is None:
            continue
        if re.search(r"tel:\+?[\d\-]+", " ".join(h for h, _ in cp.page.links)) \
                or any(h.startswith("mailto:") for h, _ in cp.page.links):
            return TaskResult("contact", "問い合わせ先を特定できる", "pass",
                              [f"{cp.url} に tel: / mailto: の連絡先リンクがあります"])
    return _reachable(pages, "contact", "問い合わせ先を特定できる",
                      ["お問い合わせ", "問い合わせ", "contact"],
                      "問い合わせページ")


# ---------------------------------------------------------------------------
# Industry templates
# ---------------------------------------------------------------------------


def _tasks_ec(pages: list) -> list:
    product = _reachable(pages, "product_detail", "商品・サービスの詳細情報に到達できる",
                         ["商品", "product", "item"], "商品詳細ページ")
    # Strengthen the product evidence: a price or Product structured data.
    detail_pages = [cp for cp in pages if cp.page is not None and (
        "Product" in cp.page.ld_json_types
        or re.search(r"[¥￥]\s?[\d,]+|\d[\d,]*\s?円", cp.page.text))]
    if detail_pages and product.status != "pass":
        cp = detail_pages[0]
        product = TaskResult("product_detail", "商品・サービスの詳細情報に到達できる",
                             "pass",
                             [f"価格表記または Product 構造化データのあるページ: {cp.url}"])
    return [
        product,
        _judge_form(pages, "application_form", "申込・注文フォームに到達し、全必須項目を機械が識別できる",
                    ["order", "cart", "checkout", "注文", "購入", "申込"]),
        _reachable(pages, "tokushoho", "特定商取引法ページに到達できる",
                   ["特定商取引法", "特商法"], "特定商取引法ページ"),
        _judge_contact(pages),
    ]


def _tasks_saas(pages: list) -> list:
    return [
        _reachable(pages, "pricing", "料金ページに到達できる",
                   ["料金", "プラン", "pricing", "plans"], "料金ページ"),
        _judge_form(pages, "application_form", "申込・登録フォームに到達し、全必須項目を機械が識別できる",
                    ["signup", "register", "trial", "申込", "登録", "資料請求", "問い合わせ",
                     "contact", "demo"]),
        _reachable(pages, "docs_help", "ドキュメント・ヘルプに到達できる",
                   ["ヘルプ", "サポート", "ドキュメント", "docs", "support", "help"],
                   "ドキュメント・ヘルプページ"),
        _judge_contact(pages),
    ]


def _tasks_travel(pages: list) -> list:
    return [
        _reachable(pages, "plan_detail", "プラン・商品の詳細情報に到達できる",
                   ["プラン", "ツアー", "宿泊", "plan", "tour"], "プラン詳細ページ"),
        _judge_form(pages, "reservation_form", "予約フォームに到達し、全必須項目を機械が識別できる",
                    ["reserve", "booking", "予約", "申込"]),
        _reachable(pages, "terms", "キャンセル・約款ページに到達できる",
                   ["キャンセル", "利用規約", "約款", "terms"], "キャンセル・約款ページ"),
        _judge_contact(pages),
    ]


TEMPLATES = {"ec": _tasks_ec, "saas": _tasks_saas, "travel": _tasks_travel}


def run_tasks(start_url: str, industry: str, *, max_pages: int = 30,
              fetcher=fetch, overrides: dict | None = None) -> TaskRun:
    if industry not in TEMPLATES:
        raise ValueError(f"industry は {tuple(TEMPLATES)} のいずれかです: {industry}")
    pages = crawl(start_url, max_pages=max_pages, fetcher=fetcher,
                  overrides=overrides)
    results = TEMPLATES[industry](pages)
    judged = [r for r in results if r.status in ("pass", "fail")]
    rate = (sum(1 for r in judged if r.status == "pass") / len(judged)) if judged else None
    return TaskRun(start_url=start_url, industry=industry, max_pages=max_pages,
                   crawled=[{"url": cp.url, "status": cp.status} for cp in pages],
                   results=results, rate=rate)
