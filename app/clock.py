from datetime import datetime, timedelta, timezone

INDIA = timezone(timedelta(hours=5, minutes=30))


def now() -> datetime:
    """The current time in India, without a time zone, like our event times."""
    return datetime.now(INDIA).replace(tzinfo=None)