"""Capability sprint (2026-12-12): close the measured gaps.

Four additions, each aimed at a number, not a slogan:

1. Missing-field proposals: due/owner/source inferred from context
   with an explicit confidence and basis, returned as proposals.
   Nothing is written silently; applying a proposal only fills an
   empty field, records provenance in meta, and keeps
   needs_confirmation unless confidence is high. A proposal is a
   guess wearing a label, never a fabricated fact.
2. Premise flag scan: the premise gate rejects decision/action/
   commitment items at ingestion, but question/risk/watchlist items
   were never checked. The scan flags open items of every kind
   whose text matches the premise ledger (weighted label + event),
   so a conflict surfaces instead of sitting unexamined.
3. Similar-overdue context for prediction lives in core
   (_feature_strengths); see chief.prediction INITIAL_WEIGHTS.
4. Hybrid extraction lives in chief.adapters.llm.HybridExtractor:
   rules first (precision 1.000, recall 0.682 on the natural
   held-out set), LLM only for lines the rules miss or leave
   ambiguous. Measured hybrid: precision 0.978 / recall 0.989 on
   the same 209-line held-out set (docs/13).

Honest limits: date/owner inference is pattern-based and will
misread context; confidence numbers are calibrated by judgment,
not measured accuracy. Premise matching is the same keyword
tripwire as the gate. None of this is owner-level judgment; it
removes mechanical misses so judgment is spent where it matters.
"""
from __future__ import annotations

import json
import re
from datetime import timedelta

from .core import OPEN_STATUSES, fmt_dt, parse_dt, utcnow

# Relative-date phrases -> (days offset or weekday, confidence).
# Weekday: next occurrence strictly after today (0=Mon..6=Sun).
_WEEKDAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
    "月曜": 0, "火曜": 1, "水曜": 2, "木曜": 3,
    "金曜": 4, "土曜": 5, "日曜": 6,
}
_RELATIVE = [
    (r"\b(?:today|eod|end of day)\b|今日中|本日中", 0, 0.85),
    (r"\btomorrow\b|明日", 1, 0.85),
    (r"\bday after tomorrow\b|明後日", 2, 0.85),
    (r"\bthis week\b|今週中", "friday", 0.55),
    (r"\bnext week\b|来週", 7, 0.45),
    (r"\bin (\d+) days?\b|(\d+)日後", "ndays", 0.8),
]


def _propose_due(text, now):
    lowered = (text or "").lower()
    m = re.search(r"\b(?:by|due|before)\s+(\d{4}-\d{2}-\d{2})\b", lowered)
    if m:
        return m.group(1), 0.95, f"explicit date '{m.group(1)}' in context"
    for pattern, offset, confidence in _RELATIVE:
        m = re.search(pattern, lowered)
        if not m:
            continue
        if offset == "ndays":
            days = int(m.group(1) or m.group(2))
            due = now + timedelta(days=days)
        elif offset == "friday":
            delta = (4 - now.weekday()) % 7
            due = now + timedelta(days=delta)
        else:
            due = now + timedelta(days=offset)
        return (due.strftime("%Y-%m-%d"), confidence,
                f"relative phrase '{m.group(0)}' resolved from "
                f"{now.strftime('%Y-%m-%d')}")
    for name, weekday in _WEEKDAYS.items():
        if re.search(rf"\b(?:by|before|on)\s+{name}\b", lowered) or \
                re.search(rf"{name}日?まで", text or ""):
            delta = (weekday - now.weekday()) % 7 or 7
            due = now + timedelta(days=delta)
            return (due.strftime("%Y-%m-%d"), 0.7,
                    f"weekday '{name}' resolved to next occurrence")
    return None


def _propose_owner(text, author):
    m = re.search(r"@([A-Za-z][\w-]*)", text or "")
    if m:
        return m.group(1), 0.8, f"@mention '@{m.group(1)}' in context"
    m = re.match(r"\s*([A-Z][a-z]+)(?:,|\s+(?:can|could|please)\b)",
                 text or "")
    if m:
        return m.group(1), 0.6, f"addressed to '{m.group(1)}' at line start"
    if re.search(r"\bI(?:'ll| will| promise| commit)\b|私が|任せてください",
                 text or "") and author:
        return author, 0.75, "first-person commitment by the author"
    if author:
        return author, 0.35, "record author (weak: authors often relay others' work)"
    return None


def propose_missing_fields(register, item_id, context_text="",
                           author=None, now=None):
    """Propose values for an item's empty due/owner/source_ts fields.

    Returns {field: {value, confidence, basis, status}} and writes
    nothing. Context defaults to the item title; callers with the
    originating record should pass its full text and author.
    """
    now = now or utcnow()
    item = register.get(item_id)
    if item is None:
        raise ValueError(f"no item #{item_id}")
    text = context_text or item["title"]
    proposals = {}
    if not item["due"]:
        found = _propose_due(text, now)
        if found:
            value, confidence, basis = found
            proposals["due"] = {"value": value, "confidence": confidence,
                                "basis": basis,
                                "status": "proposed-not-applied"}
    if not item["owner"]:
        found = _propose_owner(text, author)
        if found:
            value, confidence, basis = found
            proposals["owner"] = {"value": value,
                                  "confidence": confidence,
                                  "basis": basis,
                                  "status": "proposed-not-applied"}
    if not item["source_ts"]:
        created = parse_dt(item["created_at"])
        if created:
            proposals["source_ts"] = {
                "value": fmt_dt(created), "confidence": 0.3,
                "basis": "registration time (weak proxy for source time)",
                "status": "proposed-not-applied"}
    return proposals


def apply_proposals(register, item_id, proposals, min_confidence=0.6,
                    now=None):
    """Apply proposals at/above min_confidence to empty fields only.

    Provenance (value, confidence, basis) is merged into item meta
    under 'field_proposals'; needs_confirmation is cleared only when
    every applied field is >= 0.8 confident and owner+due are both
    present afterward. Existing values are never overwritten.
    Returns {field: applied_bool}.
    """
    now = now or utcnow()
    item = register.get(item_id)
    if item is None:
        raise ValueError(f"no item #{item_id}")
    applied = {}
    updates = {}
    for field_name, proposal in proposals.items():
        if item[field_name] or proposal["confidence"] < min_confidence:
            applied[field_name] = False
            continue
        updates[field_name] = proposal["value"]
        applied[field_name] = True
    if updates:
        meta = json.loads(item["meta"] or "{}")
        meta.setdefault("field_proposals", {}).update(
            {f: proposals[f] for f in updates})
        register.conn.execute(
            "UPDATE items SET meta=? WHERE id=?",
            (json.dumps(meta), item_id))
        register._commit()
        register.update_item(item_id, now=now, **{
            f: v for f, v in updates.items() if f in ("owner", "due")})
        if "source_ts" in updates:
            register.conn.execute(
                "UPDATE items SET source_ts=? WHERE id=? AND "
                "(source_ts IS NULL OR source_ts='')",
                (updates["source_ts"], item_id))
            register._commit()
        refreshed = register.get(item_id)
        if refreshed["owner"] and refreshed["due"] and all(
                proposals[f]["confidence"] >= 0.8 for f in updates):
            register.update_item(item_id, now=now, needs_confirmation=0)
        register.audit(
            "field-proposals-applied",
            f"item #{item_id} filled {sorted(updates)} from proposals "
            f"(min_confidence {min_confidence})", now, reversible=True)
    return applied


def premise_flag_scan(register, now=None):
    """Flag open items (any kind) conflicting with the premise ledger.

    The ingestion gate rejects decision/action/commitment items;
    question/risk/watchlist items enter unchecked, and premises
    added later never re-examine existing items. This scan closes
    both holes as a flag, not a deletion: weighted 'premise-conflict'
    label (source premise-scan, trust 0.8) plus an event, idempotent
    within 24h per item. Returns flagged [{item_id, violations}].
    """
    now = now or utcnow()
    flagged = []
    for item in register.list_items():
        if item["status"] not in OPEN_STATUSES:
            continue
        violations = register.check_premises(
            " ".join(x for x in (item["title"],
                                 item["deliverable"] or "") if x))
        if not violations:
            continue
        recent = register.conn.execute(
            "SELECT MAX(created_at) FROM labels WHERE item_id=? AND "
            "label='premise-conflict' AND source='premise-scan' AND "
            "invalidates=0", (item["id"],)).fetchone()[0]
        last = parse_dt(recent) if recent else None
        if last is not None and now - last < timedelta(hours=24):
            continue
        register.add_label(item["id"], "premise-conflict", weight=0.9,
                           source="premise-scan", source_trust=0.8,
                           now=now)
        register.record_event(
            "premise-conflict", item["id"],
            f"item #{item['id']} conflicts with premise(s) "
            + ", ".join(f"#{v['id']} ({v['subject']}: {v['rule']})"
                        for v in violations),
            meta={"premise_ids": [v["id"] for v in violations]},
            now=now)
        flagged.append({"item_id": item["id"],
                        "premise_ids": [v["id"] for v in violations]})
    return flagged
