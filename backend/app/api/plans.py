from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..schemas_payments import PurchaseRequest
from ..services import plan_service
from .dependencies import get_current_user

router = APIRouter(prefix="/api")


@router.post("/record-purchase")
def record_purchase(
    purchase: PurchaseRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return plan_service.record_purchase(db, current_user, purchase)


@router.post("/cancel-active-plan")
def cancel_active_plan(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return plan_service.cancel_active_plans(db, current_user)


@router.get("/user-plans")
def get_user_plans(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    plan_ids = [plan.plan_id for plan in plan_service.get_active_plans(db, current_user)]
    return {"purchased_plans": plan_ids, "active_plan": plan_ids[0] if plan_ids else None}


@router.get("/has-active-plan")
def has_active_plan(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return {"has_active_plan": bool(plan_service.get_active_plans(db, current_user))}
