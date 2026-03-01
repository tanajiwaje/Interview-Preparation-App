from datetime import datetime


def now_ist_naive() -> datetime:
    """Return current system local time as naive datetime (expected IST on your system)."""
    return datetime.now().replace(tzinfo=None)
