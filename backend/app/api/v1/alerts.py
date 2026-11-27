from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.exceptions import NotFoundError
from app.core.security import verify_owner_access
from app.models import Alert, AlertDelivery, Instrument, StrategyDefinition

router = APIRouter(prefix="/alerts", tags=["alerts"])


class AlertDeliveryOut(BaseModel):
    id: int
    channel: str
    provider: str
    provider_message_id: str | None
    delivery_status: str
    attempts: int
    last_attempt_at: datetime | None
    delivered_at: datetime | None
    error_message: str | None


class AlertOut(BaseModel):
    id: int
    symbol: str
    strategy_code: str
    alert_type: str
    message: str
    status: str
    created_at: datetime
    deliveries: list[AlertDeliveryOut]


class AlertPatchIn(BaseModel):
    status: str


@router.get("", response_model=list[AlertOut])
async def list_alerts(
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db_session),
) -> list[AlertOut]:
    stmt = (
        select(Alert, Instrument, StrategyDefinition)
        .join(Instrument, Instrument.id == Alert.instrument_id)
        .join(StrategyDefinition, StrategyDefinition.id == Alert.strategy_id)
        .order_by(desc(Alert.created_at), desc(Alert.id))
        .limit(limit)
    )
    rows = (await session.execute(stmt)).all()
    results: list[AlertOut] = []
    for alert, inst, defn in rows:
        deliv_rows = list(
            (await session.execute(select(AlertDelivery).where(AlertDelivery.alert_id == alert.id)))
            .scalars()
            .all()
        )
        results.append(
            AlertOut(
                id=alert.id,
                symbol=inst.symbol,
                strategy_code=defn.code,
                alert_type=alert.alert_type,
                message=alert.message,
                status=alert.status,
                created_at=alert.created_at,
                deliveries=[
                    AlertDeliveryOut(
                        id=d.id,
                        channel=d.channel,
                        provider=d.provider,
                        provider_message_id=d.provider_message_id,
                        delivery_status=d.delivery_status,
                        attempts=d.attempts,
                        last_attempt_at=d.last_attempt_at,
                        delivered_at=d.delivered_at,
                        error_message=d.error_message,
                    )
                    for d in deliv_rows
                ],
            )
        )
    return results


@router.patch("/{alert_id}", response_model=AlertOut)
async def update_alert_status(
    alert_id: int,
    payload: AlertPatchIn,
    _auth: None = Depends(verify_owner_access),
    session: AsyncSession = Depends(get_db_session),
) -> AlertOut:
    alert = await session.get(Alert, alert_id)
    if alert is None:
        raise NotFoundError(f"Alert {alert_id} not found.")
    alert.status = payload.status
    await session.commit()
    inst = await session.get(Instrument, alert.instrument_id)
    defn = await session.get(StrategyDefinition, alert.strategy_id)
    deliv_rows = list(
        (await session.execute(select(AlertDelivery).where(AlertDelivery.alert_id == alert.id)))
        .scalars()
        .all()
    )
    assert inst is not None and defn is not None
    return AlertOut(
        id=alert.id,
        symbol=inst.symbol,
        strategy_code=defn.code,
        alert_type=alert.alert_type,
        message=alert.message,
        status=alert.status,
        created_at=alert.created_at,
        deliveries=[
            AlertDeliveryOut(
                id=d.id,
                channel=d.channel,
                provider=d.provider,
                provider_message_id=d.provider_message_id,
                delivery_status=d.delivery_status,
                attempts=d.attempts,
                last_attempt_at=d.last_attempt_at,
                delivered_at=d.delivered_at,
                error_message=d.error_message,
            )
            for d in deliv_rows
        ],
    )
