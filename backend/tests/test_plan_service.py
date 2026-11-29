import unittest
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Base, PurchasedPlan, User
from app.schemas_payments import PurchaseRequest
from app.services import plan_service
from app.utils.time import utc_now


class PlanServiceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.user = User(username="a@example.com", email="a@example.com", hashed_password="x")
        self.db.add(self.user)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def add_plan(self, plan_id, expires_in, is_active=True):
        plan = PurchasedPlan(
            user_id=self.user.id,
            plan_id=plan_id,
            transaction_id="old",
            expires_at=None if expires_in is None else utc_now() + expires_in,
            is_active=is_active,
        )
        self.db.add(plan)
        self.db.commit()
        return plan

    def buy(self, plan_id):
        return plan_service.record_purchase(
            self.db,
            self.user,
            PurchaseRequest(plan_id=plan_id, transaction_id="tx"),
        )

    def test_active_plans_exclude_and_deactivate_expired_ones(self):
        expired = self.add_plan("county_day", timedelta(hours=-1))
        active = self.add_plan("lithuania_day", timedelta(hours=1))
        unlimited = self.add_plan("lithuania_month", None)
        self.add_plan("county_day", timedelta(hours=1), is_active=False)

        plans = plan_service.get_active_plans(self.db, self.user)

        self.assertEqual(plans, [active, unlimited])
        self.assertFalse(expired.is_active)

    def test_active_plans_belong_to_the_user(self):
        self.add_plan("county_day", timedelta(hours=1))
        stranger = User(username="b@example.com", email="b@example.com", hashed_password="x")
        self.db.add(stranger)
        self.db.commit()

        self.assertEqual(plan_service.get_active_plans(self.db, stranger), [])

    def test_purchase_sets_the_duration_of_the_plan(self):
        for plan_id, duration in plan_service.PLAN_DURATIONS.items():
            with self.subTest(plan_id=plan_id):
                self.assertEqual(self.buy(plan_id), {"success": True})
                plan = plan_service.get_active_plans(self.db, self.user)[0]
                self.assertEqual(plan.plan_id, plan_id)
                self.assertEqual(plan.transaction_id, "tx")
                self.assertEqual(plan.expires_at - plan.purchased_at, duration)
                plan_service.cancel_active_plans(self.db, self.user)

    def test_purchase_rejects_a_different_active_plan(self):
        active = self.add_plan("county_day", timedelta(hours=1))

        with self.assertRaises(HTTPException) as ctx:
            self.buy("lithuania_day")

        self.assertEqual(ctx.exception.status_code, 409)
        self.assertTrue(active.is_active)
        self.assertEqual(self.db.query(PurchasedPlan).count(), 1)

    def test_purchase_is_not_blocked_by_a_different_expired_plan(self):
        expired = self.add_plan("county_day", timedelta(hours=-1))

        self.assertEqual(self.buy("lithuania_day"), {"success": True})

        self.assertFalse(expired.is_active)

    def test_purchase_rejects_an_unknown_plan(self):
        with self.assertRaises(HTTPException) as ctx:
            self.buy("unknown")

        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(self.db.query(PurchasedPlan).count(), 0)

    def test_purchase_reactivates_an_existing_plan(self):
        plan = self.add_plan("county_day", timedelta(hours=-1), is_active=False)

        self.assertEqual(self.buy("county_day"), {"success": True})

        self.assertTrue(plan.is_active)
        self.assertEqual(plan.transaction_id, "tx")
        self.assertGreater(plan.expires_at, utc_now())
        self.assertEqual(self.db.query(PurchasedPlan).count(), 1)

    def test_cancel_deactivates_every_active_plan(self):
        first = self.add_plan("county_day", timedelta(hours=1))
        second = self.add_plan("lithuania_day", timedelta(hours=1))

        self.assertEqual(plan_service.cancel_active_plans(self.db, self.user), {"success": True})

        self.assertFalse(first.is_active)
        self.assertFalse(second.is_active)

    def test_periodic_cleanup_deactivates_only_expired_plans(self):
        expired = self.add_plan("county_day", timedelta(hours=-1))
        active = self.add_plan("lithuania_day", timedelta(hours=1))
        unlimited = self.add_plan("lithuania_month", None)

        plan_service.deactivate_expired_plans(self.db)

        self.assertFalse(expired.is_active)
        self.assertTrue(active.is_active)
        self.assertTrue(unlimited.is_active)


if __name__ == "__main__":
    unittest.main()
