"""Engagement registry: clients, sites and contract terms, as JSON.

Store layout (a plain directory, no database):

    <store>/engagements.json                 the registry
    <store>/<engagement-id>/evidence.jsonl    the change trail
    <store>/<engagement-id>/measurements/     frozen measurement bundles

Contract terms carry everything the fee calculator needs: a fixed
fee, a unit price per outcome metric (JPY per +1 percentage point of
improvement), an optional cap, and the measurement period. Dates are
ISO dates (YYYY-MM-DD); the period bounds are inclusive.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

INDUSTRIES = ("ec", "saas", "travel")
METRIC_TASK = "task_completion"
METRIC_CITATION = "citation_recommendation"
METRICS = (METRIC_TASK, METRIC_CITATION)

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9\-_]*$")


@dataclass
class Contract:
    fixed_fee_jpy: int = 0
    unit_prices_jpy: dict = field(default_factory=dict)  # metric -> JPY per +1pt
    cap_jpy: int | None = None
    period_start: str = ""  # YYYY-MM-DD, inclusive
    period_end: str = ""    # YYYY-MM-DD, inclusive

    def unit_price(self, metric: str) -> int:
        return int(self.unit_prices_jpy.get(metric, 0))


@dataclass
class Engagement:
    id: str
    client: str
    site_url: str
    industry: str
    brand_terms: list  # names / domain used by the citation judge
    contract: Contract = field(default_factory=Contract)
    created_at: str = ""
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Engagement":
        contract = Contract(**(data.get("contract") or {}))
        return cls(id=data["id"], client=data.get("client", ""),
                   site_url=data["site_url"], industry=data["industry"],
                   brand_terms=list(data.get("brand_terms", [])),
                   contract=contract,
                   created_at=data.get("created_at", ""),
                   notes=data.get("notes", ""))


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class Store:
    """A directory holding the registry and per-engagement records."""

    def __init__(self, root) -> None:
        self.root = Path(root)

    # -- paths ----------------------------------------------------------
    @property
    def registry_path(self) -> Path:
        return self.root / "engagements.json"

    def engagement_dir(self, engagement_id: str) -> Path:
        return self.root / engagement_id

    def evidence_path(self, engagement_id: str) -> Path:
        return self.engagement_dir(engagement_id) / "evidence.jsonl"

    def measurements_dir(self, engagement_id: str) -> Path:
        return self.engagement_dir(engagement_id) / "measurements"

    # -- registry ---------------------------------------------------------
    def _load_registry(self) -> list:
        if not self.registry_path.exists():
            return []
        return json.loads(self.registry_path.read_text(encoding="utf-8"))

    def _save_registry(self, entries: list) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.registry_path.write_text(
            json.dumps(entries, ensure_ascii=False, indent=1), encoding="utf-8")

    def create(self, engagement: Engagement) -> Engagement:
        if not _ID_RE.match(engagement.id):
            raise ValueError(f"engagement id は英小文字・数字・ハイフンで指定してください: {engagement.id}")
        if engagement.industry not in INDUSTRIES:
            raise ValueError(f"industry は {INDUSTRIES} のいずれかです: {engagement.industry}")
        entries = self._load_registry()
        if any(e["id"] == engagement.id for e in entries):
            raise ValueError(f"engagement id が重複しています: {engagement.id}")
        if not engagement.created_at:
            engagement.created_at = _now()
        entries.append(engagement.to_dict())
        self._save_registry(entries)
        self.measurements_dir(engagement.id).mkdir(parents=True, exist_ok=True)
        return engagement

    def get(self, engagement_id: str) -> Engagement:
        for e in self._load_registry():
            if e["id"] == engagement_id:
                return Engagement.from_dict(e)
        raise KeyError(f"engagement が見つかりません: {engagement_id}")

    def list(self) -> list:
        return [Engagement.from_dict(e) for e in self._load_registry()]
