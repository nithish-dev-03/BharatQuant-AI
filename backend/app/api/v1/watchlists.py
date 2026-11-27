from fastapi import APIRouter, Depends, status
from sqlalchemy import and_, asc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.exceptions import ConflictError, NotFoundError
from app.core.security import verify_owner_access
from app.models import Watchlist, WatchlistItem
from app.repositories.market_repo import (
    get_instrument_by_symbol,
    get_or_create_default_watchlist,
    get_watchlist_items,
)
from app.schemas.market import (
    WatchlistCreateIn,
    WatchlistItemCreateIn,
    WatchlistItemOut,
    WatchlistOut,
)

router = APIRouter(prefix="/watchlists", tags=["watchlists"])


@router.get("", response_model=list[WatchlistOut])
async def list_watchlists(session: AsyncSession = Depends(get_db_session)) -> list[WatchlistOut]:
    await get_or_create_default_watchlist(session)
    wls = list(
        (await session.execute(select(Watchlist).order_by(asc(Watchlist.id)))).scalars().all()
    )
    result: list[WatchlistOut] = []
    for wl in wls:
        items = await get_watchlist_items(session, wl.id)
        result.append(
            WatchlistOut(
                id=wl.id,
                name=wl.name,
                description=wl.description,
                items=[WatchlistItemOut(**item) for item in items],
            )
        )
    return result


@router.post("", response_model=WatchlistOut, status_code=status.HTTP_201_CREATED)
async def create_watchlist(
    payload: WatchlistCreateIn,
    _auth: None = Depends(verify_owner_access),
    session: AsyncSession = Depends(get_db_session),
) -> WatchlistOut:
    existing = (
        await session.execute(select(Watchlist).where(Watchlist.name == payload.name.strip()))
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(f"Watchlist '{payload.name}' already exists.")
    wl = Watchlist(name=payload.name.strip(), description=payload.description)
    session.add(wl)
    await session.commit()
    await session.refresh(wl)
    return WatchlistOut(id=wl.id, name=wl.name, description=wl.description, items=[])


@router.post("/items", response_model=WatchlistItemOut, status_code=status.HTTP_201_CREATED)
async def add_watchlist_item(
    payload: WatchlistItemCreateIn,
    _auth: None = Depends(verify_owner_access),
    session: AsyncSession = Depends(get_db_session),
) -> WatchlistItemOut:
    wl = (
        await session.get(Watchlist, payload.watchlist_id)
        if payload.watchlist_id
        else await get_or_create_default_watchlist(session)
    )
    if wl is None:
        raise NotFoundError("Watchlist not found.")

    inst = await get_instrument_by_symbol(session, payload.symbol)
    if inst is None:
        raise NotFoundError(f"Instrument '{payload.symbol}' not found.")

    existing = (
        await session.execute(
            select(WatchlistItem).where(
                and_(
                    WatchlistItem.watchlist_id == wl.id,
                    WatchlistItem.instrument_id == inst.id,
                )
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(f"{inst.symbol} is already in watchlist '{wl.name}'.")

    item = WatchlistItem(watchlist_id=wl.id, instrument_id=inst.id)
    session.add(item)
    await session.commit()
    await session.refresh(item)

    items = await get_watchlist_items(session, wl.id)
    matched = next((entry for entry in items if entry["item_id"] == item.id), None)
    assert matched is not None
    return WatchlistItemOut(**matched)


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_watchlist_item(
    item_id: int,
    _auth: None = Depends(verify_owner_access),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    item = await session.get(WatchlistItem, item_id)
    if item is None:
        raise NotFoundError(f"Watchlist item {item_id} not found.")
    await session.delete(item)
    await session.commit()
