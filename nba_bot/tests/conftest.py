"""Pytest shared fixtures for unit, integration, and E2E tests."""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
from typing import AsyncGenerator, Optional
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio


@pytest.fixture(autouse=True)
def prevent_external_network(monkeypatch):
    """Mocks may simulate API errors; the isolated suite cannot contact sources."""
    import os
    import socket
    if os.environ.get('NBA_TEST_NO_NETWORK') != '1':
        return
    original = socket.socket.connect
    def connect(sock, address):
        if isinstance(address, tuple) and address[0] not in ('127.0.0.1', '::1', 'localhost'):
            raise AssertionError(f'Real network forbidden in isolated tests: {address[0]}')
        return original(sock, address)
    monkeypatch.setattr(socket.socket, 'connect', connect)
    original_lookup = socket.getaddrinfo
    def lookup(host, *args, **kwargs):
        if host not in (None, '127.0.0.1', '::1', 'localhost'):
            raise AssertionError(f'Real DNS forbidden in isolated tests: {host}')
        return original_lookup(host, *args, **kwargs)
    monkeypatch.setattr(socket, 'getaddrinfo', lookup)
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import Chat, Message, Update, User, CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from bot.database.base import Base
from bot.database.repositories.player import PlayerRepository
from bot.database.repositories.team import TeamRepository
from tests.handler_harness import install
_handler_test_modules = install()
from bot.handlers.common import player_search_service, router as common_router
from bot.middlewares.db import DatabaseSessionMiddleware
from bot.schemas.scoreboard import GameScoreEntryDTO, GameStatus, ScoreboardDTO
from bot.services.player_search import PlayerSearchService
from bot.services.nba_api_adapter import NBAApiAdapter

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

SAMPLE_SEASONS_DATA = [
    {
        "season_id": "1995-96",
        "decade": "1990s",
        "champion_name": "Chicago Bulls",
        "champion_team_id": 1610612741,
        "runner_up_name": "Seattle SuperSonics",
        "finals_score": "4-2",
        "finals_mvp": "Michael Jordan",
        "season_mvp": "Michael Jordan",
        "scoring_leader": "Michael Jordan (30.4)",
    },
    {
        "season_id": "1996-97",
        "decade": "1990s",
        "champion_name": "Chicago Bulls",
        "champion_team_id": 1610612741,
        "runner_up_name": "Utah Jazz",
        "finals_score": "4-2",
        "finals_mvp": "Michael Jordan",
        "season_mvp": "Karl Malone",
        "scoring_leader": "Michael Jordan (29.6)",
    },
    {
        "season_id": "2023-24",
        "decade": "2020s",
        "champion_name": "Boston Celtics",
        "champion_team_id": 1610612738,
        "runner_up_name": "Dallas Mavericks",
        "finals_score": "4-1",
        "finals_mvp": "Jaylen Brown",
        "season_mvp": "Nikola Jokic",
        "scoring_leader": "Luka Doncic (33.9)",
    },
    {
        "season_id": "2024-25",
        "decade": "2020s",
        "champion_name": "Oklahoma City Thunder",
        "champion_team_id": 1610612760,
        "runner_up_name": "Indiana Pacers",
        "finals_score": "4-3",
        "finals_mvp": "Shai Gilgeous-Alexander",
        "season_mvp": "Shai Gilgeous-Alexander",
        "scoring_leader": "Shai Gilgeous-Alexander (32.7 PPG)",
    },
    {
        "season_id": "2025-26",
        "decade": "2020s",
        "champion_name": "New York Knicks",
        "champion_team_id": 1610612752,
        "runner_up_name": "San Antonio Spurs",
        "finals_score": "4-1",
        "finals_mvp": "Jalen Brunson",
        "season_mvp": "Shai Gilgeous-Alexander",
        "scoring_leader": "Luka Doncic (33.5 PPG)",
    },
    {
        "season_id": "2026-27",
        "decade": "2020s",
        "champion_name": "TBD / In-Progress",
        "champion_team_id": None,
        "runner_up_name": "TBD",
        "finals_score": "TBD",
        "finals_mvp": "TBD",
        "season_mvp": "TBD",
        "scoring_leader": "TBD",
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


@pytest_asyncio.fixture(autouse=True)
async def isolate_adapter_persistence(test_session, monkeypatch):
    """Keep mocked API payloads out of the archive used by later tests.

    Persistence runs its real SQL against the per-test in-memory database;
    direct historical reads still use the dataset snapshot supplied by the runner.
    """
    @asynccontextmanager
    async def write_session():
        yield test_session

    monkeypatch.setattr(NBAApiAdapter, "_write_session", staticmethod(write_session))


@pytest.fixture(autouse=True)
def isolate_live_cdn_transport(monkeypatch):
    """Offline tests must explicitly mock CDN; never contact today's real games."""
    from bot.services.base_stats_provider import StatsServiceUnavailableError
    monkeypatch.setattr("bot.services.live_cdn.fetch_json", AsyncMock(side_effect=
        StatsServiceUnavailableError("Unmocked CDN request in offline test")))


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
        token="123456789:AA_PLACEHOLDER_TOKEN_SET_YOUR_KEY_IN_ENV",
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
    msg.photo = None
    msg.answer = AsyncMock()
    msg.answer_photo = AsyncMock()
    msg.edit_caption = AsyncMock()
    msg.edit_text = AsyncMock()
    msg.edit_reply_markup = AsyncMock()
    return msg


def create_mock_callback(data: str, message: Optional[Message] = None, user_id: int = 123456) -> CallbackQuery:
    """Factory creating a mock aiogram CallbackQuery object for testing."""
    cb = MagicMock(spec=CallbackQuery)
    user = User(id=user_id, is_bot=False, first_name="TestUser", username="tester")
    cb.id = "cb_test_id_123"
    cb.from_user = user
    cb.chat_instance = "chat_instance_123"
    cb.message = message if message is not None else create_mock_message("dummy")
    cb.data = data
    cb.answer = AsyncMock()
    return cb


from bot.schemas.archive import (
    AllNBAPlayerDTO,
    AllNBATeamDTO,
    AllStarGameSummaryDTO,
    AllStarPlayerDTO,
    AllStarPlayerPerformanceDTO,
    SeasonArchiveDTO,
    SeasonPlayoffsSummaryDTO,
)
from bot.schemas.stats import (
    GameLogEntryDTO,
    PlayerAdvancedStatsDTO,
    PlayerBioDTO,
    PlayerCareerStatsDTO,
    PlayerSeasonStatsDTO,
    PlayerSeasonSummaryDTO,
)
from bot.schemas.team import (
    LeagueStandingsDTO,
    RosterPlayerDTO,
    TeamAdvancedStatsDTO,
    TeamRosterDTO,
    TeamStandingEntryDTO,
)
from bot.services.base_stats_provider import BaseStatsProvider


class MockStatsProvider(BaseStatsProvider):
    """Predictable in-memory provider implementation for unit and E2E testing."""

    async def get_player_bio(self, player_id: int) -> PlayerBioDTO:
        is_active = (player_id in (2544, 201939, 1629029))
        if player_id == 2544:
            name, team, num, pos = "LeBron James", "Lakers", "23", "Forward"
        elif player_id == 201939:
            name, team, num, pos = "Stephen Curry", "Warriors", "30", "Guard"
        elif player_id == 1629029:
            name, team, num, pos = "Luka Doncic", "Mavericks", "77", "Guard"
        elif player_id == 255:
            name, team, num, pos = "Grant Hill", "Pistons", "33", "Forward"
        elif player_id == 1642258:
            name, team, num, pos = "Zaccharie Risacher", "Hawks", "10", "Forward"
        elif player_id == 888888:
            name, team, num, pos = "Role Player", "Hawks", "99", "Guard"
        else:
            name, team, num, pos = "Michael Jordan", "Bulls", "23", "Guard"

        return PlayerBioDTO(
            player_id=player_id,
            name=name,
            nba_status="active" if is_active else "retired" if player_id in (255,893) else "unknown",
            position=pos,
            jersey_number=num,
            team_name=team if is_active else "Retired",
            height="2.06 м (6'9\")",
            weight="113 кг (250 lbs)",
            draft="2003 г., Раунд 1, Пик 1",
            college_or_country="USA",
            is_active=is_active,
            photo_url=f"https://cdn.nba.com/headshots/nba/latest/1040x760/{player_id}.png"
        )

    async def get_current_season_stats(self, player_id: int) -> PlayerSeasonStatsDTO:
        if player_id == 201939:
            return PlayerSeasonStatsDTO(
                season="2024-25",
                team_abbreviation="GSW",
                gp=50,
                min_per_game=32.4,
                pts_per_game=26.4,
                reb_per_game=4.5,
                ast_per_game=5.1,
                stl_per_game=0.7,
                blk_per_game=0.4,
                tov_per_game=2.2,
                fg_pct=0.485,
                fg3_pct=0.412,
                ft_pct=0.915,
            )
        elif player_id == 1629029:
            return PlayerSeasonStatsDTO(
                season="2024-25",
                team_abbreviation="DAL",
                gp=48,
                min_per_game=37.1,
                pts_per_game=33.9,
                reb_per_game=9.2,
                ast_per_game=9.8,
                stl_per_game=1.4,
                blk_per_game=0.5,
                tov_per_game=3.1,
                fg_pct=0.462,
                fg3_pct=0.380,
                ft_pct=0.782,
            )
        return PlayerSeasonStatsDTO(
            season="2024-25",
            team_abbreviation="LAL",
            gp=55,
            min_per_game=34.5,
            pts_per_game=24.8,
            reb_per_game=7.2,
            ast_per_game=8.1,
            stl_per_game=1.2,
            blk_per_game=0.6,
            tov_per_game=3.2,
            fg_pct=0.512,
            fg3_pct=0.385,
            ft_pct=0.760
        )

    async def get_career_stats(self, player_id: int) -> PlayerCareerStatsDTO:
        if player_id == 201939:
            return PlayerCareerStatsDTO(
                gp_total=950,
                min_total=32000.0,
                pts_total=23500.0,
                reb_total=4500.0,
                ast_total=6000.0,
                stl_total=1400.0,
                blk_total=250.0,
                fg_pct=0.475,
                fg3_pct=0.426,
                ft_pct=0.910,
                pts_per_game=24.8,
                reb_per_game=4.7,
                ast_per_game=6.4,
                stl_per_game=1.5,
                blk_per_game=0.3,
                min_per_game=34.2,
            )
        elif player_id == 1629029:
            return PlayerCareerStatsDTO(
                gp_total=400,
                min_total=14000.0,
                pts_total=11500.0,
                reb_total=3400.0,
                ast_total=3300.0,
                stl_total=450.0,
                blk_total=180.0,
                fg_pct=0.470,
                fg3_pct=0.347,
                ft_pct=0.747,
                pts_per_game=28.7,
                reb_per_game=8.7,
                ast_per_game=8.3,
                stl_per_game=1.2,
                blk_per_game=0.5,
                min_per_game=34.9,
            )
        return PlayerCareerStatsDTO(
            gp_total=1500,
            min_total=56000.0,
            pts_total=40000.0,
            reb_total=11000.0,
            ast_total=11000.0,
            stl_total=2200.0,
            blk_total=1100.0,
            fg_pct=0.505,
            fg3_pct=0.345,
            ft_pct=0.735,
            pts_per_game=27.1,
            reb_per_game=7.5,
            ast_per_game=7.4,
            stl_per_game=1.5,
            blk_per_game=0.8,
            min_per_game=38.0
        )

    async def get_seasons_list(self, player_id: int) -> list[PlayerSeasonSummaryDTO]:
        return [
            PlayerSeasonSummaryDTO(season_id="2024-25", team_abbreviation="LAL", gp=55, pts_per_game=24.8, reb_per_game=7.2, ast_per_game=8.1),
            PlayerSeasonSummaryDTO(season_id="2023-24", team_abbreviation="LAL", gp=71, pts_per_game=25.7, reb_per_game=7.3, ast_per_game=8.3),
            PlayerSeasonSummaryDTO(season_id="2022-23", team_abbreviation="LAL", gp=55, pts_per_game=28.9, reb_per_game=8.3, ast_per_game=6.8),
            PlayerSeasonSummaryDTO(season_id="2012-13", team_abbreviation="MIA", gp=76, pts_per_game=26.8, reb_per_game=8.0, ast_per_game=7.3),
            PlayerSeasonSummaryDTO(season_id="1995-96", team_abbreviation="DET", gp=80, pts_per_game=20.2, reb_per_game=9.8, ast_per_game=6.9),
        ]

    async def get_season_detail(self, player_id: int, season_id: str) -> PlayerSeasonStatsDTO:
        if season_id == "2024-25":
            return await self.get_current_season_stats(player_id)
        return PlayerSeasonStatsDTO(
            season=season_id,
            team_abbreviation="NBA",
            gp=70,
            min_per_game=36.0,
            pts_per_game=26.0,
            reb_per_game=7.5,
            ast_per_game=7.0,
            stl_per_game=1.6,
            blk_per_game=0.8,
            tov_per_game=3.0,
            fg_pct=0.520,
            fg3_pct=0.360,
            ft_pct=0.750
        )

    async def get_game_log(
        self,
        player_id: int,
        limit: int = 5,
        season: Optional[str] = None,
        season_type: str = "Regular Season",
    ) -> list[GameLogEntryDTO]:
        if "playoff" in season_type.lower():
            return [
                GameLogEntryDTO(game_date="May 12, 2024", matchup="LAL vs. DEN", wl="L (-7)", min=40, pts=26, reb=8, ast=12, stl=2, blk=1, fg_pct=0.520, season_type="Playoffs", game_badge="🏆 ПО", series_status="Серия: 1-3"),
                GameLogEntryDTO(game_date="May 10, 2024", matchup="LAL @ DEN", wl="W (+4)", min=39, pts=30, reb=9, ast=11, stl=1, blk=2, fg_pct=0.550, season_type="Playoffs", game_badge="🏆 ПО", series_status="Серия: 1-2"),
                GameLogEntryDTO(game_date="May 08, 2024", matchup="LAL vs. DEN", wl="L (-10)", min=41, pts=28, reb=10, ast=9, stl=0, blk=1, fg_pct=0.485, season_type="Playoffs", game_badge="🏆 ПО", series_status="Серия: 0-2"),
            ][:limit]
        return [
            GameLogEntryDTO(game_date="Nov 20, 2024", matchup="LAL vs. GSW", wl="W (+8)", min=36, pts=28, reb=8, ast=10, stl=2, blk=1, fg_pct=0.525, season_type="Regular Season", game_badge="🏀 РЕГ"),
            GameLogEntryDTO(game_date="Nov 18, 2024", matchup="LAL @ SAC", wl="L (-4)", min=34, pts=24, reb=6, ast=7, stl=1, blk=0, fg_pct=0.480, season_type="Regular Season", game_badge="🏀 РЕГ"),
            GameLogEntryDTO(game_date="Nov 15, 2024", matchup="LAL vs. DEN", wl="W (+12)", min=37, pts=32, reb=11, ast=9, stl=1, blk=2, fg_pct=0.560, season_type="Regular Season", game_badge="🏀 РЕГ"),
            GameLogEntryDTO(game_date="Nov 12, 2024", matchup="LAL @ PHX", wl="W (+5)", min=35, pts=22, reb=5, ast=8, stl=2, blk=0, fg_pct=0.450, season_type="Regular Season", game_badge="🏀 РЕГ"),
            GameLogEntryDTO(game_date="Nov 10, 2024", matchup="LAL vs. DAL", wl="L (-2)", min=38, pts=26, reb=7, ast=6, stl=0, blk=1, fg_pct=0.500, season_type="Regular Season", game_badge="🏀 РЕГ"),
        ][:limit]

    async def get_advanced_stats(self, player_id: int, season: Optional[str] = None) -> Optional[PlayerAdvancedStatsDTO]:
        if season == "Career":
            return None
        return PlayerAdvancedStatsDTO(
            season=season or '2024-25',
            ts_pct=0.612,
            efg_pct=0.565,
            usg_pct=0.292,
            pie_pct=16.8,
            off_rating=116.2,
            def_rating=108.4,
            net_rating=7.8,
            plus_minus_per_game=5.4,
            ast_to_tov=2.53,
            pie=16.8,
            true_usage=31.4,
            paint_pts_pct=18.0,
            mid_range_pct=22.0,
            corner_3p_pct=42.0,
            def_box_plus_minus=1.8,
            on_court_diff=11.2,
            on_off_differential=8.4,
        )

    async def get_team_roster(self, team_id: int, season: Optional[str] = None) -> TeamRosterDTO:
        from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
        target_season = season or "2024-25"
        identity = FranchiseLineageRegistry.get_team_identity(team_id, target_season)

        if target_season == "1995-96":
            if team_id == 1610612741:
                # Chicago Bulls 1995-96 champions
                players = [
                    RosterPlayerDTO(player_id=893, full_name="Michael Jordan", jersey_number="23", position="SG", height="1.98 м (6'6\")", weight="98 кг (216 lbs)", experience="10"),
                    RosterPlayerDTO(player_id=255, full_name="Scottie Pippen", jersey_number="33", position="SF", height="2.03 м (6'8\")", weight="103 кг (228 lbs)", experience="8"),
                    RosterPlayerDTO(player_id=903, full_name="Dennis Rodman", jersey_number="91", position="PF", height="2.01 м (6'7\")", weight="100 кг (220 lbs)", experience="9"),
                    RosterPlayerDTO(player_id=904, full_name="Ron Harper", jersey_number="9", position="PG", height="1.98 м (6'6\")", weight="98 кг (215 lbs)", experience="9"),
                    RosterPlayerDTO(player_id=905, full_name="Luc Longley", jersey_number="13", position="C", height="2.18 м (7'2\")", weight="120 кг (265 lbs)", experience="4"),
                    RosterPlayerDTO(player_id=906, full_name="Toni Kukoc", jersey_number="7", position="F", height="2.08 м (6'10\")", weight="87 кг (192 lbs)", experience="2"),
                    RosterPlayerDTO(player_id=907, full_name="Steve Kerr", jersey_number="25", position="PG", height="1.91 м (6'3\")", weight="82 кг (180 lbs)", experience="7"),
                ]
                return TeamRosterDTO(
                    team_id=team_id,
                    team_name=identity.team_name,
                    season="1995-96",
                    players=players,
                )
            elif team_id == 1610612760:
                # Seattle SuperSonics 1995-96 finalists
                players = [
                    RosterPlayerDTO(player_id=948, full_name="Gary Payton", jersey_number="20", position="PG", height="1.93 м (6'4\")", weight="86 кг (190 lbs)", experience="5"),
                    RosterPlayerDTO(player_id=949, full_name="Shawn Kemp", jersey_number="40", position="PF", height="2.08 м (6'10\")", weight="104 кг (230 lbs)", experience="6"),
                    RosterPlayerDTO(player_id=952, full_name="Detlef Schrempf", jersey_number="11", position="SF", height="2.06 м (6'9\")", weight="107 кг (235 lbs)", experience="10"),
                    RosterPlayerDTO(player_id=953, full_name="Hersey Hawkins", jersey_number="33", position="SG", height="1.91 м (6'3\")", weight="86 кг (190 lbs)", experience="7"),
                    RosterPlayerDTO(player_id=954, full_name="Ervin Johnson", jersey_number="50", position="C", height="2.11 м (6'11\")", weight="111 кг (245 lbs)", experience="2"),
                ]
                return TeamRosterDTO(
                    team_id=team_id,
                    team_name=identity.team_name,
                    season="1995-96",
                    players=players,
                )

        players = [
            RosterPlayerDTO(player_id=1628369, full_name="Jayson Tatum", jersey_number="0", position="F-G", height="2.03 м (6'8\")", weight="95 кг (210 lbs)", experience="7"),
            RosterPlayerDTO(player_id=1627759, full_name="Jaylen Brown", jersey_number="7", position="G-F", height="1.98 м (6'6\")", weight="101 кг (223 lbs)", experience="8"),
            RosterPlayerDTO(player_id=201939, full_name="Stephen Curry", jersey_number="30", position="G", height="1.88 м (6'2\")", weight="84 кг (185 lbs)", experience="15"),
            RosterPlayerDTO(player_id=2544, full_name="LeBron James", jersey_number="23", position="F", height="2.06 м (6'9\")", weight="113 кг (250 lbs)", experience="21"),
        ]
        return TeamRosterDTO(
            team_id=team_id,
            team_name=identity.team_name,
            season=target_season,
            players=players,
        )

    async def get_standings(self, season: Optional[str] = None) -> LeagueStandingsDTO:
        target_season = season or "2024-25"
        if "199" in target_season or "198" in target_season or "197" in target_season:
            east = [
                TeamStandingEntryDTO(team_id=1610612741, team_name="Chicago Bulls", abbreviation="CHI", conference="East", rank=1, wins=72, losses=10, win_pct=0.878, games_back="-", streak="W5", l10="8-2"),
                TeamStandingEntryDTO(team_id=1610612753, team_name="Orlando Magic", abbreviation="ORL", conference="East", rank=2, wins=60, losses=22, win_pct=0.732, games_back="12.0", streak="W2", l10="7-3"),
                TeamStandingEntryDTO(team_id=1610612754, team_name="Indiana Pacers", abbreviation="IND", conference="East", rank=3, wins=52, losses=30, win_pct=0.634, games_back="20.0", streak="L1", l10="6-4"),
            ]
            west = [
                TeamStandingEntryDTO(team_id=1610612760, team_name="Seattle SuperSonics", abbreviation="SEA", conference="West", rank=1, wins=64, losses=18, win_pct=0.780, games_back="-", streak="W4", l10="8-2"),
                TeamStandingEntryDTO(team_id=1610612759, team_name="San Antonio Spurs", abbreviation="SAS", conference="West", rank=2, wins=59, losses=23, win_pct=0.720, games_back="5.0", streak="W3", l10="7-3"),
                TeamStandingEntryDTO(team_id=1610612762, team_name="Utah Jazz", abbreviation="UTA", conference="West", rank=3, wins=55, losses=27, win_pct=0.671, games_back="9.0", streak="W1", l10="6-4"),
            ]
        else:
            east = [
                TeamStandingEntryDTO(team_id=1610612738, team_name="Boston Celtics", abbreviation="BOS", conference="East", rank=1, wins=52, losses=14, win_pct=0.788, games_back="-", streak="W5", l10="8-2"),
                TeamStandingEntryDTO(team_id=1610612749, team_name="Milwaukee Bucks", abbreviation="MIL", conference="East", rank=2, wins=45, losses=21, win_pct=0.682, games_back="7.0", streak="W2", l10="6-4"),
                TeamStandingEntryDTO(team_id=1610612752, team_name="New York Knicks", abbreviation="NYK", conference="East", rank=3, wins=42, losses=24, win_pct=0.636, games_back="10.0", streak="L1", l10="7-3"),
            ]
            west = [
                TeamStandingEntryDTO(team_id=1610612760, team_name="Oklahoma City Thunder", abbreviation="OKC", conference="West", rank=1, wins=50, losses=16, win_pct=0.758, games_back="-", streak="W4", l10="8-2"),
                TeamStandingEntryDTO(team_id=1610612743, team_name="Denver Nuggets", abbreviation="DEN", conference="West", rank=2, wins=48, losses=18, win_pct=0.727, games_back="2.0", streak="W3", l10="7-3"),
                TeamStandingEntryDTO(team_id=1610612747, team_name="Los Angeles Lakers", abbreviation="LAL", conference="West", rank=3, wins=40, losses=26, win_pct=0.606, games_back="10.0", streak="W2", l10="6-4"),
            ]
        return LeagueStandingsDTO(east=east, west=west, season=target_season)

    async def get_playoffs_summary(self, season: str) -> SeasonPlayoffsSummaryDTO:
        from bot.analytics.rules.playoffs_history import build_playoffs_summary
        from tests.fixtures.seed_archive_data import HISTORICAL_SEASONS
        seasons_map = {s["season_id"]: s for s in HISTORICAL_SEASONS}
        s_info = seasons_map.get(season, {})
        champion = s_info.get("champion_name", "Chicago Bulls" if "199" in season else "Boston Celtics")
        runner_up = s_info.get("runner_up_name", "Seattle SuperSonics" if "1995" in season else "Dallas Mavericks")
        finals_score = s_info.get("finals_score", "4-2")
        return build_playoffs_summary(season, champion, runner_up, finals_score)

    async def get_team_stats(self, team_id: int, season: Optional[str] = None) -> TeamAdvancedStatsDTO:
        team_name = "Boston Celtics" if team_id == 1610612738 else "Los Angeles Lakers"
        eff_season = season or "2026-27"
        is_empty = eff_season == "2026-27"
        return TeamAdvancedStatsDTO(
            team_id=team_id,
            team_name=team_name,
            pace=99.8,
            ortg=122.4,
            drtg=110.8,
            net_rating=11.6,
            pace_rank=18,
            ortg_rank=1,
            drtg_rank=3,
            pts_per_game=120.6,
            opp_pts_per_game=109.2,
        )

    async def get_historical_all_nba(self, season: str) -> list[AllNBATeamDTO]:
        from bot.analytics.rules.all_nba_history import get_historical_all_nba_roster
        roster = get_historical_all_nba_roster(season)
        if roster:
            return roster
        return [
            AllNBATeamDTO(
                season=season,
                team_number=1,
                players=[
                    AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
                    AllNBAPlayerDTO(player_id=201939, full_name="Penny Hardaway", position="G", team_abbreviation="ORL"),
                    AllNBAPlayerDTO(player_id=255, full_name="Scottie Pippen", position="F", team_abbreviation="CHI"),
                    AllNBAPlayerDTO(player_id=2544, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                    AllNBAPlayerDTO(player_id=76003, full_name="David Robinson", position="C", team_abbreviation="SAS"),
                ],
            ),
            AllNBATeamDTO(
                season=season,
                team_number=2,
                players=[
                    AllNBAPlayerDTO(player_id=947, full_name="John Stockton", position="G", team_abbreviation="UTA"),
                    AllNBAPlayerDTO(player_id=948, full_name="Gary Payton", position="G", team_abbreviation="SEA"),
                    AllNBAPlayerDTO(player_id=949, full_name="Shawn Kemp", position="F", team_abbreviation="SEA"),
                    AllNBAPlayerDTO(player_id=950, full_name="Grant Hill", position="F", team_abbreviation="DET"),
                    AllNBAPlayerDTO(player_id=951, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
                ],
            ),
        ]

    async def get_all_star_game_summary(self, season: str) -> AllStarGameSummaryDTO:
        clean_season = str(season).strip()
        from bot.analytics.rules.all_star_history import get_all_star_summary
        summary = get_all_star_summary(clean_season)
        if clean_season in ("1997-98", "1998"):
            # 1998 ASG (Madison Square Garden, New York)
            jordan_box = AllStarPlayerPerformanceDTO(
                player_id=893,
                full_name="Michael Jordan",
                team_name="Восток",
                pts=23,
                reb=6,
                ast=8,
                stl=3,
                blk=0,
                tov=2,
                fgm=10,
                fga=18,
                fg_pct=round(10 / 18 * 100, 1),
                fg3m=1,
                fg3a=1,
                fg3_pct=100.0,
                ftm=2,
                fta=3,
                ft_pct=66.7,
                minutes="32",
            )
            kobe_box = AllStarPlayerPerformanceDTO(
                player_id=977,
                full_name="Kobe Bryant",
                team_name="Запад",
                pts=18,
                reb=6,
                ast=1,
                stl=2,
                blk=0,
                tov=2,
                fgm=7,
                fga=16,
                fg_pct=round(7 / 16 * 100, 1),
                fg3m=2,
                fg3a=3,
                fg3_pct=66.7,
                ftm=2,
                fta=2,
                ft_pct=100.0,
                minutes="22",
            )
            if summary:
                return summary.model_copy(update={"box_score": [jordan_box, kobe_box]})
        elif clean_season in ("2019-20", "2020"):
            kawhi_box = AllStarPlayerPerformanceDTO(
                player_id=202695,
                full_name="Kawhi Leonard",
                team_name="Team LeBron",
                pts=30,
                reb=7,
                ast=4,
                stl=2,
                blk=0,
                fgm=11,
                fga=18,
                fg_pct=round(11 / 18 * 100, 1),
                fg3m=8,
                fg3a=14,
                fg3_pct=round(8 / 14 * 100, 1),
                minutes="20",
            )
            if summary:
                return summary.model_copy(update={"box_score": [kawhi_box]})
        elif clean_season in ("2023-24", "2024"):
            lillard_box = AllStarPlayerPerformanceDTO(
                player_id=203081,
                full_name="Damian Lillard",
                team_name="Восток",
                pts=39,
                reb=3,
                ast=6,
                stl=1,
                blk=0,
                fgm=14,
                fga=26,
                fg_pct=round(14 / 26 * 100, 1),
                fg3m=11,
                fg3a=23,
                fg3_pct=round(11 / 23 * 100, 1),
                minutes="28",
            )
            if summary:
                return summary.model_copy(update={"box_score": [lillard_box]})

        if summary:
            return summary

        from tests.fixtures.seed_all_nba_data import build_default_all_star
        return build_default_all_star(clean_season)

    async def get_scoreboard(self, game_date: Optional[str] = None) -> ScoreboardDTO:
        date_str = game_date or "2026-10-24"
        games = [
            GameScoreEntryDTO(
                game_id="0022400101",
                home_team_id=1610612747,
                home_team_name="Los Angeles Lakers",
                home_team_tri="LAL",
                home_score=104,
                away_team_id=1610612738,
                away_team_name="Boston Celtics",
                away_team_tri="BOS",
                away_score=108,
                status=GameStatus.LIVE,
                game_clock="Q4 02:15",
                start_time_msk="02:30 МСК",
                arena="Crypto.com Arena",
            ),
            GameScoreEntryDTO(
                game_id="0022400102",
                home_team_id=1610612743,
                home_team_name="Denver Nuggets",
                home_team_tri="DEN",
                home_score=112,
                away_team_id=1610612744,
                away_team_name="Golden State Warriors",
                away_team_tri="GSW",
                away_score=118,
                status=GameStatus.FINAL,
                game_clock="Final",
                start_time_msk="05:00 МСК",
                arena="Ball Arena",
            ),
            GameScoreEntryDTO(
                game_id="0022400103",
                home_team_id=1610612752,
                home_team_name="New York Knicks",
                home_team_tri="NYK",
                home_score=None,
                away_team_id=1610612749,
                away_team_name="Milwaukee Bucks",
                away_team_tri="MIL",
                away_score=None,
                status=GameStatus.SCHEDULED,
                game_clock=None,
                start_time_msk="03:00 МСК",
                arena="Madison Square Garden",
            ),
        ]
        return ScoreboardDTO(
            date_str=date_str,
            games=games,
            total_games=len(games),
        )

    async def get_game_box_score(self, game_id: str, *, snapshot_id: int | None = None):
        from bot.schemas.scoreboard import BoxScorePlayerItemDTO, GameBoxScoreDTO, TeamBoxScoreDTO
        if game_id == "0022400103":
            return GameBoxScoreDTO(
                game_id=game_id,
                game_date="2026-10-24",
                status="scheduled",
                home_team=TeamBoxScoreDTO(
                    game_id=game_id, team_id=1610612752, team_name="New York Knicks",
                    team_tri="NYK", is_home=True, total_score=0, starters=[], bench=[]
                ),
                away_team=TeamBoxScoreDTO(
                    game_id=game_id, team_id=1610612749, team_name="Milwaukee Bucks",
                    team_tri="MIL", is_home=False, total_score=0, starters=[], bench=[]
                ),
            )

        bos_starters = [
            BoxScorePlayerItemDTO(player_id=1628369, player_name="Jayson Tatum", minutes="36", pts=32, reb=8, ast=5, is_starter=True),
            BoxScorePlayerItemDTO(player_id=1627759, player_name="Jaylen Brown", minutes="34", pts=24, reb=6, ast=3, is_starter=True),
            BoxScorePlayerItemDTO(player_id=204001, player_name="Kristaps Porzingis", minutes="28", pts=18, reb=7, ast=1, is_starter=True),
            BoxScorePlayerItemDTO(player_id=1628401, player_name="Derrick White", minutes="32", pts=14, reb=3, ast=6, is_starter=True),
            BoxScorePlayerItemDTO(player_id=201950, player_name="Jrue Holiday", minutes="30", pts=10, reb=4, ast=7, is_starter=True),
        ]
        bos_bench = [
            BoxScorePlayerItemDTO(player_id=1630202, player_name="Payton Pritchard", minutes="20", pts=12, reb=2, ast=3, is_starter=False),
            BoxScorePlayerItemDTO(player_id=201143, player_name="Al Horford", minutes="18", pts=6, reb=5, ast=2, is_starter=False),
            BoxScorePlayerItemDTO(player_id=1630573, player_name="Sam Hauser", minutes="15", pts=8, reb=1, ast=0, is_starter=False),
            BoxScorePlayerItemDTO(player_id=1628436, player_name="Luke Kornet", minutes="12", pts=4, reb=4, ast=1, is_starter=False),
            BoxScorePlayerItemDTO(player_id=1630625, player_name="Dalano Banton", minutes="5", pts=0, reb=0, ast=0, is_starter=False),
            BoxScorePlayerItemDTO(player_id=999991, player_name="Jordan Walsh", minutes="DNP", pts=0, reb=0, ast=0, is_dnp=True),
            BoxScorePlayerItemDTO(player_id=999992, player_name="Neemias Queta", minutes="DNP", pts=0, reb=0, ast=0, is_dnp=True),
        ]
        lal_starters = [
            BoxScorePlayerItemDTO(player_id=2544, player_name="LeBron James", minutes="35", pts=28, reb=9, ast=8, is_starter=True),
            BoxScorePlayerItemDTO(player_id=203076, player_name="Anthony Davis", minutes="36", pts=30, reb=14, ast=3, is_starter=True),
            BoxScorePlayerItemDTO(player_id=1629636, player_name="Darius Garland", minutes="32", pts=18, reb=2, ast=7, is_starter=True),
            BoxScorePlayerItemDTO(player_id=1629060, player_name="Rui Hachimura", minutes="28", pts=12, reb=5, ast=1, is_starter=True),
            BoxScorePlayerItemDTO(player_id=1630559, player_name="Austin Reaves", minutes="34", pts=16, reb=4, ast=5, is_starter=True),
        ]
        lal_bench = [
            BoxScorePlayerItemDTO(player_id=1629629, player_name="Cam Reddish", minutes="18", pts=6, reb=2, ast=1, is_starter=False),
            BoxScorePlayerItemDTO(player_id=1631108, player_name="Max Christie", minutes="15", pts=4, reb=1, ast=0, is_starter=False),
            BoxScorePlayerItemDTO(player_id=1629637, player_name="Jaxson Hayes", minutes="12", pts=0, reb=3, ast=0, is_starter=False),
            BoxScorePlayerItemDTO(player_id=999993, player_name="Jarred Vanderbilt", minutes="DNP", pts=0, reb=0, ast=0, is_dnp=True),
            BoxScorePlayerItemDTO(player_id=999994, player_name="Gabe Vincent", minutes="DNP", pts=0, reb=0, ast=0, is_dnp=True),
        ]
        return GameBoxScoreDTO(
            game_id=game_id,
            game_date="2026-10-24",
            status="live" if game_id == "0022400101" else "final",
            home_team=TeamBoxScoreDTO(
                game_id=game_id,
                team_id=1610612747,
                team_name="Los Angeles Lakers",
                team_tri="LAL",
                is_home=True,
                total_score=104,
                starters=lal_starters,
                bench=lal_bench,
            ),
            away_team=TeamBoxScoreDTO(
                game_id=game_id,
                team_id=1610612738,
                team_name="Boston Celtics",
                team_tri="BOS",
                is_home=False,
                total_score=108,
                starters=bos_starters,
                bench=bos_bench,
            ),
        )

    async def get_draft_history(self, season: str):
        from bot.analytics.rules.draft_history import get_historical_draft
        curated = get_historical_draft(season)
        if curated:
            return curated
        from bot.schemas.archive import DraftPickDTO, SeasonDraftDTO
        try:
            draft_year = int(season.split("-")[0]) if "-" in season else int(season[:4])
        except Exception:
            draft_year = 2024
        return SeasonDraftDTO(
            season=season,
            draft_year=draft_year,
            picks=[
                DraftPickDTO(
                    player_id=1642258,
                    player_name="Zaccharie Risacher",
                    overall_pick=1,
                    round_num=1,
                    team_id=1610612737,
                    team_city="Atlanta",
                    team_name="Hawks",
                    team_tri="ATL",
                    organization="JL Bourg",
                )
            ]
        )

    async def get_league_team_ratings(
        self,
        season: Optional[str] = None,
        force_refresh: bool = False,
    ) -> list[TeamAdvancedStatsDTO]:
        target_season = season or "2026-27"
        from bot.analytics.rules.team_ratings_history import calculate_historical_team_ratings
        if target_season != "2026-27":
            historical = calculate_historical_team_ratings(target_season)
            if historical:
                return historical

        historical = calculate_historical_team_ratings("2023-24")
        if historical:
            return historical

        from bot.analytics.rules.franchise_lineage import TEAM_ID_TO_ABBR
        results = []
        for idx, (team_id, abbr) in enumerate(TEAM_ID_TO_ABBR.items(), 1):
            results.append(
                TeamAdvancedStatsDTO(
                    team_id=team_id,
                    team_name=abbr,
                    team_abbreviation=abbr,
                    pace=100.0,
                    ortg=115.0 - (idx * 0.2),
                    drtg=110.0 + (idx * 0.2),
                    net_rating=round((115.0 - (idx * 0.2)) - (110.0 + (idx * 0.2)), 1),
                    pace_rank=idx,
                    ortg_rank=idx,
                    drtg_rank=idx,
                    pts_per_game=115.0,
                    opp_pts_per_game=112.0,
                )
            )
        return results

    async def refresh_league_team_ratings(self, season: Optional[str] = None) -> list[TeamAdvancedStatsDTO]:
        return await self.get_league_team_ratings(season=season, force_refresh=True)



def pytest_collection_finish(session):
    """Persist exact collected cases when the isolated runner requests a manifest."""
    import os
    import json
    from pathlib import Path
    target = os.environ.get("NBA_TEST_NODE_MANIFEST")
    if target:
        Path(target).write_text(json.dumps([item.nodeid for item in session.items],
                                          ensure_ascii=False, indent=2), encoding="utf-8")


@pytest_asyncio.fixture
async def production_writer(monkeypatch):
    """Provide the real writer lifecycle for reads that enqueue stale-data refreshes."""
    from bot.database import session as database
    from bot.database.writer import AsyncDatabaseWriter
    db_writer = AsyncDatabaseWriter(database.write_session_maker)
    monkeypatch.setattr(database, "db_writer", db_writer)
    db_writer.start()
    try:
        yield db_writer
    finally:
        await db_writer.stop()



@pytest.fixture(autouse=True)
def isolate_legacy_handler_dependencies():
    """Restore fixture adapters so test scenarios never leak providers to neighbours."""
    names = ("stats_provider", "_stats_provider", "_analytics_service", "_search_service",
             "_player_repo", "player_search_service")
    original = [(module, {name: getattr(module, name) for name in names})
                for module in _handler_test_modules]
    yield
    for module, attributes in original:
        for name, value in attributes.items():
            setattr(module, name, value)
