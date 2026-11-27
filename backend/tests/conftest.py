import os
from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

os.environ.setdefault("APP_ENV", "testing")
os.environ.setdefault("MARKET_DATA_PROVIDER", "mock")
os.environ.setdefault("SMS_PROVIDER", "mock")
os.environ.setdefault("SMS_ENABLED", "false")
os.environ.setdefault("TIMESFM_LOAD_REAL_WEIGHTS", "false")

from app.core.config import get_settings  # noqa: E402
from app.core.database import Base, get_db_session  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture
async def test_db_session(tmp_path) -> AsyncGenerator[AsyncSession, None]:
    db_file = tmp_path / "test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.fixture
async def api_client(
    test_db_session: AsyncSession, monkeypatch
) -> AsyncGenerator[AsyncClient, None]:
    get_settings.cache_clear()
    app = create_app()

    async def override_db():
        yield test_db_session

    app.dependency_overrides[get_db_session] = override_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    get_settings.cache_clear()
