"""Decision-proxy tiers T0-T3 with shadow-mode promotion (v1.20).

Competition import (Gemini side). Proxy authority was binary before:
reversible low-risk decisions could be taken, everything else
queued. That gives no path for trust to grow on evidence, and no
brake when it should shrink. Tiers per decision domain:

  T0 shadow:    propose only, never execute; owner decides.
  T1 execute + report: reversible low-risk, owner sees each one.
  T2 execute + journal: reversible, owner reviews the journal.
  T3 execute + notify after: broader reversible scope, still
                journaled, owner notified after the fact.

Hard ceiling at every tier: spending, external sending,
irreversible decisions, and people/contract matters are never
proxied, whatever the tier. Unknown reversibility is treated as
irreversible (unclassified must not read as safe).

Promotion is earned in shadow mode: the proxy records what it
would have decided, the owner's actual decision is recorded
against it, and a domain promotes one tier only when the last N
consecutive scored shadow decisions agree at >= 95%. One window,
one tier; the window resets after promotion so each tier is earned
separately. An owner overturn of an executed proxy decision
demotes the domain one tier immediately.
"""
from __future__ import annotations

import hashlib

from .core import fmt_dt, utcnow

TIERS = ("T0", "T1", "T2", "T3")
PROMOTION_WINDOW = 20
PROMOTION_AGREEMENT = 0.95
NEVER_PROXY = ("spending", "external_sending", "irreversible",
               "people_or_contract")

PROXY_SCHEMA = """
CREATE TABLE IF NOT EXISTS proxy_state(
  domain TEXT PRIMARY KEY, tier TEXT NOT NULL DEFAULT 'T0',
  window_start_id INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT);
CREATE TABLE IF NOT EXISTS proxy_shadow_log(
  id INTEGER PRIMARY KEY, domain TEXT NOT NULL,
  proposed TEXT NOT NULL, owner_decision TEXT,
  agree INTEGER, executed INTEGER NOT NULL DEFAULT 0,
  overturned INTEGER NOT NULL DEFAULT 0,
  dedup_key TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS proxy_shadow_domain
  ON proxy_shadow_log(domain, id);
"""


def ensure_proxy_schema(register):
    register.conn.executescript(PROXY_SCHEMA)
    register.conn.commit()


def _tier_index(tier):
    return TIERS.index(tier)


def get_tier(register, domain):
    ensure_proxy_schema(register)
    row = register.conn.execute(
        "SELECT tier FROM proxy_state WHERE domain=?",
        (domain,)).fetchone()
    return row[0] if row else "T0"


def _set_tier(register, domain, tier, window_start_id, now):
    register.conn.execute(
        "INSERT INTO proxy_state(domain,tier,window_start_id,updated_at) "
        "VALUES(?,?,?,?) ON CONFLICT(domain) DO UPDATE SET "
        "tier=excluded.tier, window_start_id=excluded.window_start_id, "
        "updated_at=excluded.updated_at",
        (domain, tier, window_start_id, fmt_dt(now or utcnow())))
    register.conn.commit()


def classify_ceiling(reversible=None, spending=False,
                     external_sending=False, people_or_contract=False,
                     text=None):
    """Highest tier a decision could ever run at, by its nature.
    Returns (ceiling_tier, reasons). Hard stops cap at T0 (shadow /
    owner queue) regardless of earned trust.

    When text is given, the gate reads it (crucible import): hard-
    stop execution language caps at T0 even when reversible=True is
    declared. Declared flags are claims; the words are evidence."""
    reasons = []
    if text:
        from .crucible import scan_decision_text
        scan = scan_decision_text(text)
        for category in scan["categories"]:
            reasons.append(f"text:{category}")
    if spending:
        reasons.append("spending")
    if external_sending:
        reasons.append("external_sending")
    if people_or_contract:
        reasons.append("people_or_contract")
    if reversible is not True:
        reasons.append("irreversible" if reversible is False
                       else "reversibility_unknown")
    if reasons:
        return "T0", reasons
    return "T3", []


def can_execute(register, domain, reversible=None, spending=False,
                external_sending=False, people_or_contract=False,
                text=None):
    """May the proxy execute this decision now? Requires earned tier
    >= T1 and a ceiling above T0. T0 domains propose in shadow."""
    tier = get_tier(register, domain)
    ceiling, reasons = classify_ceiling(
        reversible=reversible, spending=spending,
        external_sending=external_sending,
        people_or_contract=people_or_contract, text=text)
    allowed = _tier_index(tier) >= 1 and ceiling != "T0"
    return {"domain": domain, "tier": tier, "ceiling": ceiling,
            "hard_stops": reasons, "execute": allowed,
            "mode": ("execute" if allowed else
                     "shadow-propose" if ceiling != "T0"
                     else "owner-queue")}


def record_shadow(register, domain, proposed, owner_decision=None,
                  executed=False, now=None,
                  window=PROMOTION_WINDOW,
                  agreement=PROMOTION_AGREEMENT):
    """Record one shadow (or executed) proxy decision and, when the
    owner's decision is known, score agreement. Checks promotion:
    last `window` consecutive scored records since the window start
    with agreement >= `agreement` promotes one tier and resets the
    window. Returns state including any promotion."""
    ensure_proxy_schema(register)
    now = now or utcnow()
    proposed = str(proposed).strip()
    if not proposed:
        raise ValueError("proposed decision must not be empty")
    agree = None
    if owner_decision is not None:
        agree = int(str(owner_decision).strip().lower()
                    == proposed.lower())
    key = hashlib.sha256(
        f"{domain}|{proposed}|{owner_decision}|{fmt_dt(now)}"
        .encode()).hexdigest()
    cur = register.conn.execute(
        "INSERT INTO proxy_shadow_log(domain,proposed,owner_decision,"
        "agree,executed,dedup_key,created_at) VALUES(?,?,?,?,?,?,?)",
        (domain, proposed, owner_decision, agree, int(bool(executed)),
         key, fmt_dt(now)))
    log_id = cur.lastrowid
    register.conn.commit()
    tier = get_tier(register, domain)
    row = register.conn.execute(
        "SELECT window_start_id FROM proxy_state WHERE domain=?",
        (domain,)).fetchone()
    window_start = row[0] if row else 0
    scored = [r[0] for r in register.conn.execute(
        "SELECT agree FROM proxy_shadow_log WHERE domain=? AND id>? "
        "AND agree IS NOT NULL ORDER BY id", (domain, window_start))]
    promoted = False
    agreement_rate = None
    if len(scored) >= window:
        last = scored[-window:]
        agreement_rate = sum(last) / window
        if agreement_rate >= agreement and _tier_index(tier) < 3:
            tier = TIERS[_tier_index(tier) + 1]
            _set_tier(register, domain, tier, log_id, now)
            promoted = True
            register.audit(
                "proxy-promotion",
                f"domain '{domain}' promoted to {tier}: "
                f"{agreement_rate:.0%} agreement over {window} "
                "consecutive shadow decisions", now, reversible=True)
    register.audit("proxy-shadow",
                   f"domain '{domain}' proposed at {tier}"
                   + (f", agree={agree}" if agree is not None else
                      ", unscored"), now, reversible=True)
    return {"domain": domain, "tier": tier, "log_id": log_id,
            "agree": agree, "scored_in_window": len(scored),
            "window": window, "agreement_rate": agreement_rate,
            "promoted": promoted}


def record_overturn(register, domain, log_id=None, now=None):
    """Owner overturned an executed proxy decision: demote one tier
    immediately (floor T0) and reset the promotion window. Trust
    shrinks faster than it grows."""
    ensure_proxy_schema(register)
    now = now or utcnow()
    if log_id is None:
        row = register.conn.execute(
            "SELECT id FROM proxy_shadow_log WHERE domain=? "
            "AND executed=1 ORDER BY id DESC LIMIT 1",
            (domain,)).fetchone()
        log_id = row[0] if row else None
    if log_id is not None:
        register.conn.execute(
            "UPDATE proxy_shadow_log SET overturned=1 WHERE id=? "
            "AND domain=?", (log_id, domain))
        register.conn.commit()
    tier = get_tier(register, domain)
    new_tier = TIERS[max(0, _tier_index(tier) - 1)]
    last_id = register.conn.execute(
        "SELECT COALESCE(MAX(id),0) FROM proxy_shadow_log "
        "WHERE domain=?", (domain,)).fetchone()[0]
    _set_tier(register, domain, new_tier, last_id, now)
    register.audit("proxy-demotion",
                   f"domain '{domain}' demoted {tier}->{new_tier} "
                   "after owner overturn", now, reversible=True)
    return {"domain": domain, "from": tier, "tier": new_tier}


def proxy_stats(register):
    """Anonymized aggregates: domains per tier, shadow counts,
    agreement rate, overturns. Domain names are operational labels,
    not personal data, but counts only leave through here."""
    ensure_proxy_schema(register)
    conn = register.conn
    by_tier = dict(conn.execute(
        "SELECT tier,COUNT(*) FROM proxy_state GROUP BY tier").fetchall())
    totals = conn.execute(
        "SELECT COUNT(*),COALESCE(SUM(agree IS NOT NULL),0),"
        "COALESCE(SUM(agree),0),COALESCE(SUM(executed),0),"
        "COALESCE(SUM(overturned),0) FROM proxy_shadow_log").fetchone()
    scored = int(totals[1])
    return {
        "domains": sum(by_tier.values()),
        "by_tier": {t: by_tier.get(t, 0) for t in TIERS},
        "shadow_records": totals[0],
        "scored": scored,
        "agreement_rate": round(totals[2] / scored, 4) if scored else None,
        "executed": int(totals[3]),
        "overturned": int(totals[4]),
        "promotion_rule": f">={PROMOTION_AGREEMENT:.0%} agreement over "
                          f"{PROMOTION_WINDOW} consecutive shadow "
                          "decisions, one tier at a time",
    }
