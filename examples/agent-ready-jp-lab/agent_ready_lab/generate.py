"""Generate an agent-facing summary file (llms.txt format) from a page.

This is the smallest working version of the "agent layer": instead of
rebuilding the site, produce a plain-text map of it that an agent can
read first. The output is a *draft*: it is assembled mechanically from
the top page (title, meta description, headings, navigation links and
the legally required pages), and the header says so. A human must
check it before publishing it as /llms.txt.
"""

from __future__ import annotations

from urllib.parse import urljoin, urlsplit

from .fetch import fetch
from .parse import Page, parse_html

_REQUIRED_LINK_HINTS = (
    ("特定商取引法に基づく表記", ("特定商取引法", "特商法")),
    ("プライバシーポリシー", ("プライバシーポリシー", "プライバシー", "個人情報")),
    ("利用規約", ("利用規約",)),
    ("お問い合わせ", ("お問い合わせ", "contact")),
    ("会社概要・運営者情報", ("会社概要", "運営会社", "about")),
    ("返品・返金について", ("返品", "返金")),
    ("FAQ・ヘルプ", ("faq", "ヘルプ", "よくある質問")),
)


def _site_name(page: Page) -> str:
    og = page.meta.get("og:site_name", "").strip()
    if og:
        return og
    title = page.title.strip()
    if not title:
        return "(タイトルなし)"
    parts = [title]
    for sep in ("｜", "|", " - ", " – ", "／", "»", "｜"):
        if sep in title:
            parts = [p.strip() for p in title.split(sep) if p.strip()]
            break
    if len(parts) > 1:
        h1s = {t.strip() for lv, t in page.headings if lv == 1}
        for part in parts:
            if part in h1s:
                return part
        return parts[0]
    return title


def _description(page: Page) -> str:
    desc = page.meta.get("description", "").strip() or page.meta.get("og:description", "").strip()
    if desc:
        return desc
    text = page.text.strip()
    return (text[:160] + "…") if len(text) > 160 else text


def _same_origin(base: str, href: str) -> bool:
    if not href:
        return False
    joined = urljoin(base, href)
    return urlsplit(joined).netloc == urlsplit(base).netloc


def build_llms_draft(url: str, page: Page) -> str:
    """Assemble the llms.txt draft text from a parsed top page."""
    name = _site_name(page)
    lines = []
    lines.append("<!-- 自動生成された下書きです。内容を確認し、不要なリンクを除いてから "
                 "/llms.txt として公開してください。生成元: agent-ready-jp-lab -->")
    lines.append(f"# {name}")
    lines.append("")
    lines.append(f"> {_description(page)}")
    lines.append("")
    lines.append(f"トップページ: {url}")
    lines.append("")

    sections = [(lv, t) for lv, t in page.headings if t]
    if sections:
        lines.append("## 主要セクション（見出しより）")
        for lv, t in sections[:20]:
            lines.append(f"- {t}")
        lines.append("")

    seen: set[str] = set()
    nav_links = []
    for href, label in page.links:
        if not label or not _same_origin(url, href):
            continue
        joined = urljoin(url, href)
        if joined in seen or joined == url:
            continue
        seen.add(joined)
        nav_links.append((label, joined))
    if nav_links:
        lines.append("## 主要リンク")
        for label, joined in nav_links[:30]:
            lines.append(f"- [{label}]({joined})")
        lines.append("")

    required = []
    for title, hints in _REQUIRED_LINK_HINTS:
        for href, label in page.links:
            if any(h in label for h in hints):
                required.append((title, urljoin(url, href)))
                break
    if required:
        lines.append("## 必須情報・連絡先")
        for title, joined in required:
            lines.append(f"- [{title}]({joined})")
        lines.append("")

    types = sorted(set(page.ld_json_types))
    if types:
        lines.append("## 構造化データで宣言されている情報")
        lines.append(f"- {', '.join(types)}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def generate_for_url(url: str) -> str:
    """Fetch *url* and return the llms.txt draft. Raises on fetch failure."""
    result = fetch(url)
    if result.error or result.status is None or result.status >= 400:
        raise RuntimeError(f"取得に失敗しました: {url} status={result.status} {result.error}")
    page = parse_html(result.text)
    return build_llms_draft(result.final_url or url, page)
