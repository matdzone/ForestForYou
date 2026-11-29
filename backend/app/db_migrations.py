"""Idempotent upgrades for databases that were created by older versions of the application."""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection, Engine

# Columns that may be missing in an older "users" table.
USER_COLUMN_DEFINITIONS = {
    "first_name": "VARCHAR",
    "last_name": "VARCHAR",
    "is_active": "BOOLEAN DEFAULT TRUE",
    "email_verified": "BOOLEAN DEFAULT FALSE",
    "verification_token": "VARCHAR",
    "verification_token_expires": "TIMESTAMP",
    "reset_token": "VARCHAR",
    "reset_token_expires": "TIMESTAMP",
    "created_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
}


def ensure_user_columns(engine: Engine) -> None:
    inspector = inspect(engine)
    if not inspector.has_table("users"):
        return

    existing_columns = {column["name"] for column in inspector.get_columns("users")}

    with engine.begin() as connection:
        add_missing_user_columns(connection, existing_columns)
        if "full_name" in existing_columns:
            split_full_name(connection)


def add_missing_user_columns(connection: Connection, existing_columns: set[str]) -> None:
    for name, definition in USER_COLUMN_DEFINITIONS.items():
        if name not in existing_columns:
            connection.execute(text(f"ALTER TABLE users ADD COLUMN {name} {definition}"))


def split_full_name(connection: Connection) -> None:
    """Move the legacy full_name value to first_name and last_name without overwriting them."""
    connection.execute(
        text(
            """
            UPDATE users
            SET first_name = COALESCE(
                    NULLIF(first_name, ''),
                    NULLIF(split_part(full_name, ' ', 1), '')
                ),
                last_name = COALESCE(
                    NULLIF(last_name, ''),
                    NULLIF(
                        trim(substring(
                            full_name FROM char_length(split_part(full_name, ' ', 1)) + 1
                        )),
                        ''
                    )
                )
            """
        )
    )
    connection.execute(text("ALTER TABLE users DROP COLUMN full_name"))
