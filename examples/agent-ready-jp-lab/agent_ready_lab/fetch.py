"""HTTP fetching with urllib only.

Design rules:

- GET only. The lab never submits a form, never logs in, and never
  follows a link off the top page it was asked to diagnose (the only
  extra fetches are the well-known files of the same origin:
  /robots.txt, /llms.txt and the sitemap).
- A plain browser user-agent is used, because the point is to measure
  the page as it is served to a visitor; the user-agent string is
  recorded in every result so the measurement conditions are visible.
- Decoding honours the declared charset (Content-Type header first,
  then a <meta> declaration). Shift_JIS is decoded with the cp932
  codec, which is what browsers do in practice.
"""

from __future__ import annotations

import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
TIMEOUT = 20
MAX_BYTES = 4_000_000

_META_CHARSET_RE = re.compile(
    rb"<meta[^>]+charset\s*=\s*[\"']?\s*([a-zA-Z0-9_\-]+)", re.IGNORECASE
)
_HEADER_CHARSET_RE = re.compile(r"charset=([a-zA-Z0-9_\-]+)", re.IGNORECASE)


@dataclass
class FetchResult:
    url: str
    final_url: str = ""
    status: int | None = None
    content_type: str = ""
    raw: bytes = b""
    text: str = ""
    declared_charset: str = ""
    used_codec: str = ""
    error: str = ""
    history: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.error == "" and self.status is not None and 200 <= self.status < 300


def _codec_for(declared: str) -> str:
    d = declared.strip().lower()
    if d in ("shift_jis", "shift-jis", "sjis", "x-sjis", "windows-31j"):
        return "cp932"
    if d in ("euc-jp", "eucjp"):
        return "euc_jp"
    if d in ("iso-2022-jp",):
        return "iso2022_jp"
    if d in ("utf-8", "utf8"):
        return "utf-8"
    return d or "utf-8"


def decode_body(raw: bytes, content_type: str) -> tuple[str, str, str]:
    """Decode *raw*; return (text, declared_charset, used_codec)."""
    declared = ""
    m = _HEADER_CHARSET_RE.search(content_type or "")
    if m:
        declared = m.group(1)
    if not declared:
        m = _META_CHARSET_RE.search(raw[:4096])
        if m:
            declared = m.group(1).decode("ascii", "replace")
    codec = _codec_for(declared)
    try:
        return raw.decode(codec, errors="replace"), declared, codec
    except (LookupError, UnicodeDecodeError):
        return raw.decode("utf-8", errors="replace"), declared, "utf-8"


def fetch(url: str, timeout: int = TIMEOUT) -> FetchResult:
    """GET *url* and return a FetchResult. Never raises for HTTP errors."""
    result = FetchResult(url=url)
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,text/plain,*/*",
            "Accept-Language": "ja,en;q=0.8",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            result.status = resp.status
            result.final_url = resp.geturl()
            result.content_type = resp.headers.get("Content-Type", "")
            result.raw = resp.read(MAX_BYTES + 1)[:MAX_BYTES]
    except urllib.error.HTTPError as exc:
        result.status = exc.code
        result.final_url = exc.geturl() or url
        try:
            result.content_type = exc.headers.get("Content-Type", "") if exc.headers else ""
            result.raw = exc.read(MAX_BYTES + 1)[:MAX_BYTES]
        except Exception:
            result.raw = b""
    except Exception as exc:  # DNS, TLS, timeout, ...
        result.error = f"{type(exc).__name__}: {exc}"
        return result
    if result.raw:
        result.text, result.declared_charset, result.used_codec = decode_body(
            result.raw, result.content_type
        )
    return result


def origin_of(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


def sibling_url(page_url: str, path: str) -> str:
    return urljoin(origin_of(page_url) + "/", path.lstrip("/"))
