from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import PurchasedPlan, User
from app.schemas_payments import PurchaseRequest
from app.utils.time import utc_now

PLAN_DURATIONS = {
    "county_day": timedelta(hours=24),
    "lithuania_day": timedelta(hours=24),
    "lithuania_month": timedelta(days=30),
}


def is_expired(plan: PurchasedPlan, now: datetime) -> bool:
    return plan.expires_at is not None and plan.expires_at < now


def get_active_plans(db: Session, user: User) -> list[PurchasedPlan]:
    """Return the valid plans of the user and deactivate the ones that have already expired."""
    now = utc_now()
    plans = (
        db.query(PurchasedPlan)
        .filter(PurchasedPlan.user_id == user.id, PurchasedPlan.is_active.is_(True))
        .all()
    )

    expired_plans = [plan for plan in plans if is_expired(plan, now)]
    active_plans = [plan for plan in plans if not is_expired(plan, now)]

    if expired_plans:
        for plan in expired_plans:
            plan.is_active = False
        db.commit()

    return active_plans


def record_purchase(db: Session, user: User, purchase: PurchaseRequest) -> dict:
    duration = PLAN_DURATIONS.get(purchase.plan_id)
    if duration is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nežinomas planas.",
        )

    if any(plan.plan_id != purchase.plan_id for plan in get_active_plans(db, user)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Prieš įsigydami kitą planą, atšaukite dabartinį planą.",
        )

    plan = (
        db.query(PurchasedPlan)
        .filter(PurchasedPlan.user_id == user.id, PurchasedPlan.plan_id == purchase.plan_id)
        .first()
    )
    if plan is None:
        plan = PurchasedPlan(user_id=user.id, plan_id=purchase.plan_id)
        db.add(plan)

    now = utc_now()
    plan.is_active = True
    plan.transaction_id = purchase.transaction_id
    plan.purchased_at = now
    plan.expires_at = now + duration
    db.commit()

    return {"success": True}


def cancel_active_plans(db: Session, user: User) -> dict:
    for plan in get_active_plans(db, user):
        plan.is_active = False

    db.commit()
    return {"success": True}


def deactivate_expired_plans(db: Session) -> None:
    expired_plans = (
        db.query(PurchasedPlan)
        .filter(PurchasedPlan.expires_at < utc_now(), PurchasedPlan.is_active.is_(True))
        .all()
    )

    for plan in expired_plans:
        plan.is_active = False

    if expired_plans:
        db.commit()
