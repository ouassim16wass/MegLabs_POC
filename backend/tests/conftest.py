import os
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

# Override DB before importing app
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test.db"

from app.core.database import Base, get_db  # noqa: E402
from main import app  # noqa: E402

test_engine = create_async_engine("sqlite+aiosqlite:///./test.db", connect_args={"check_same_thread": False})
TestSession = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


async def override_get_db():
    async with TestSession() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


app.dependency_overrides[get_db] = override_get_db


# Mock auth to skip Supabase in tests
async def mock_get_current_user():
    return {"id": "test-user-id", "email": "test@test.com", "metadata": {"full_name": "Test User"}}


from app.core.auth import get_current_user  # noqa: E402
app.dependency_overrides[get_current_user] = mock_get_current_user


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    import app.models  # noqa: F401
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
