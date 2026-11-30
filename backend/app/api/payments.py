from fastapi import APIRouter

from ..schemas_payments import PaymentIntentRequest
from ..services import payment_service

router = APIRouter(prefix="/api")


@router.post("/create-payment-intent")
def create_payment_intent(payment: PaymentIntentRequest):
    return payment_service.create_payment_intent(payment)


@router.get("/payment-status/{payment_intent_id}")
def get_payment_status(payment_intent_id: str):
    return payment_service.get_payment_status(payment_intent_id)
