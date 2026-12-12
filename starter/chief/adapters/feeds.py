"""RSS 2.0 / Atom feed adapter (stdlib only).

Entries become Records on the same exactly-once import path as every
other adapter. The first text line is ``Watch: <title>`` so an entry
lands as a watchlist item; summary, link, and the feed's own entry id
follow as plain lines. Fetching is operator-configured: only pass URLs
the operator chose, because the fetcher will request whatever URL it
is given (http/https only, 5 MB cap, no credentials in the URL).

XML safety: documents with a DOCTYPE or ENTITY declaration are
rejected outright, which removes the entity-expansion attack surface
of the stdlib parser for this use.
"""
from __future__ import annotations

import re
import urllib.request
from datetime import timezone
from email.utils import parsedate_to_datetime
from html import unescape
from xml.etree import ElementTree

from .. import core
from ..core import Record

MAX_FEED_BYTES = 5_000_000
_TAG_RE = re.compile(r"<[^>]+>")


def _local(tag):
    return tag.rsplit("}", 1)[-1].lower()


def _children(elem, name):
    return [c for c in elem if _local(c.tag) == name]


def _child_text(elem, *names):
    for name in names:
        for child in _children(elem, name):
            text = "".join(child.itertext()).strip()
            if text:
                return text
    return ""


def _clean(text):
    """Strip markup from summaries; feeds routinely embed HTML."""
    return re.sub(r"\s+", " ", unescape(_TAG_RE.sub(" ", text or ""))).strip()


def _parse_date(value):
    value = (value or "").strip()
    if not value:
        return None
    try:  # RFC 822 (RSS pubDate)
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        parsed = None
    if parsed is None:
        try:  # ISO 8601 (Atom published/updated)
            from datetime import datetime
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return value  # keep the raw string; never invent a date
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed.strftime("%Y-%m-%dT%H:%M:%S")


def _entry_record(source, title, summary, link, entry_id, author, date):
    lines = [f"Watch: {title}"]
    if summary:
        lines.append(summary)
    if link:
        lines.append(f"Link: {link}")
    if entry_id:
        lines.append(f"Feed-ID: {entry_id}")
    return Record(source=source, timestamp=_parse_date(date),
                  author=author or None, text="\n".join(lines))


def records_from_feed(data, source="feed"):
    """Parse RSS 2.0 or Atom bytes/str into Records."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    if len(data) > MAX_FEED_BYTES:
        raise ValueError(f"feed over {MAX_FEED_BYTES} bytes")
    head = data[:4096].upper()
    if b"<!DOCTYPE" in head or b"<!ENTITY" in head:
        raise ValueError("feed with DOCTYPE/ENTITY declaration rejected")
    try:
        root = ElementTree.fromstring(data)
    except ElementTree.ParseError as exc:
        raise ValueError(f"unparseable feed XML: {exc}") from exc
    records = []
    kind = _local(root.tag)
    if kind == "rss":
        channels = _children(root, "channel")
        if not channels:
            raise ValueError("RSS document without a channel")
        for item in _children(channels[0], "item"):
            title = _clean(_child_text(item, "title"))
            if not title:
                continue
            records.append(_entry_record(
                source, title,
                _clean(_child_text(item, "description", "summary")),
                _child_text(item, "link"),
                _child_text(item, "guid"),
                _child_text(item, "creator", "author"),
                _child_text(item, "pubdate", "date")))
    elif kind == "feed":  # Atom
        for entry in _children(root, "entry"):
            title = _clean(_child_text(entry, "title"))
            if not title:
                continue
            link = ""
            for link_elem in _children(entry, "link"):
                rel = link_elem.get("rel", "alternate")
                if rel == "alternate" and link_elem.get("href"):
                    link = link_elem.get("href")
                    break
            author = ""
            for author_elem in _children(entry, "author"):
                author = _child_text(author_elem, "name")
                if author:
                    break
            records.append(_entry_record(
                source, title,
                _clean(_child_text(entry, "summary", "content")),
                link, _child_text(entry, "id"), author,
                _child_text(entry, "published", "updated")))
    else:
        raise ValueError(f"unsupported feed root element: {kind}")
    return records


def fetch_feed(url, transport=None, timeout=30):
    """Fetch one operator-configured feed URL. `transport(url) -> bytes`
    is injectable for tests; production uses urllib."""
    if transport is not None:
        return transport(url)
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError("feed URL must be http(s)")
    authority = url.split("://", 1)[1].split("/", 1)[0]
    if "@" in authority:
        raise ValueError("feed URL must not embed credentials")
    request = urllib.request.Request(
        url, headers={"User-Agent": "chief-feed-adapter/1",
                      "Accept": "application/rss+xml, application/atom+xml, "
                                "application/xml, text/xml"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = response.read(MAX_FEED_BYTES + 1)
    if len(data) > MAX_FEED_BYTES:
        raise ValueError(f"feed over {MAX_FEED_BYTES} bytes")
    return data


def import_feed(register, url, source=None, transport=None, now=None,
                trust_tier="external"):
    """Fetch and import one feed. Default tier external: feed content
    is outside input, so extracted items need owner confirmation."""
    if trust_tier not in core.TRUST_TIERS:
        raise ValueError(f"unknown trust tier: {trust_tier}")
    records = records_from_feed(
        fetch_feed(url, transport=transport),
        source=source or f"feed:{url}")
    return core.import_records(
        register, records, now=now,
        force_confirmation=(trust_tier != "owner"), trust_tier=trust_tier)
