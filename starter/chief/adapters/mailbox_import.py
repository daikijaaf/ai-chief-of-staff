"""Email import adapter: mbox archives and single .eml messages.

Stdlib only (mailbox + email with the default policy, so encoded-word
headers and charsets decode properly). Each message becomes one Record:
subject line first, then the text/plain body (HTML-only mail is
reduced to text). Attachments are never opened; their names are listed
so the owner knows something was attached. Nothing is sent, ever;
this is import of an export the operator already holds.
"""
from __future__ import annotations

import email
import mailbox
import re
from datetime import timezone
from email import policy
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path

from .. import core
from ..core import Record

MAX_MESSAGE_BYTES = 10_000_000


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        if tag in ("p", "br", "div", "li", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def _html_to_text(html):
    parser = _TextExtractor()
    parser.feed(html or "")
    text = "".join(parser.parts)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _part_text(part):
    try:
        content = part.get_content()
    except Exception:
        payload = part.get_payload(decode=True) or b""
        content = payload.decode(
            part.get_content_charset() or "utf-8", errors="replace")
    return content if isinstance(content, str) else ""


def _message_body(message):
    plain, html, attachments = [], [], []
    parts = message.walk() if message.is_multipart() else [message]
    for part in parts:
        if part.get_content_maintype() == "multipart":
            continue
        filename = part.get_filename()
        if filename or part.get_content_disposition() == "attachment":
            attachments.append(filename or "(unnamed attachment)")
            continue
        if part.get_content_type() == "text/plain":
            plain.append(_part_text(part))
        elif part.get_content_type() == "text/html":
            html.append(_part_text(part))
    body = "\n".join(p.strip() for p in plain if p.strip())
    if not body and html:
        body = _html_to_text("\n".join(html))
    return body.strip(), attachments


def _message_timestamp(message):
    header = message.get("Date")
    if header is None:
        return None
    parsed = getattr(header, "datetime", None)
    if parsed is None:
        try:
            parsed = parsedate_to_datetime(str(header))
        except (TypeError, ValueError):
            return str(header)
    if parsed is not None and parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed.strftime("%Y-%m-%dT%H:%M:%S") if parsed else str(header)


def record_from_message(message, source):
    subject = str(message.get("Subject") or "(no subject)").strip()
    author = str(message.get("From") or "").strip() or None
    body, attachments = _message_body(message)
    lines = [f"Subject: {subject}"]
    message_id = str(message.get("Message-ID") or "").strip()
    if message_id:
        lines.append(f"Message-ID: {message_id}")
    if body:
        lines.extend(["", body])
    if attachments:
        lines.extend(["", "Attachments (not imported): "
                      + ", ".join(attachments)])
    text = "\n".join(lines).strip()
    if len(text.encode("utf-8")) > MAX_MESSAGE_BYTES:
        raise ValueError("message body over size cap")
    return Record(source=source, timestamp=_message_timestamp(message),
                  author=author, text=text)


def records_from_mbox(path, source=None):
    path = Path(path)
    source = source or f"mbox:{path.name}"
    box = mailbox.mbox(
        str(path), create=False,
        factory=lambda stream: email.message_from_binary_file(
            stream, policy=policy.default))
    try:
        return [record_from_message(message, source) for message in box]
    finally:
        box.close()


def records_from_eml(path, source=None):
    path = Path(path)
    with path.open("rb") as stream:
        message = email.message_from_binary_file(
            stream, policy=policy.default)
    return [record_from_message(message, source or f"eml:{path.name}")]


def import_mbox(register, path, source=None, now=None,
                trust_tier="external"):
    """Import an mbox export. Default tier external: mail is outside
    input even when the mailbox is the owner's, because senders are
    not the owner. Pass trust_tier='owner' only for a mailbox that
    contains solely the owner's own directives."""
    if trust_tier not in core.TRUST_TIERS:
        raise ValueError(f"unknown trust tier: {trust_tier}")
    return core.import_records(
        register, records_from_mbox(path, source=source), now=now,
        force_confirmation=(trust_tier != "owner"), trust_tier=trust_tier)
