from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.market_data.base import NormalizedCandle
from app.market_data.calendar import generate_session_timestamps, to_utc


@dataclass(frozen=True)
class ValidationSummary:
    valid_candles: list[NormalizedCandle]
    rejected_count: int
    rejection_reasons: list[str]


def validate_candles(candles: list[NormalizedCandle]) -> ValidationSummary:
    """Validate OHLCV integrity and normalize timestamps to UTC."""
    valid: list[NormalizedCandle] = []
    reasons: list[str] = []
    seen_keys: set[tuple[str, str, datetime, str]] = set()

    for idx, c in enumerate(candles):
        if c.timeframe not in {"1d", "15m"}:
            reasons.append(f"Row {idx}: unsupported timeframe {c.timeframe}")
            continue
        if (
            c.open <= Decimal("0")
            or c.high <= Decimal("0")
            or c.low <= Decimal("0")
            or c.close <= Decimal("0")
        ):
            reasons.append(f"Row {idx}: non-positive OHLC price")
            continue
        if c.high < max(c.open, c.close):
            reasons.append(f"Row {idx}: high < max(open, close)")
            continue
        if c.low > min(c.open, c.close):
            reasons.append(f"Row {idx}: low > min(open, close)")
            continue
        if c.high < c.low:
            reasons.append(f"Row {idx}: high < low")
            continue
        if c.volume < 0:
            reasons.append(f"Row {idx}: negative volume")
            continue

        utc_time = to_utc(c.candle_time)
        key = (c.symbol, c.timeframe, utc_time, c.provider)
        if key in seen_keys:
            continue
        seen_keys.add(key)

        valid.append(
            c.model_copy(
                update={
                    "candle_time": utc_time,
                    "received_at": to_utc(c.received_at),
                }
            )
        )

    return ValidationSummary(
        valid_candles=valid,
        rejected_count=len(reasons),
        rejection_reasons=reasons,
    )


def detect_missing_candles(
    candles: list[NormalizedCandle],
    timeframe: str,
    start_utc: datetime,
    end_utc: datetime,
) -> list[datetime]:
    """Identify missing market-session timestamps without flagging holidays/weekends."""
    expected = generate_session_timestamps(start_utc, end_utc, timeframe)
    present = {to_utc(c.candle_time) for c in candles}
    return [ts for ts in expected if ts not in present]
