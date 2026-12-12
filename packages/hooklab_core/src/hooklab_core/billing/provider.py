"""Payments behind one interface. Only a stub exists: it never charges and never calls Razorpay.

The live Razorpay adapter is ``TODO(blocked: Razorpay keys and Nikhil's go-ahead)``. It will
create an order through Razorpay's Orders API and verify the payment signature the checkout
returns before any plan changes. Until then the stub hands out a paid plan only when
``HOOKLAB_BILLING_STUB_GRANTS`` is on (the local demo), so a deployed stub gives nothing away.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import Protocol

from hooklab_core.billing.plans import Plan


class PaymentsNotLive(RuntimeError):
    """Payments are not switched on, so nothing was charged and no plan changed."""


@dataclass(frozen=True, slots=True)
class Order:
    provider: str
    order_id: str
    plan: str
    amount_paise: int
    live: bool


class PaymentProvider(Protocol):
    name: str
    live: bool

    def create_order(self, *, plan: Plan, receipt: str) -> Order: ...

    def confirm(self, order_id: str) -> bool:
        """True when the order is paid. Raises ``PaymentsNotLive`` when it cannot be."""
        ...


class RazorpayStub:
    """Stands in for Razorpay. Orders are local ids; no network call, no money."""

    name = "razorpay_stub"
    live = False

    def __init__(self, *, grants: bool) -> None:
        self.grants = grants

    def create_order(self, *, plan: Plan, receipt: str) -> Order:
        if plan.price_inr <= 0:
            raise ValueError("The free plan needs no payment.")
        del receipt  # the live adapter sends it to Razorpay; the stub has nowhere to send it
        return Order(
            provider=self.name,
            order_id=f"order_stub_{secrets.token_hex(8)}",
            plan=plan.name,
            amount_paise=plan.price_inr * 100,
            live=False,
        )

    def confirm(self, order_id: str) -> bool:
        if not order_id.startswith("order_stub_"):
            return False
        if not self.grants:
            raise PaymentsNotLive("Payments are not live yet. No money was charged.")
        return True
