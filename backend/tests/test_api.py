import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import routes
from app.database import get_db
from app.main import app
from app.models import Base

USER = {
    "first_name": "Ieva",
    "last_name": "Kazlaitė",
    "email": "ieva@example.com",
    "password": "Secret1!",
}


class ApiTests(unittest.TestCase):
    """HTTP contract of the application: URLs, authentication and response bodies."""

    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        session_factory = sessionmaker(bind=self.engine)

        def override_get_db():
            with session_factory() as db:
                yield db

        app.dependency_overrides[get_db] = override_get_db
        # Without the context manager the lifespan (and the real database) is not started.
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()

    def login(self):
        self.client.post("/register", json=USER)
        response = self.client.post(
            "/login", json={"username": USER["email"], "password": USER["password"]}
        )
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def test_public_urls_are_unchanged(self):
        self.assertEqual(
            set(app.openapi()["paths"]),
            {
                "/register",
                "/login",
                "/refresh-token",
                "/forgot-password",
                "/reset-password",
                "/protected",
                "/health",
                "/status",
                "/metadata",
                "/analyze",
                "/grid",
                "/stats",
                "/distribution",
                "/counties",
                "/api/create-payment-intent",
                "/api/payment-status/{payment_intent_id}",
                "/api/record-purchase",
                "/api/cancel-active-plan",
                "/api/user-plans",
                "/api/has-active-plan",
            },
        )

    def test_protected_endpoints_require_a_valid_token(self):
        for method, url in (
            ("GET", "/protected"),
            ("POST", "/refresh-token"),
            ("GET", "/api/user-plans"),
            ("GET", "/api/has-active-plan"),
            ("POST", "/api/cancel-active-plan"),
            ("POST", "/api/record-purchase"),
        ):
            with self.subTest(url=url):
                body = {"plan_id": "county_day", "transaction_id": "tx"}
                self.assertEqual(self.client.request(method, url, json=body).status_code, 401)
                response = self.client.request(
                    method, url, json=body, headers={"Authorization": "Bearer invalid"}
                )
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json()["detail"], "Neteisingas prisijungimo tokenas.")

    def test_registration_login_and_refresh(self):
        headers = self.login()

        duplicate = self.client.post("/register", json=USER)
        self.assertEqual(duplicate.status_code, 400)

        refreshed = self.client.post("/refresh-token", headers=headers)
        self.assertEqual(refreshed.status_code, 200)
        self.assertEqual(refreshed.json()["user"]["name"], "Ieva Kazlaitė")

        self.assertEqual(
            self.client.get("/protected", headers=headers).json(),
            {"message": "Hello Ieva Kazlaitė, you are authenticated!"},
        )

    def test_plan_lifecycle(self):
        headers = self.login()

        def buy(plan_id):
            return self.client.post(
                "/api/record-purchase",
                json={"plan_id": plan_id, "transaction_id": "tx"},
                headers=headers,
            )

        self.assertEqual(
            self.client.get("/api/user-plans", headers=headers).json(),
            {"purchased_plans": [], "active_plan": None},
        )
        self.assertEqual(buy("unknown").status_code, 400)
        self.assertEqual(buy("county_day").json(), {"success": True})
        self.assertEqual(buy("lithuania_day").status_code, 409)
        self.assertEqual(
            self.client.get("/api/user-plans", headers=headers).json(),
            {"purchased_plans": ["county_day"], "active_plan": "county_day"},
        )
        self.assertEqual(
            self.client.get("/api/has-active-plan", headers=headers).json(),
            {"has_active_plan": True},
        )
        self.assertEqual(
            self.client.post("/api/cancel-active-plan", headers=headers).json(),
            {"success": True},
        )
        self.assertEqual(
            self.client.get("/api/has-active-plan", headers=headers).json(),
            {"has_active_plan": False},
        )

    def test_service_errors_become_http_errors(self):
        with patch.object(routes, "query_grid", side_effect=ValueError("bad bbox")):
            response = self.client.get("/grid")
        self.assertEqual((response.status_code, response.json()), (400, {"detail": "bad bbox"}))

        with patch.object(routes, "process_analysis", side_effect=RuntimeError("no data")):
            with self.assertLogs("app.api.errors", level="WARNING"):
                response = self.client.post("/analyze")
        self.assertEqual((response.status_code, response.json()), (500, {"detail": "no data"}))

        self.assertEqual(self.client.get("/grid?layer=unknown").status_code, 422)


if __name__ == "__main__":
    unittest.main()
