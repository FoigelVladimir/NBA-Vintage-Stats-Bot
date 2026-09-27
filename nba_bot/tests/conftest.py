"""Pytest shared fixtures for unit, integration, and E2E tests."""
import asyncio
from datetime import datetime
from typing import AsyncGenerator, Optional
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
    msg.photo = None
    msg.answer = AsyncMock()
    msg.answer_photo = AsyncMock()
    msg.edit_caption = AsyncMock()
    msg.edit_text = AsyncMock()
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
    SeasonArchiveDTO,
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
        else:
            name, team, num, pos = "Michael Jordan", "Bulls", "23", "Guard"

        return PlayerBioDTO(
            player_id=player_id,
            name=name,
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

    async def get_advanced_stats(self, player_id: int) -> PlayerAdvancedStatsDTO:
        return PlayerAdvancedStatsDTO(
            ts_pct=0.612,
            efg_pct=0.565,
            usg_pct=29.2,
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
        )

    async def get_team_roster(self, team_id: int) -> TeamRosterDTO:
        players = [
            RosterPlayerDTO(player_id=1628369, full_name="Jayson Tatum", jersey_number="0", position="F-G", height="2.03 м (6'8\")", weight="95 кг (210 lbs)", experience="7"),
            RosterPlayerDTO(player_id=1627759, full_name="Jaylen Brown", jersey_number="7", position="G-F", height="1.98 м (6'6\")", weight="101 кг (223 lbs)", experience="8"),
            RosterPlayerDTO(player_id=201939, full_name="Stephen Curry", jersey_number="30", position="G", height="1.88 м (6'2\")", weight="84 кг (185 lbs)", experience="15"),
            RosterPlayerDTO(player_id=2544, full_name="LeBron James", jersey_number="23", position="F", height="2.06 м (6'9\")", weight="113 кг (250 lbs)", experience="21"),
        ]
        team_name = "Boston Celtics" if team_id == 1610612738 else "Los Angeles Lakers"
        return TeamRosterDTO(
            team_id=team_id,
            team_name=team_name,
            season="2024-25",
            players=players,
        )

    async def get_standings(self) -> LeagueStandingsDTO:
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
        return LeagueStandingsDTO(east=east, west=west, season="2024-25")

    async def get_team_stats(self, team_id: int) -> TeamAdvancedStatsDTO:
        team_name = "Boston Celtics" if team_id == 1610612738 else "Los Angeles Lakers"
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
        return AllStarGameSummaryDTO(
            season=season,
            team_1_name="Восток (All-Stars)",
            team_1_score=129,
            team_2_name="Запад (All-Stars)",
            team_2_score=118,
            mvp_name="Michael Jordan",
            mvp_player_id=893,
            rosters={
                "Восток": [
                    AllStarPlayerDTO(player_id=893, full_name="Michael Jordan", team_name="CHI"),
                    AllStarPlayerDTO(player_id=201939, full_name="Penny Hardaway", team_name="ORL"),
                    AllStarPlayerDTO(player_id=255, full_name="Grant Hill", team_name="DET"),
                    AllStarPlayerDTO(player_id=2544, full_name="Scottie Pippen", team_name="CHI"),
                    AllStarPlayerDTO(player_id=76003, full_name="Shaquille O'Neal", team_name="ORL"),
                ],
                "Запад": [
                    AllStarPlayerDTO(player_id=948, full_name="Gary Payton", team_name="SEA"),
                    AllStarPlayerDTO(player_id=952, full_name="Jason Kidd", team_name="DAL"),
                    AllStarPlayerDTO(player_id=949, full_name="Shawn Kemp", team_name="SEA"),
                    AllStarPlayerDTO(player_id=953, full_name="Charles Barkley", team_name="PHX"),
                    AllStarPlayerDTO(player_id=951, full_name="Hakeem Olajuwon", team_name="HOU"),
                ],
            },
        )



