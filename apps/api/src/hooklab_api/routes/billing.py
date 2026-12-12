"""Plan, usage meter in rupees, and checkout through the Razorpay stub (no money moves)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, insert, select, update

from hooklab_api.limits import enforce
from hooklab_api.schemas import (
    CheckoutIn,
    ConfirmIn,
    MeterOut,
    OrderOut,
    PlanOut,
    PreviewOut,
    UsageOut,
)
from hooklab_api.security import PrincipalDep
from hooklab_api.state import Db, DbDep
from hooklab_core.billing import quota
from hooklab_core.billing.plans import PLANS, Plan, get_plan
from hooklab_core.billing.provider import PaymentProvider, PaymentsNotLive, RazorpayStub
from hooklab_core.billing.usage import usage
from hooklab_core.db.tables import billing_orders

router = APIRouter(tags=["billing"])

_STUB_NOTE = "Payments are not live yet. This is a test checkout: no money is charged."


def _plan_out(plan: Plan) -> PlanOut:
    return PlanOut(
        name=plan.name,
        label=plan.label,
        price_inr=plan.price_inr,
        analyses_per_month=plan.analyses_per_month,
        surgeon_runs_per_month=plan.surgeon_runs_per_month,
    )


def provider(db: Db) -> PaymentProvider:
    # TODO(blocked: Razorpay keys and Nikhil's go-ahead): the live Razorpay adapter.
    return RazorpayStub(grants=db.settings.billing_stub_grants)


@router.get("/v1/usage")
async def get_usage(principal: PrincipalDep, db: DbDep) -> UsageOut:
    got = await run_in_threadpool(
        lambda: usage(
            db.engine,
            principal.workspace_id,
            llm_cap_inr=db.settings.workspace_monthly_budget_inr,
            run_cap_inr=db.settings.agent_run_budget_inr,
        )
    )
    pay = provider(db)
    return UsageOut(
        plan=_plan_out(got.plan),
        period_start=got.period_start,
        period_end=got.period_end,
        meters=[MeterOut(metric=m.metric, used=m.used, limit=m.limit) for m in got.meters],
        llm_spent_inr=got.llm_spent_inr,
        llm_cap_inr=got.llm_cap_inr,
        llm_by_task=got.llm_by_task,
        analysis_api_inr=0.0,
        previews=[
            PreviewOut(kind=p.kind, median_inr=p.median_inr, runs=p.runs, cap_inr=p.cap_inr)
            for p in got.previews
        ],
        plans=[_plan_out(p) for p in PLANS.values()],
        payments_live=pay.live,
        stub_grants=db.settings.billing_stub_grants,
    )


@router.post("/v1/billing/checkout", status_code=status.HTTP_201_CREATED)
async def checkout(body: CheckoutIn, principal: PrincipalDep, db: DbDep) -> OrderOut:
    await enforce(db, "account", str(principal.workspace_id))
    pay = provider(db)
    order = pay.create_order(plan=get_plan(body.plan), receipt=str(principal.workspace_id))

    def save() -> None:
        with db.engine.begin() as conn:
            conn.execute(
                insert(billing_orders).values(
                    workspace_id=principal.workspace_id,
                    provider=order.provider,
                    provider_order_id=order.order_id,
                    plan=order.plan,
                    amount_paise=order.amount_paise,
                )
            )

    await run_in_threadpool(save)
    return OrderOut(
        provider=order.provider,
        order_id=order.order_id,
        plan=order.plan,
        amount_inr=order.amount_paise / 100,
        live=order.live,
        message=_STUB_NOTE if not order.live else "",
    )


@router.post("/v1/billing/confirm")
async def confirm(body: ConfirmIn, principal: PrincipalDep, db: DbDep) -> UsageOut:
    """Switch the plan once the provider says the order is paid. The stub says so only when
    ``HOOKLAB_BILLING_STUB_GRANTS`` is on; otherwise 503 and nothing changes."""

    def find() -> str | None:
        with db.engine.connect() as conn:
            row = conn.execute(
                select(billing_orders.c.plan).where(
                    billing_orders.c.provider_order_id == body.order_id,
                    billing_orders.c.workspace_id == principal.workspace_id,
                    billing_orders.c.status == "created",
                )
            ).one_or_none()
        return None if row is None else str(row[0])

    plan = await run_in_threadpool(find)
    if plan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such open order.")
    try:
        paid = provider(db).confirm(body.order_id)
    except PaymentsNotLive as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    if not paid:
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, "The payment did not go through.")

    def apply() -> None:
        with db.engine.begin() as conn:
            conn.execute(
                update(billing_orders)
                .where(billing_orders.c.provider_order_id == body.order_id)
                .values(status="paid", paid_at=func.now())
            )
        quota.set_plan(db.engine, principal.workspace_id, plan)

    await run_in_threadpool(apply)
    return await get_usage(principal, db)
