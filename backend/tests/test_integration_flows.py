import asyncio
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

from app import main
from app.database import Base, PurchasedPlan, User
from app.schemas_auth import (
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from app.services import auth_service


class IntegrationFlowTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        TestingSessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine,
        )
        Base.metadata.create_all(bind=self.engine)
        self.db = TestingSessionLocal()

    def tearDown(self):
        self.db.close()
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    def test_authentication_and_password_reset_flow_uses_real_database_state(self):
        register_response = auth_service.register_user(
            self.db,
            RegisterRequest(
                first_name="Matas",
                last_name="Jonaitis",
                email="matas@example.com",
                password="Secret1!",
            ),
        )

        self.assertEqual(register_response["user_id"], 1)
        stored_user = self.db.query(User).filter(User.email == "matas@example.com").first()
        self.assertIsNotNone(stored_user)
        self.assertNotEqual(stored_user.hashed_password, "Secret1!")

        login_response = auth_service.login_user(
            self.db,
            LoginRequest(username="matas@example.com", password="Secret1!"),
        )

        self.assertEqual(login_response["token_type"], "bearer")
        self.assertEqual(login_response["user"]["name"], "Matas Jonaitis")

        current_user = auth_service.get_current_user_from_token(
            self.db,
            login_response["access_token"],
        )
        self.assertEqual(current_user.email, "matas@example.com")

        with patch.object(auth_service, "send_password_reset_email") as mocked_send:
            reset_response = auth_service.create_password_reset_token(
                self.db,
                ForgotPasswordRequest(username="matas@example.com"),
            )

        self.assertEqual(reset_response.token, "email_sent")
        mocked_send.assert_called_once()

        self.db.refresh(stored_user)
        reset_token = stored_user.reset_token
        self.assertTrue(reset_token)
        self.assertGreater(stored_user.reset_token_expires, datetime.utcnow())

        reset_result = auth_service.reset_user_password(
            self.db,
            ResetPasswordRequest(token=reset_token, new_password="NewSecret1!"),
        )

        self.assertEqual(reset_result, {"message": "Slaptažodis pakeistas sėkmingai."})
        self.db.refresh(stored_user)
        self.assertIsNone(stored_user.reset_token)
        self.assertIsNone(stored_user.reset_token_expires)

        relogin_response = auth_service.login_user(
            self.db,
            LoginRequest(username="matas@example.com", password="NewSecret1!"),
        )
        self.assertIn("access_token", relogin_response)

    def test_plan_purchase_flow_prevents_conflicting_active_plans_and_expires_old_plans(self):
        auth_service.register_user(
            self.db,
            RegisterRequest(
                first_name="Ieva",
                last_name="Kazlaite",
                email="ieva@example.com",
                password="Secret1!",
            ),
        )
        user = self.db.query(User).filter(User.email == "ieva@example.com").first()

        first_purchase = main.PurchaseRequest(
            plan_id="lithuania_day",
            transaction_id="tx-first",
        )
        result = asyncio.run(main.record_purchase(first_purchase, db=self.db, current_user=user))

        self.assertEqual(result, {"success": True})
        purchases = self.db.query(PurchasedPlan).filter(PurchasedPlan.user_id == user.id).all()
        self.assertEqual(len(purchases), 1)
        self.assertEqual(purchases[0].plan_id, "lithuania_day")
        self.assertTrue(purchases[0].is_active)
        self.assertGreater(purchases[0].expires_at, datetime.now())

        conflicting_purchase = main.PurchaseRequest(
            plan_id="county_day",
            transaction_id="tx-second",
        )
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(main.record_purchase(conflicting_purchase, db=self.db, current_user=user))

        self.assertEqual(ctx.exception.status_code, 409)
        self.assertEqual(
            self.db.query(PurchasedPlan).filter(PurchasedPlan.user_id == user.id).count(),
            1,
        )

        self.assertEqual(
            asyncio.run(main.get_user_plans(db=self.db, current_user=user)),
            {"purchased_plans": ["lithuania_day"], "active_plan": "lithuania_day"},
        )
        self.assertEqual(
            asyncio.run(main.has_active_plan(db=self.db, current_user=user)),
            {"has_active_plan": True},
        )

        purchases[0].expires_at = datetime.now() - timedelta(hours=1)
        self.db.commit()

        self.assertEqual(
            asyncio.run(main.has_active_plan(db=self.db, current_user=user)),
            {"has_active_plan": False},
        )
        self.db.refresh(purchases[0])
        self.assertFalse(purchases[0].is_active)

        renewed_purchase = main.PurchaseRequest(
            plan_id="lithuania_day",
            transaction_id="tx-renewed",
        )
        self.assertEqual(
            asyncio.run(main.record_purchase(renewed_purchase, db=self.db, current_user=user)),
            {"success": True},
        )
        self.db.refresh(purchases[0])
        self.assertTrue(purchases[0].is_active)
        self.assertEqual(purchases[0].transaction_id, "tx-renewed")

        self.assertEqual(
            asyncio.run(main.cancel_active_plan(db=self.db, current_user=user)),
            {"success": True},
        )
        self.db.refresh(purchases[0])
        self.assertFalse(purchases[0].is_active)


if __name__ == "__main__":
    unittest.main()
