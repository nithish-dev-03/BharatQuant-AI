from datetime import UTC, datetime
from decimal import Decimal

from app.market_data.base import NormalizedCandle
from app.market_data.calendar import to_utc


def map_truedata_bars(
    records: list[dict],
    symbol: str,
    exchange: str,
    timeframe: str,
    delay_seconds: int = 900,
) -> list[NormalizedCandle]:
    """Map TrueData historical JSON bar payloads to NormalizedCandle.

    Supports common TrueData bar keys (`timestamp`/`time`/`date`, `open`/`o`, etc.).
    Verify exact field names against your active TrueData REST subscription response.
    """
    received_at = datetime.now(UTC)
    mapped: list[NormalizedCandle] = []

    for row in records:
        ts_raw = row.get("timestamp") or row.get("time") or row.get("date")
        if not ts_raw:
            continue
        ts_parsed = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
        candle_time = to_utc(ts_parsed)

        open_val = row.get("open", row.get("o"))
        high_val = row.get("high", row.get("h"))
        low_val = row.get("low", row.get("l"))
        close_val = row.get("close", row.get("c"))
        vol_val = row.get("volume", row.get("v", 0))
        if None in (open_val, high_val, low_val, close_val):
            continue

        mapped.append(
            NormalizedCandle(
                symbol=symbol,
                exchange=exchange,
                timeframe=timeframe,
                candle_time=candle_time,
                received_at=received_at,
                open=Decimal(str(open_val)),
                high=Decimal(str(high_val)),
                low=Decimal(str(low_val)),
                close=Decimal(str(close_val)),
                volume=max(0, int(vol_val or 0)),
                provider="truedata",
                is_complete=True,
                delay_seconds=delay_seconds,
            )
        )

    return mapped
