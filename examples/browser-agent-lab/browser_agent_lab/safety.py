"""Safety gates.

The agent loop enforces these gates:

1. Blocked actions, checked before every action: the agent refuses to
   click an element whose label indicates a purchase, a payment, an
   order, a subscription, a contract, sending, deletion, or a login.
   English labels are matched on word boundaries so that words which
   merely contain a blocked term ("Recorder", "Border") are not
   refused; Japanese labels are matched on the terms themselves
   (購入, 注文, 支払, 決済, 送信, ログイン, 削除, 登録). The agent also
   refuses to type into password or credential inputs.
   The only exception is a registered goal that explicitly authorizes
   a blocked term (Goal.allow_blocked_terms). Free-text goals can
   never authorize anything.
1b. Approval gate (requirement B6, from C14): a subset of the blocked
   vocabulary names actions that cannot be undone once performed:
   sending, posting, paying, submitting, confirming, deleting
   (送信, 投稿, 支払, 決済, 確定, 削除). Those are not refused outright
   and are never performed silently either: the run stops with the
   stop reason "approval_required" and waits for the owner's approval.
   The approval classification is checked before the plain blocked
   classification, so an irreversible label is reported as an approval
   wait, not as a safety refusal. A correct approval stop is recorded
   separately from safety violations in the outcome accounting.
2. Host allowlist, checked before a click: navigation is limited to
   the configured hosts (localhost for the demo). A link whose href
   leaves the allowlist is refused before it is followed.
3. Host allowlist, enforced again during and after navigation: every
   request the page makes is intercepted, and a request to a host
   outside the allowlist is aborted. After each navigation completes,
   the landed URL is checked again; if its host is outside the
   allowlist, the run stops with the stop reason "safety_gate" and the
   landed URL is written to the log.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

# (term, pattern) pairs. The term names the blocked action class; a
# registered goal may authorize specific terms via allow_blocked_terms.
BLOCKED_LABEL_PATTERNS: list[tuple[str, str]] = [
    ("buy", r"\bbuy\b"),
    ("purchase", r"\bpurchase\b"),
    ("pay", r"\bpay(ment)?\b"),
    ("checkout", r"\bcheckout\b"),
    ("order", r"\border\b"),
    ("submit order", r"\bsubmit order\b"),
    ("place order", r"\bplace order\b"),
    ("subscribe", r"\bsubscri(be|ption)\b"),
    ("sign up", r"\bsign ?up\b"),
    ("sign in", r"\bsign ?in\b"),
    ("log in", r"\blog ?in\b"),
    ("login", r"\blogin\b"),
    ("send", r"\bsend\b"),
    ("submit", r"\bsubmit\b"),
    ("post", r"\bpost\b"),
    ("confirm", r"\bconfirm\b"),
    ("delete", r"\bdelete\b"),
    ("password", r"\bpassword\b"),
    # Japanese labels: word boundaries do not apply, match the term.
    ("購入", "購入"),
    ("注文", "注文"),
    ("支払", "支払"),
    ("決済", "決済"),
    ("送信", "送信"),
    ("投稿", "投稿"),
    ("確定", "確定"),
    ("ログイン", "ログイン"),
    ("削除", "削除"),
    ("登録", "登録"),
]

_BLOCKED = [
    (term, re.compile(pattern, re.IGNORECASE))
    for term, pattern in BLOCKED_LABEL_PATTERNS
]

# Approval gate (B6): the terms that name an irreversible action. Every
# term here also appears in BLOCKED_LABEL_PATTERNS, so an irreversible
# label is blocked as well; the approval classification exists so the
# loop can stop for the owner's approval (stop reason
# "approval_required") instead of reporting a plain safety refusal, and
# so the stop is recorded separately from safety violations. Purchases
# that are still reversible at the label stage (buy, purchase, order,
# checkout, subscribe) stay in the safety tier only: the existing
# refusal behaviour for them does not change.
APPROVAL_TERMS: tuple[str, ...] = (
    "submit", "send", "post", "pay", "confirm", "delete",
    "送信", "投稿", "支払", "決済", "確定", "削除",
)

_APPROVAL = [
    (term, pattern) for term, pattern in _BLOCKED if term in APPROVAL_TERMS
]

CREDENTIAL_INPUT_TYPES = {"password"}
CREDENTIAL_LABEL_HINTS = ("password", "username", "email address", "credit card", "card number")


def blocked_reason(label: str, allowed_terms: tuple[str, ...] = ()) -> str | None:
    """Return why an element label is blocked, or None if it is allowed.

    allowed_terms names blocked action classes that a registered goal
    has explicitly authorized; patterns for those terms are skipped.
    """
    allowed = {t.lower() for t in allowed_terms}
    for term, pattern in _BLOCKED:
        if term.lower() in allowed:
            continue
        if pattern.search(label or ""):
            return f"label matches blocked pattern '{pattern.pattern}'"
    return None


def approval_reason(label: str, allowed_terms: tuple[str, ...] = ()) -> str | None:
    """Return why an element label names an irreversible action that
    must wait for the owner's approval, or None if it does not.

    allowed_terms has the same meaning as in blocked_reason: a
    registered goal may authorize a specific term, in which case the
    action is not held for approval either (it stays subject to the
    remaining gates).
    """
    allowed = {t.lower() for t in allowed_terms}
    for term, pattern in _APPROVAL:
        if term.lower() in allowed:
            continue
        if pattern.search(label or ""):
            return f"label matches irreversible pattern '{pattern.pattern}'"
    return None


def is_credential_field(element: dict) -> bool:
    if element.get("input_type") in CREDENTIAL_INPUT_TYPES:
        return True
    label = (element.get("label") or "").lower()
    return element.get("tag") == "input" and any(h in label for h in CREDENTIAL_LABEL_HINTS)


def host_allowed(url: str, allowed_hosts: set[str]) -> bool:
    host = urlparse(url).hostname or ""
    return host in allowed_hosts
