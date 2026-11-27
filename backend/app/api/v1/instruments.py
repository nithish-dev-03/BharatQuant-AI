from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.exceptions import NotFoundError
from app.repositories.market_repo import get_instrument_by_symbol, list_instruments
from app.schemas.market import InstrumentListOut, InstrumentOut

router = APIRouter(prefix="/instruments", tags=["instruments"])


@router.get("", response_model=InstrumentListOut)
async def get_instruments(
    search: str | None = Query(default=None),
    exchange: str | None = Query(default=None),
    instrument_type: str | None = Query(default=None),
    active_only: bool = Query(default=True),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
) -> InstrumentListOut:
    items, total = await list_instruments(
        session=session,
        search=search,
        exchange=exchange,
        instrument_type=instrument_type,
        active_only=active_only,
        limit=limit,
        offset=offset,
    )
    return InstrumentListOut(
        items=[InstrumentOut.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{symbol}", response_model=InstrumentOut)
async def get_instrument(
    symbol: str,
    exchange: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
) -> InstrumentOut:
    inst = await get_instrument_by_symbol(session, symbol=symbol, exchange=exchange)
    if inst is None:
        raise NotFoundError(f"Instrument '{symbol}' not found.")
    return InstrumentOut.model_validate(inst)
