from decimal import Decimal

import pandas as pd
from sqlalchemy import and_, asc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.indicators.atr import compute_atr
from app.indicators.ema import compute_ema
from app.indicators.macd import compute_macd
from app.indicators.rsi import compute_rsi
from app.indicators.volume import compute_volume_sma
from app.models import OHLCVCandle, TechnicalIndicatorSnapshot


def _to_decimal(val: object) -> Decimal | None:
    if val is None or pd.isna(val):
        return None
    return Decimal(f"{float(val):.4f}")


def compute_indicator_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Compute EMA20, EMA50, RSI14, MACD(12,26,9), ATR14, Volume SMA20 on OHLCV frame."""
    out = df.copy()
    out["ema_20"] = compute_ema(out["close"], 20)
    out["ema_50"] = compute_ema(out["close"], 50)
    out["rsi_14"] = compute_rsi(out["close"], 14)
    macd_line, macd_signal, macd_hist = compute_macd(out["close"], 12, 26, 9)
    out["macd"] = macd_line
    out["macd_signal"] = macd_signal
    out["macd_hist"] = macd_hist
    out["atr_14"] = compute_atr(out["high"], out["low"], out["close"], 14)
    out["volume_sma_20"] = compute_volume_sma(out["volume"], 20)
    return out


async def recalculate_indicators_for_instrument(
    session: AsyncSession,
    instrument_id: int,
    timeframe: str,
) -> int:
    """Recompute and persist technical indicator snapshots for an instrument/timeframe."""
    stmt = (
        select(OHLCVCandle)
        .where(
            and_(
                OHLCVCandle.instrument_id == instrument_id,
                OHLCVCandle.timeframe == timeframe,
            )
        )
        .order_by(asc(OHLCVCandle.candle_time))
    )
    candles = list((await session.execute(stmt)).scalars().all())
    if not candles:
        return 0

    df = pd.DataFrame(
        [
            {
                "candle_time": c.candle_time,
                "open": float(c.open),
                "high": float(c.high),
                "low": float(c.low),
                "close": float(c.close),
                "volume": int(c.volume),
            }
            for c in candles
        ]
    )
    ind_df = compute_indicator_dataframe(df)

    existing_stmt = select(TechnicalIndicatorSnapshot).where(
        and_(
            TechnicalIndicatorSnapshot.instrument_id == instrument_id,
            TechnicalIndicatorSnapshot.timeframe == timeframe,
        )
    )
    existing_map = {
        snap.candle_time: snap for snap in (await session.execute(existing_stmt)).scalars().all()
    }

    updated = 0
    for row in ind_df.itertuples(index=False):
        ct = row.candle_time
        snap = existing_map.get(ct)
        if snap is None:
            snap = TechnicalIndicatorSnapshot(
                instrument_id=instrument_id,
                timeframe=timeframe,
                candle_time=ct,
            )
            session.add(snap)
        snap.ema_20 = _to_decimal(row.ema_20)
        snap.ema_50 = _to_decimal(row.ema_50)
        snap.rsi_14 = _to_decimal(row.rsi_14)
        snap.macd = _to_decimal(row.macd)
        snap.macd_signal = _to_decimal(row.macd_signal)
        snap.macd_hist = _to_decimal(row.macd_hist)
        snap.atr_14 = _to_decimal(row.atr_14)
        snap.volume_sma_20 = _to_decimal(row.volume_sma_20)
        updated += 1

    await session.commit()
    return updated
