"""Pytest shared fixtures for unit, integration, and E2E tests."""
import asyncio
from datetime import datetime
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import Chat, Message, Update, User, CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from bot.database.base import Base
from bot.database.repositories.player import PlayerRepository
from bot.database.repositories.team import TeamRepository
from bot.handlers.common import player_search_service, router as common_router
from bot.middlewares.db import DatabaseSessionMiddleware
from bot.services.player_search import PlayerSearchService

SAMPLE_PLAYERS_DATA = [
    {
        "id": 201939,
        "full_name": "Stephen Curry",
        "first_name": "Stephen",
        "last_name": "Curry",
        "is_active": True,
        "team_id": 1610612744,
    },
    {
        "id": 2544,
        "full_name": "LeBron James",
        "first_name": "LeBron",
        "last_name": "James",
        "is_active": True,
        "team_id": 1610612747,
    },
    {
        "id": 893,
        "full_name": "Michael Jordan",
        "first_name": "Michael",
        "last_name": "Jordan",
        "is_active": False,
        "team_id": None,
    },
    {
        "id": 209,
        "full_name": "Dell Curry",
        "first_name": "Dell",
        "last_name": "Curry",
        "is_active": False,
        "team_id": None,
    },
    {
        "id": 203552,
        "full_name": "Seth Curry",
        "first_name": "Seth",
        "last_name": "Curry",
        "is_active": False,
        "team_id": None,
    },
    {
        "id": 1629029,
        "full_name": "Luka Doncic",
        "first_name": "Luka",
        "last_name": "Doncic",
        "is_active": True,
        "team_id": 1610612742,
    },
]

SAMPLE_TEAMS_DATA = [
    {
        "id": 1610612747,
        "full_name": "Los Angeles Lakers",
        "abbreviation": "LAL",
        "conference": "West",
        "division": "Pacific",
    },
    {
        "id": 1610612738,
        "full_name": "Boston Celtics",
        "abbreviation": "BOS",
        "conference": "East",
        "division": "Atlantic",
    },
    {
        "id": 1610612744,
        "full_name": "Golden State Warriors",
        "abbreviation": "GSW",
        "conference": "West",
        "division": "Pacific",
    },
]


@pytest_asyncio.fixture(scope="function")
async def test_engine():
    """Create an isolated in-memory SQLite database engine for testing."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
        future=True
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def test_session_maker(test_engine):
    """Provide sessionmaker bound to in-memory test engine."""
    return async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False
    )


@pytest_asyncio.fixture(scope="function")
async def test_session(test_session_maker) -> AsyncGenerator[AsyncSession, None]:
    """Provide isolated async session for database repository tests."""
    async with test_session_maker() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture(scope="function")
async def seeded_session(test_session: AsyncSession) -> AsyncSession:
    """Provide test session populated with sample teams and players."""
    player_repo = PlayerRepository(test_session)
    team_repo = TeamRepository(test_session)

    await team_repo.bulk_upsert(SAMPLE_TEAMS_DATA)
    await player_repo.bulk_upsert(SAMPLE_PLAYERS_DATA)

    return test_session


@pytest.fixture
def standalone_search_service() -> PlayerSearchService:
    """Create independent PlayerSearchService instance populated with sample dataset."""
    service = PlayerSearchService()
    service.set_players(SAMPLE_PLAYERS_DATA)
    return service


@pytest.fixture
def mock_bot() -> Bot:
    """Create a mock Bot with recorded API calls."""
    bot = Bot(
        token="123456789:AABBCcDdEeFfGgHhIiJjKkLlMmNnOoPpQqR",
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    bot.session = AsyncMock()
    return bot


@pytest.fixture
def configured_dispatcher(test_session_maker) -> Dispatcher:
    """Create Dispatcher configured with middlewares and routers for E2E testing."""
    dp = Dispatcher()
    db_middleware = DatabaseSessionMiddleware(test_session_maker)
    dp.message.middleware(db_middleware)
    dp.callback_query.middleware(db_middleware)
    dp.include_router(common_router)
    return dp


def create_mock_message(text: str, user_id: int = 123456) -> Message:
    """Factory creating a mock aiogram Message object for testing."""
    msg = MagicMock(spec=Message)
    user = User(id=user_id, is_bot=False, first_name="TestUser", username="tester")
    chat = Chat(id=user_id, type="private", first_name="TestUser")
    msg.message_id = 1
    msg.date = datetime.now()
    msg.chat = chat
    msg.from_user = user
    msg.text = text
    msg.answer = AsyncMock()
    return msg


def create_mock_callback(data: str, message: Message, user_id: int = 123456) -> CallbackQuery:
    """Factory creating a mock aiogram CallbackQuery object for testing."""
    cb = MagicMock(spec=CallbackQuery)
    user = User(id=user_id, is_bot=False, first_name="TestUser", username="tester")
    cb.id = "cb_test_id_123"
    cb.from_user = user
    cb.chat_instance = "chat_instance_123"
    cb.message = message
    cb.data = data
    cb.answer = AsyncMock()
    return cb
