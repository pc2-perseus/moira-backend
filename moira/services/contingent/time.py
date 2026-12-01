from datetime import UTC, datetime


def as_utc(value: datetime) -> datetime:
    """The columns store timezone aware UTC; a naive value is taken as UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def utc_now() -> datetime:
    return datetime.now(UTC)
