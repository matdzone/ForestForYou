from datetime import UTC, datetime


def utc_now() -> datetime:
    """Current UTC time without tzinfo, matching the TIMESTAMP columns in the database."""
    return datetime.now(UTC).replace(tzinfo=None)
