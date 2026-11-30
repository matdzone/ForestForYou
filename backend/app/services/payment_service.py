import stripe
from fastapi import HTTPException, status

from app.config import STRIPE_SECRET_KEY
from app.schemas_payments import PaymentIntentRequest

stripe.api_key = STRIPE_SECRET_KEY


def create_payment_intent(payment: PaymentIntentRequest) -> dict:
    try:
        intent = stripe.PaymentIntent.create(
            amount=payment.amount,
            currency=payment.currency,
            payment_method_types=["card"],
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mokėjimo inicijuoti nepavyko.",
        ) from exc

    return {
        "clientSecret": intent.client_secret,
        "paymentIntentId": intent.id,
    }


def get_payment_status(payment_intent_id: str) -> dict:
    try:
        intent = stripe.PaymentIntent.retrieve(payment_intent_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mokėjimo būsenos patikrinti nepavyko.",
        ) from exc

    return {
        "status": intent.status,
        "amount": intent.amount,
        "currency": intent.currency,
    }
