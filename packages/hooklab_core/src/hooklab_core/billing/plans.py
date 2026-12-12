"""Plans and the billing month.

Prices and the paid quotas are a business decision (ADR 0014), kept in this one table so they
change in one place. The free plan's 5 analyses a month comes from the spec (F12).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from typing import Final, Literal

PlanName = Literal["free", "creator", "agency"]
Metric = Literal["analyses", "surgeon_runs"]

# India has kept +05:30 with no daylight saving since 1945, so a fixed offset is exact and needs
# no tz database (Windows has none without the tzdata package).
IST: Final = timezone(timedelta(hours=5, minutes=30), "IST")


@dataclass(frozen=True, slots=True)
class Plan:
    name: PlanName
    label: str
    price_inr: int  # per month
    analyses_per_month: int
    surgeon_runs_per_month: int

    def limit(self, metric: Metric) -> int:
        return self.analyses_per_month if metric == "analyses" else self.surgeon_runs_per_month


PLANS: Final[dict[PlanName, Plan]] = {
    "free": Plan("free", "Free", 0, 5, 3),
    "creator": Plan("creator", "Creator", 499, 60, 30),
    "agency": Plan("agency", "Agency", 1999, 300, 150),
}


def get_plan(name: str) -> Plan:
    """The plan by name; anything unknown is treated as free, never as a paid plan."""
    for plan in PLANS.values():
        if plan.name == name:
            return plan
    return PLANS["free"]


def billing_month(now: datetime | None = None) -> tuple[datetime, datetime]:
    """Start and end (UTC) of the calendar month in India time that contains ``now``."""
    local = (now or datetime.now(UTC)).astimezone(IST)
    start = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    nxt = (start + timedelta(days=32)).replace(day=1)
    return start.astimezone(UTC), nxt.astimezone(UTC)
