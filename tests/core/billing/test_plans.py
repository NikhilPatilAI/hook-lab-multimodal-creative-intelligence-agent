"""Plans, the India-time billing month, and the stub payment provider (no database)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from hooklab_core.billing.plans import PLANS, billing_month, get_plan
from hooklab_core.billing.provider import PaymentsNotLive, RazorpayStub
from hooklab_core.billing.quota import QuotaExceeded


def test_free_plan_matches_the_spec() -> None:
    free = get_plan("free")
    assert free.analyses_per_month == 5
    assert free.price_inr == 0
    assert set(PLANS) == {"free", "creator", "agency"}
    assert PLANS["creator"].analyses_per_month > free.analyses_per_month
    assert PLANS["agency"].analyses_per_month > PLANS["creator"].analyses_per_month


def test_an_unknown_plan_name_falls_back_to_free() -> None:
    assert get_plan("platinum").name == "free"


def test_the_month_is_counted_in_india_time() -> None:
    # 31 Dec 2026 20:00 UTC is already 1 Jan 2027 01:30 in India.
    start, end = billing_month(datetime(2026, 12, 31, 20, 0, tzinfo=UTC))
    assert start == datetime(2026, 12, 31, 18, 30, tzinfo=UTC)
    assert end == datetime(2027, 1, 31, 18, 30, tzinfo=UTC)
    start, end = billing_month(datetime(2026, 12, 31, 18, 0, tzinfo=UTC))
    assert start == datetime(2026, 11, 30, 18, 30, tzinfo=UTC)
    assert end == datetime(2026, 12, 31, 18, 30, tzinfo=UTC)


def test_the_stub_never_charges_and_says_so() -> None:
    stub = RazorpayStub(grants=False)
    order = stub.create_order(plan=get_plan("creator"), receipt="ws-1")
    assert order.provider == "razorpay_stub"
    assert order.order_id.startswith("order_stub_")
    assert order.amount_paise == get_plan("creator").price_inr * 100
    assert order.live is False
    with pytest.raises(PaymentsNotLive):
        stub.confirm(order.order_id)


def test_the_stub_grants_only_when_told_to() -> None:
    stub = RazorpayStub(grants=True)
    order = stub.create_order(plan=get_plan("agency"), receipt="ws-1")
    assert stub.confirm(order.order_id) is True


def test_the_free_plan_cannot_be_bought() -> None:
    with pytest.raises(ValueError, match="free"):
        RazorpayStub(grants=True).create_order(plan=get_plan("free"), receipt="ws-1")


def test_the_quota_message_names_the_reset_day_in_india_time() -> None:
    _, end = billing_month(datetime(2026, 12, 15, tzinfo=UTC))
    message = str(QuotaExceeded("analyses", 5, "Free", end))
    assert message == (
        "You have used all 5 analyses on the Free plan this month. They reset on 1 Jan."
    )
