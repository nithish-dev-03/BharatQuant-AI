from fastapi import APIRouter, Depends
from sqlalchemy import asc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.models import StrategyDefinition
from app.schemas.strategies import StrategyDefinitionOut
from app.strategies.engine import StrategyEngine

router = APIRouter(prefix="/strategies", tags=["strategies"])


@router.get("", response_model=list[StrategyDefinitionOut])
async def list_strategies(
    session: AsyncSession = Depends(get_db_session),
) -> list[StrategyDefinitionOut]:
    engine = StrategyEngine()
    await engine.seed_default_strategies(session)
    rows = list(
        (await session.execute(select(StrategyDefinition).order_by(asc(StrategyDefinition.id))))
        .scalars()
        .all()
    )
    return [StrategyDefinitionOut.model_validate(row) for row in rows]
