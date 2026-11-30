import sys
import unittest
from types import ModuleType
from unittest.mock import patch

from sqlalchemy import create_engine, inspect, text

import app as app_package
from app import config, database, db_migrations


class DatabaseUrlTests(unittest.TestCase):
    def test_environment_has_priority(self):
        with patch.object(config, "DATABASE_URL", "postgresql://env"):
            self.assertEqual(database.resolve_database_url(), "postgresql://env")

    def test_db_config_is_the_fallback(self):
        module = ModuleType("app.db_config")
        module.DATABASE_URL = "postgresql://local"

        with (
            patch.object(config, "DATABASE_URL", None),
            patch.dict(sys.modules, {"app.db_config": module}),
            patch.object(app_package, "db_config", module, create=True),
        ):
            self.assertEqual(database.resolve_database_url(), "postgresql://local")

    def test_missing_configuration_is_reported(self):
        with (
            patch.object(config, "DATABASE_URL", None),
            patch.dict(sys.modules, {"app.db_config": None}),
        ):
            with self.assertRaises(RuntimeError):
                database.resolve_database_url()


class UserColumnMigrationTests(unittest.TestCase):
    def test_missing_columns_are_added_once(self):
        engine = create_engine("sqlite://")
        with engine.begin() as connection:
            connection.execute(
                text("CREATE TABLE users (id INTEGER PRIMARY KEY, username VARCHAR)")
            )

        # SQLite cannot add a column with a non-constant default.
        definitions = {
            name: definition.replace(" DEFAULT CURRENT_TIMESTAMP", "")
            for name, definition in db_migrations.USER_COLUMN_DEFINITIONS.items()
        }
        with patch.object(db_migrations, "USER_COLUMN_DEFINITIONS", definitions):
            db_migrations.ensure_user_columns(engine)
            db_migrations.ensure_user_columns(engine)

        columns = {column["name"] for column in inspect(engine).get_columns("users")}
        self.assertEqual(columns, {"id", "username", *definitions})

    def test_missing_table_is_ignored(self):
        db_migrations.ensure_user_columns(create_engine("sqlite://"))


if __name__ == "__main__":
    unittest.main()
