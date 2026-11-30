import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException

from app.api import dependencies, routes


class RoutesLogicTests(unittest.TestCase):
    def test_get_current_user_uses_token_credentials(self):
        token = SimpleNamespace(credentials="jwt")
        db = object()

        with patch.object(
            dependencies, "get_current_user_from_token", return_value="user"
        ) as mocked_get:
            self.assertEqual(dependencies.get_current_user(token, db), "user")

        mocked_get.assert_called_once_with(db, "jwt")

    def test_auth_endpoints_delegate_to_services(self):
        with patch.object(routes, "register_user", return_value={"ok": True}) as mocked_register:
            self.assertEqual(routes.register("request", "db"), {"ok": True})
        mocked_register.assert_called_once_with("db", "request")

        with patch.object(routes, "login_user", return_value={"token": "x"}) as mocked_login:
            self.assertEqual(routes.login("request", "db"), {"token": "x"})
        mocked_login.assert_called_once_with("db", "request")

        with patch.object(
            routes, "create_password_reset_token", return_value="sent"
        ) as mocked_forgot:
            self.assertEqual(routes.forgot_password("request", "db"), "sent")
        mocked_forgot.assert_called_once_with("db", "request")

        with patch.object(
            routes, "reset_user_password", return_value={"message": "ok"}
        ) as mocked_reset:
            self.assertEqual(routes.reset_password("request", "db"), {"message": "ok"})
        mocked_reset.assert_called_once_with("db", "request")

    def test_simple_public_endpoints(self):
        user = SimpleNamespace(first_name="Matas", last_name="Jonaitis")

        self.assertEqual(
            routes.protected_route(user),
            {"message": "Hello Matas Jonaitis, you are authenticated!"},
        )
        self.assertEqual(routes.health_check(), {"status": "healthy", "database": "postgresql"})

    def test_status_and_metadata_wrap_service_errors(self):
        with patch.object(routes, "read_status", return_value={"status": "done"}):
            self.assertEqual(routes.status("coarse"), {"status": "done"})

        with patch.object(routes, "get_metadata", side_effect=RuntimeError("bad")):
            with self.assertRaises(HTTPException) as ctx:
                routes.metadata("coarse")

        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(ctx.exception.detail, "bad")

    def test_analyze_leaves_default_sizes_to_process_analysis(self):
        with patch.object(routes, "process_analysis", return_value={"ok": True}) as mocked_process:
            result = routes.analyze(layer="detail")

        self.assertEqual(result, {"ok": True})
        self.assertEqual(mocked_process.call_args.kwargs["layer_name"], "detail")
        self.assertIsNone(mocked_process.call_args.kwargs["grid_size"])
        self.assertIsNone(mocked_process.call_args.kwargs["tile_size"])

    def test_grid_stats_distribution_and_counties_delegate(self):
        with patch.object(routes, "query_grid", return_value='{"features":[]}') as mocked_grid:
            response = routes.grid(layer="coarse", bbox="1,2,3,4", compact=True)
        self.assertEqual(response.body, b'{"features":[]}')
        self.assertEqual(response.media_type, "application/json")
        self.assertEqual(mocked_grid.call_args.kwargs["bbox"], "1,2,3,4")
        self.assertTrue(mocked_grid.call_args.kwargs["compact"])

        with patch.object(routes, "query_stats", return_value={"count": 1}) as mocked_stats:
            self.assertEqual(routes.stats(layer="coarse", county="A"), {"count": 1})
        self.assertEqual(mocked_stats.call_args.kwargs["county"], "A")

        with patch.object(routes, "query_distribution", return_value={"count": 2}):
            self.assertEqual(routes.distribution("detail"), {"count": 2})

        with patch.object(routes, "get_counties", return_value=["A"]):
            self.assertEqual(routes.counties(), {"items": ["A"]})

    def test_grid_wraps_service_error(self):
        with patch.object(routes, "query_grid", side_effect=ValueError("bad bbox")):
            with self.assertRaises(HTTPException) as ctx:
                routes.grid()

        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(ctx.exception.detail, "bad bbox")


if __name__ == "__main__":
    unittest.main()
