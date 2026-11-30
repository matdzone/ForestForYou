import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException

from app.schemas_payments import PaymentIntentRequest
from app.services import payment_service


class PaymentServiceTests(unittest.TestCase):
    def test_create_payment_intent_delegates_to_stripe(self):
        intent = SimpleNamespace(client_secret="secret", id="pi_123")

        with patch.object(
            payment_service.stripe.PaymentIntent, "create", return_value=intent
        ) as mocked_create:
            result = payment_service.create_payment_intent(PaymentIntentRequest(amount=1000))

        mocked_create.assert_called_once_with(
            amount=1000, currency="eur", payment_method_types=["card"]
        )
        self.assertEqual(result, {"clientSecret": "secret", "paymentIntentId": "pi_123"})

    def test_get_payment_status_delegates_to_stripe(self):
        intent = SimpleNamespace(status="succeeded", amount=1000, currency="eur")

        with patch.object(payment_service.stripe.PaymentIntent, "retrieve", return_value=intent):
            self.assertEqual(
                payment_service.get_payment_status("pi_123"),
                {"status": "succeeded", "amount": 1000, "currency": "eur"},
            )

    def test_stripe_errors_are_http_400(self):
        with patch.object(
            payment_service.stripe.PaymentIntent, "create", side_effect=RuntimeError("down")
        ):
            with self.assertRaises(HTTPException) as ctx:
                payment_service.create_payment_intent(PaymentIntentRequest(amount=1000))
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(ctx.exception.detail, "Mokėjimo inicijuoti nepavyko.")

        with patch.object(
            payment_service.stripe.PaymentIntent, "retrieve", side_effect=RuntimeError("down")
        ):
            with self.assertRaises(HTTPException) as ctx:
                payment_service.get_payment_status("pi_123")
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(ctx.exception.detail, "Mokėjimo būsenos patikrinti nepavyko.")


if __name__ == "__main__":
    unittest.main()
