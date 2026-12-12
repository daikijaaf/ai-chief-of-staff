"""Calendar import adapter: iCalendar (.ics) VEVENTs, stdlib only.

Each event becomes one Record whose first line is ``Watch: <summary>``
so it lands as a watchlist item with start/end/location/organizer and
description as following lines. Cancelled events are skipped.
Recurrence (RRULE) is NOT expanded: the rule is recorded in the text
and the event imports once, at its first start. Expanding recurrences
honestly needs exception-date handling; silently importing only the
first occurrence without saying so would be worse than saying so.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from .. import core
from ..core import Record

MAX_ICS_BYTES = 10_000_000


def _unescape(value):
    return (value.replace("\\n", "\n").replace("\\N", "\n")
            .replace("\\,", ",").replace("\\;", ";")
            .replace("\\\\", "\\").strip())


def _unfold(text):
    lines = []
    for raw in re.split(r"\r\n|\r|\n", text):
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        elif raw.strip():
            lines.append(raw)
    return lines


def _parse_property(line):
    head, _, value = line.partition(":")
    parts = head.split(";")
    params = {}
    for part in parts[1:]:
        key, _, param_value = part.partition("=")
        params[key.strip().upper()] = param_value.strip().strip('"')
    return parts[0].strip().upper(), params, value.strip()


def _parse_datetime(value, params):
    """Return (iso_timestamp_or_None, human_label). All-day dates keep
    date precision; zoned times convert to UTC; floating times are
    kept as written because inventing a zone would misdate them."""
    value = value.strip()
    if re.fullmatch(r"\d{8}", value):  # VALUE=DATE, all-day
        parsed = datetime.strptime(value, "%Y%m%d")
        return parsed.strftime("%Y-%m-%d"), parsed.strftime("%Y-%m-%d")
    match = re.fullmatch(r"(\d{8}T\d{6})(Z)?", value)
    if not match:
        return None, value
    parsed = datetime.strptime(match.group(1), "%Y%m%dT%H%M%S")
    tzid = params.get("TZID")
    if match.group(2):  # trailing Z: already UTC
        return (parsed.strftime("%Y-%m-%dT%H:%M:%S"),
                parsed.strftime("%Y-%m-%dT%H:%M:%SZ"))
    if tzid:
        try:
            from zoneinfo import ZoneInfo
            aware = parsed.replace(tzinfo=ZoneInfo(tzid))
        except Exception:
            return (parsed.strftime("%Y-%m-%dT%H:%M:%S"),
                    f"{parsed.strftime('%Y-%m-%dT%H:%M:%S')} ({tzid})")
        utc = aware.astimezone(timezone.utc).replace(tzinfo=None)
        return (utc.strftime("%Y-%m-%dT%H:%M:%S"),
                f"{parsed.strftime('%Y-%m-%dT%H:%M:%S')} ({tzid})")
    return (parsed.strftime("%Y-%m-%dT%H:%M:%S"),
            parsed.strftime("%Y-%m-%dT%H:%M:%S") + " (floating)")


def records_from_ics(data, source="calendar"):
    if isinstance(data, bytes):
        if len(data) > MAX_ICS_BYTES:
            raise ValueError(f"ics over {MAX_ICS_BYTES} bytes")
        data = data.decode("utf-8", errors="replace")
    records, event = [], None
    for line in _unfold(data):
        name, params, value = _parse_property(line)
        if name == "BEGIN" and value.upper() == "VEVENT":
            event = {}
        elif name == "END" and value.upper() == "VEVENT" and event is not None:
            record = _event_record(event, source)
            if record is not None:
                records.append(record)
            event = None
        elif event is not None:
            event.setdefault(name, []).append((params, value))
    return records


def _first(event, name):
    values = event.get(name)
    return values[0] if values else ({}, "")


def _event_record(event, source):
    if _first(event, "STATUS")[1].upper() == "CANCELLED":
        return None
    summary = _unescape(_first(event, "SUMMARY")[1]) or "(untitled event)"
    start_params, start_value = _first(event, "DTSTART")
    timestamp, start_label = _parse_datetime(start_value, start_params)
    end_params, end_value = _first(event, "DTEND")
    _, end_label = _parse_datetime(end_value, end_params) if end_value \
        else (None, "")
    organizer = _unescape(_first(event, "ORGANIZER")[1])
    organizer = re.sub(r"^mailto:", "", organizer, flags=re.I)
    lines = [f"Watch: {summary}"]
    if start_label:
        lines.append(f"Starts: {start_label}"
                     + (f" Ends: {end_label}" if end_label else ""))
    location = _unescape(_first(event, "LOCATION")[1])
    if location:
        lines.append(f"Location: {location}")
    if organizer:
        lines.append(f"Organizer: {organizer}")
    attendees = [re.sub(r"^mailto:", "", _unescape(value), flags=re.I)
                 for _, value in event.get("ATTENDEE", [])]
    if attendees:
        lines.append("Attendees: " + ", ".join(attendees))
    uid = _first(event, "UID")[1].strip()
    if uid:
        lines.append(f"Event-ID: {uid}")
    rrule = _first(event, "RRULE")[1].strip()
    if rrule:
        lines.append(f"Recurrence (not expanded): {rrule}")
    description = _unescape(_first(event, "DESCRIPTION")[1])
    if description:
        lines.extend(["", description])
    return Record(source=source, timestamp=timestamp,
                  author=organizer or None, text="\n".join(lines))


def import_ics(register, path, source=None, now=None,
               trust_tier="external"):
    if trust_tier not in core.TRUST_TIERS:
        raise ValueError(f"unknown trust tier: {trust_tier}")
    path = Path(path)
    records = records_from_ics(
        path.read_bytes(), source=source or f"ics:{path.name}")
    return core.import_records(
        register, records, now=now,
        force_confirmation=(trust_tier != "owner"), trust_tier=trust_tier)
