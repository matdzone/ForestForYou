from pydantic import BaseModel


class PaymentIntentRequest(BaseModel):
    amount: int
    currency: str = "eur"


class PurchaseRequest(BaseModel):
    plan_id: str
    transaction_id: str
