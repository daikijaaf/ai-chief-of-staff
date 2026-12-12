"""Authenticated principals and 12-role write permissions.

Expert-review fix (v1.26): a source string is not an identity.
Writing ``source="owner"`` used to mint human-priority labels with
10x weight. Now human/owner priority requires an authenticated
Principal: possession of the token in CHIEF_OWNER_TOKEN (compared
in constant time), never a self-declared string. Role writes are
checked against ROLE_WRITE_PERMISSIONS: each of the 12 roles may
write only the thought types / label surfaces / item kinds its
mandate covers (crucible design, now enforced in code).
"""
from __future__ import annotations

import hmac
import os
from dataclasses import dataclass

HUMAN_SOURCES = ("manual", "human", "owner")

# role -> {"thoughts": {...}, "labels": bool, "items": {...}}
# Thought types: premise option evidence counterargument decision
# uncertainty. Item kinds are register kinds.
ROLE_WRITE_PERMISSIONS = {
    "executor": {"thoughts": {"option", "evidence", "uncertainty"},
                 "labels": False,
                 "items": {"action", "commitment"}},
    "supervisor": {"thoughts": {"counterargument", "evidence",
                                "uncertainty", "premise", "option"},
                   "labels": True,
                   "items": {"gap", "risk", "question"}},
    "premise-judge": {"thoughts": {"premise", "uncertainty"},
                      "labels": False, "items": {"question"}},
    "extractor": {"thoughts": {"evidence", "uncertainty"},
                  "labels": False,
                  "items": {"action", "decision", "question", "risk",
                            "commitment", "watchlist"}},
    "labeler": {"thoughts": {"evidence", "uncertainty"},
                "labels": True, "items": set()},
    "predictor": {"thoughts": {"evidence", "uncertainty"},
                  "labels": True, "items": {"risk"}},
    "pmo": {"thoughts": {"evidence", "uncertainty", "option"},
            "labels": True,
            "items": {"action", "question", "risk", "commitment"}},
    "market-researcher": {"thoughts": {"evidence", "option",
                                       "uncertainty"},
                          "labels": False,
                          "items": {"watchlist", "question"}},
    "decision-proxy": {"thoughts": {"decision", "option",
                                    "uncertainty"},
                       "labels": False, "items": {"decision"}},
    "evolution-competition": {"thoughts": {"option",
                                           "counterargument",
                                           "evidence"},
                              "labels": False,
                              "items": {"gap", "question"}},
    "data-quality": {"thoughts": {"evidence", "uncertainty",
                                  "counterargument"},
                     "labels": True, "items": {"gap", "risk"}},
    "reporter": {"thoughts": {"evidence", "uncertainty"},
                 "labels": False, "items": set()},
}
ROLE_NAMES = tuple(ROLE_WRITE_PERMISSIONS)


@dataclass(frozen=True)
class Principal:
    """An authenticated writer. Construct via authenticate_owner()
    or role_principal(); direct construction with authenticated=True
    is possible in-process (same trust boundary as the DB file) but
    the CLI and adapters only mint principals from token possession
    or a fixed role assignment, never from a payload string."""
    name: str
    kind: str  # "owner" | "human" | "role" | "auto"
    authenticated: bool = False

    @property
    def is_human(self):
        return self.authenticated and self.kind in ("owner", "human")


def authenticate_owner(token, env=None):
    """Return an owner Principal iff token matches CHIEF_OWNER_TOKEN.
    No configured token = no owner authentication is possible
    (fail closed, human labels cannot be minted at all)."""
    env = os.environ if env is None else env
    expected = env.get("CHIEF_OWNER_TOKEN") or ""
    if not expected or not token:
        return None
    if hmac.compare_digest(str(token), expected):
        return Principal("owner", "owner", authenticated=True)
    return None


def role_principal(role):
    if role not in ROLE_WRITE_PERMISSIONS:
        raise ValueError(f"unknown role '{role}'")
    return Principal(role, "role", authenticated=True)


def check_write(source, principal=None, thought_type=None,
                label=False, item_kind=None):
    """Enforce identity + role permission for one write.

    - source claiming human/owner/manual requires an authenticated
      human principal; a bare string is refused.
    - source naming one of the 12 roles must stay inside that
      role's write permissions.
    - other sources (auto, importers, ...) may write but never at
      human priority; rank is computed from the stored source, and
      human sources can only be stored through this gate.
    """
    s = (source or "").strip().lower()
    if s in HUMAN_SOURCES:
        if principal is None or not principal.is_human:
            raise PermissionError(
                f"source '{s}' claims human priority but no "
                "authenticated owner/human principal was presented; "
                "a self-declared string is not an identity "
                "(set CHIEF_OWNER_TOKEN and authenticate)")
        return
    if s in ROLE_WRITE_PERMISSIONS:
        perm = ROLE_WRITE_PERMISSIONS[s]
        if thought_type and thought_type not in perm["thoughts"]:
            raise PermissionError(
                f"role '{s}' may not write '{thought_type}' thoughts "
                f"(allowed: {sorted(perm['thoughts'])})")
        if label and not perm["labels"]:
            raise PermissionError(
                f"role '{s}' may not write labels")
        if item_kind and item_kind not in perm["items"]:
            raise PermissionError(
                f"role '{s}' may not write '{item_kind}' items "
                f"(allowed: {sorted(perm['items'])})")
