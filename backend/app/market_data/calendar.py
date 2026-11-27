from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
MARKET_OPEN_TIME = time(9, 15)
MARKET_CLOSE_TIME = time(15, 30)

# Official NSE/BSE equity market holidays (expandable via configuration/DB)
INDIAN_MARKET_HOLIDAYS: dict[date, str] = {
    date(2025, 1, 26): "Republic Day",
    date(2025, 2, 26): "Mahashivratri",
    date(2025, 3, 14): "Holi",
    date(2025, 3, 31): "Id-Ul-Fitr (Ramzan Id)",
    date(2025, 4, 10): "Shri Mahavir Jayanti",
    date(2025, 4, 14): "Dr. Baba Saheb Ambedkar Jayanti",
    date(2025, 4, 18): "Good Friday",
    date(2025, 5, 1): "Maharashtra Day",
    date(2025, 8, 15): "Independence Day",
    date(2025, 8, 27): "Ganesh Chaturthi",
    date(2025, 10, 2): "Mahatma Gandhi Jayanti",
    date(2025, 10, 21): "Diwali Laxmi Pujan",
    date(2025, 10, 22): "Diwali Balipratipada",
    date(2025, 11, 5): "Prakash Gurpurb Sri Guru Nanak Dev",
    date(2025, 12, 25): "Christmas",
    date(2026, 1, 26): "Republic Day",
    date(2026, 3, 3): "Holi",
    date(2026, 3, 20): "Id-Ul-Fitr (Ramzan Id)",
    date(2026, 3, 26): "Shri Ram Navami",
    date(2026, 3, 31): "Shri Mahavir Jayanti",
    date(2026, 4, 3): "Good Friday",
    date(2026, 4, 14): "Dr. Baba Saheb Ambedkar Jayanti",
    date(2026, 5, 1): "Maharashtra Day",
    date(2026, 5, 28): "Bakri Id",
    date(2026, 6, 26): "Muharram",
    date(2026, 9, 14): "Ganesh Chaturthi",
    date(2026, 10, 2): "Mahatma Gandhi Jayanti",
    date(2026, 10, 20): "Dussehra",
    date(2026, 11, 8): "Diwali Laxmi Pujan",
    date(2026, 11, 10): "Diwali Balipratipada",
    date(2026, 11, 24): "Gurunanak Jayanti",
    date(2026, 12, 25): "Christmas",
}


def to_ist(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC).astimezone(IST)
    return dt.astimezone(IST)


def to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=IST).astimezone(UTC)
    return dt.astimezone(UTC)


def is_trading_day(day: date) -> bool:
    """Return True if NSE/BSE equity cash market is open on `day`."""
    if day.weekday() >= 5:
        return False
    return day not in INDIAN_MARKET_HOLIDAYS


def get_holiday_name(day: date) -> str | None:
    return INDIAN_MARKET_HOLIDAYS.get(day)


def is_market_open(now_utc: datetime | None = None) -> tuple[bool, str]:
    """Check whether NSE/BSE normal equity session is currently active in IST."""
    ist_now = to_ist(now_utc or datetime.now(UTC))
    today = ist_now.date()
    if today.weekday() >= 5:
        return False, "Weekend Closure"
    if today in INDIAN_MARKET_HOLIDAYS:
        return False, f"Exchange Holiday ({INDIAN_MARKET_HOLIDAYS[today]})"
    current_t = ist_now.time()
    if current_t < MARKET_OPEN_TIME:
        return False, "Pre-Market / Before 09:15 IST"
    if current_t > MARKET_CLOSE_TIME:
        return False, "Post-Market / Closed after 15:30 IST"
    return True, "Regular Equity Session (09:15–15:30 IST)"


def next_market_open_ist(now_utc: datetime | None = None) -> datetime:
    """Compute the next regular market open timestamp in IST."""
    ist_now = to_ist(now_utc or datetime.now(UTC))
    candidate = ist_now.date()
    if is_trading_day(candidate) and ist_now.time() < MARKET_OPEN_TIME:
        return datetime.combine(candidate, MARKET_OPEN_TIME, tzinfo=IST)
    candidate += timedelta(days=1)
    while not is_trading_day(candidate):
        candidate += timedelta(days=1)
    return datetime.combine(candidate, MARKET_OPEN_TIME, tzinfo=IST)


def trading_days_between(start_date: date, end_date: date) -> list[date]:
    """Return all NSE/BSE trading dates in [start_date, end_date]."""
    days: list[date] = []
    cur = start_date
    while cur <= end_date:
        if is_trading_day(cur):
            days.append(cur)
        cur += timedelta(days=1)
    return days


def generate_session_timestamps(
    start_utc: datetime,
    end_utc: datetime,
    timeframe: str,
) -> list[datetime]:
    """Generate expected UTC candle timestamps aligned to NSE/BSE sessions."""
    start_ist = to_ist(start_utc)
    end_ist = to_ist(end_utc)
    days = trading_days_between(start_ist.date(), end_ist.date())
    result: list[datetime] = []

    if timeframe == "1d":
        for d in days:
            # Daily candle anchored at 15:30 IST market close, stored in UTC
            ts_utc = datetime.combine(d, MARKET_CLOSE_TIME, tzinfo=IST).astimezone(UTC)
            if start_utc <= ts_utc <= end_utc:
                result.append(ts_utc)
        return result

    if timeframe == "15m":
        for d in days:
            cur_ist = datetime.combine(d, MARKET_OPEN_TIME, tzinfo=IST)
            session_end_ist = datetime.combine(d, MARKET_CLOSE_TIME, tzinfo=IST)
            while cur_ist < session_end_ist:
                ts_utc = cur_ist.astimezone(UTC)
                if start_utc <= ts_utc <= end_utc:
                    result.append(ts_utc)
                cur_ist += timedelta(minutes=15)
        return result

    raise ValueError(f"Unsupported timeframe: {timeframe}")
