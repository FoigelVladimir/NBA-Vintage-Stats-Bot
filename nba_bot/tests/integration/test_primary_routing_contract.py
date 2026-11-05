"""History is database-only; an empty section is a successful read, not a sync job."""
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from bot.database.base import Base
from bot.database.models import Player, SyncJob, HistoricalHonorsRoster, SeasonArchive
from bot.database.repositories.archive import ArchiveRepository
from bot.database.repositories.sync import SyncRepository
from bot.schemas.sync import SnapshotInput
from bot.services.local_stats_provider import LocalStatsProvider, request_key
from tests.conftest import create_mock_callback


@pytest_asyncio.fixture
async def primary(tmp_path, monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///" + (tmp_path / "primary.sqlite").as_posix())
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    import bot.database.session as application
    monkeypatch.setattr(application, "engine", engine)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    try:
        yield maker, LocalStatsProvider(session_factory=maker)
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_missing_history_and_explicit_refresh_never_enqueue(primary):
    maker, provider = primary
    reads = [
        ("get_career_stats", {"player_id": 123}, None),
        ("get_seasons_list", {"player_id": 123}, []),
        ("get_season_detail", {"player_id": 123, "season_id": "1995-96"}, None),
        ("get_draft_history", {"season": "1995-96"}, None),
        ("get_standings", {"season": "1995-96"}, None),
        ("get_team_roster", {"team_id": 1, "season": "1995-96"}, None),
        ("get_historical_all_nba", {"season": "1995-96"}, []),
        ("get_all_defensive_team", {"season": "1995-96"}, None),
        ("get_all_rookie_team", {"season": "1995-96"}, None),
        ("get_league_team_ratings", {"season": "1995-96"}, []),
        ("get_team_stats", {"team_id": 1, "season": "1995-96"}, None),
    ]
    for operation, arguments, expected in reads:
        assert await getattr(provider, operation)(**arguments) == expected
        await provider.refresh(operation, arguments, retry_failed=True)
    assert (await provider.get_playoffs_summary("1995-96")).series == []
    star = await provider.get_all_star_game_summary("1995-96")
    assert star.status == "unavailable" and star.team_1_score is None
    async with maker() as session:
        assert await session.scalar(select(func.count(SyncJob.id))) == 0


@pytest.mark.asyncio
async def test_database_honors_and_awards_are_used_when_present(primary):
    maker, provider = primary
    async with maker() as session:
        session.add(HistoricalHonorsRoster(award_type="all_nba", season="1995-96",
            team_num=1, position="G", player_id=123, player_name="Database Player", team_tri="DB"))
        session.add(SeasonArchive(season_id="1995-96", decade="1990s", champion_name="",
            runner_up_name="", finals_score="", season_mvp="Database Player"))
        await session.commit()
    teams = await provider.get_historical_all_nba("1995-96")
    assert teams[0].players[0].full_name == "Database Player"
    from bot.analytics.rules.awards_history import get_season_awards
    assert get_season_awards("1995-96").mvp == "Database Player"


@pytest.mark.asyncio
async def test_old_snapshot_cannot_override_primary_season_archive(primary):
    maker, provider = primary
    args = {"player_id": 123, "season_id": "1995-96"}
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_season_detail", args), kind="get_season_detail",
            payload={"value": {"season": "1995-96", "gp": 82, "pts_per_game": 99}},
            source="former_source", source_version="1", source_family="test",
            fetched_at=datetime.now(timezone.utc)))
    assert await provider.get_season_detail(**args) is None


@pytest.mark.asyncio
async def test_retired_status_from_db_without_static_overrides(primary):
    maker, provider = primary
    async with maker() as session:
        session.add(Player(id=101108, first_name="Test", last_name="Player", full_name="DB Name",
                           is_active=False))
        await session.commit()
    assert (await provider.get_player_bio(101108)).name == "DB Name"
    assert await provider.get_advanced_stats(101108) is None
    assert await provider.get_game_log(101108) == []
    async with maker() as session:
        assert await session.scalar(select(func.count(SyncJob.id))) == 0


@pytest.mark.asyncio
async def test_season_navigation_derived_from_db_coverage_without_seeding(primary):
    maker, _ = primary
    async with maker() as session:
        await session.execute(text("CREATE TABLE candidate_player_season_stats(season_end_year INTEGER, league TEXT)"))
        await session.execute(text("INSERT INTO candidate_player_season_stats VALUES(1947,'BAA'),(2026,'NBA')"))
        await session.execute(text("CREATE TABLE candidate_draft_pick(season_end_year INTEGER, league TEXT)"))
        await session.execute(text("INSERT INTO candidate_draft_pick VALUES(2026,'NBA')"))
        repo = ArchiveRepository(session)
        assert [r.season_id for r in await repo.get_by_decade("1940s")] == ["1946-47"]
        assert (await repo.get_season("2026-27")).champion_name == ""
        assert await session.scalar(select(func.count(SeasonArchive.season_id))) == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("section", ["standings", "draft", "all_nba", "all_star", "playoffs", "defensive", "rookie"])
async def test_empty_archive_screens_keep_navigation(primary, monkeypatch, section):
    _, provider = primary
    import bot.archive.handlers as screens
    from bot.archive.keyboards import (
        ArchiveNavCallback, ArchiveStandingsCallback, ArchiveDraftCallback,
        ArchivePlayoffsCallback, ArchiveDefensiveCallback, ArchiveRookieCallback,
    )
    monkeypatch.setattr(screens, "stats_provider", provider)
    season = "1995-96"
    routes = {
        "standings": (screens.callback_archive_standings, ArchiveStandingsCallback(season_id=season)),
        "draft": (screens.callback_archive_draft, ArchiveDraftCallback(season_id=season)),
        "all_nba": (screens.callback_archive_all_nba, ArchiveNavCallback(action="all_nba", season_id=season)),
        "all_star": (screens.callback_archive_all_star, ArchiveNavCallback(action="all_star", season_id=season)),
        "playoffs": (screens.callback_archive_playoffs, ArchivePlayoffsCallback(season_id=season)),
        "defensive": (screens.callback_archive_all_defensive, ArchiveDefensiveCallback(season_id=season)),
        "rookie": (screens.callback_archive_all_rookie, ArchiveRookieCallback(season_id=season)),
    }
    handler, data = routes[section]
    callback = create_mock_callback(data.pack())
    await handler(callback, data)
    edited = callback.message.edit_text.call_args or callback.message.edit_caption.call_args
    assert edited is not None
    assert edited.kwargs.get("reply_markup") is not None


def test_player_and_team_formatters_do_not_invent_missing_values():
    from bot.players.handlers import format_career_view, format_season_detail, format_advanced_stats
    from bot.teams.handlers import format_team_card_text, format_standings_text
    from bot.schemas.stats import PlayerBioDTO
    bio = PlayerBioDTO(player_id=123, name="DB Player", photo_url="")
    assert "Подтверждённые данные пока недоступны" in format_career_view(bio, None)
    assert "Подтверждённые данные пока недоступны" in format_season_detail(bio, None)
    assert "Период неизвестен" in format_advanced_stats(bio, None, None)
    assert "Нет данных" in format_standings_text("East", None)
    card = format_team_card_text("DB Club", "DB", "", "", team_id=123)
    assert "#1" not in card and "(0-0)" not in card


def test_archived_game_log_preserves_unknown_metrics_and_skips_dnp(monkeypatch, tmp_path):
    import json
    import sqlite3
    import bot.database.primary_history as history
    from bot.database import archive_read_repository
    from bot.players.handlers import format_game_log
    from bot.schemas.stats import PlayerBioDTO
    row = dict(minutes_raw="30", game_date="2000-04-01", game_id="29900001",season_end_year=2000,
        raw_values_json=json.dumps({"playerteamCity": "DB", "playerteamName": "Club",
            "opponentteamName": "Other", "home": "1", "win": "0"}),
        field_goals_made=0, field_goals_attempted=0, points=0, rebounds=2,
        assists=1, steals=None, blocks=None)
    dnp = dict(row, minutes_raw="", game_id="29900002")
    path = tmp_path / "observations.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE candidate_game_player_observation ("
                   "observation_id INTEGER,player_id TEXT,source_id TEXT,source_competition_label TEXT," +
                   ",".join(row) + ")")
        for index, value in enumerate((dnp, row)):
            db.execute("INSERT INTO candidate_game_player_observation VALUES (" +
                       ",".join("?" for _ in range(4 + len(value))) + ")",
                       [index, "123", "eoin_v515", "Regular Season", *value.values()])
    monkeypatch.setattr(archive_read_repository, "_database_path", lambda: path)
    result = history.game_log(123, "1999-00", limit=5)
    assert len(result) == 1 and result[0].pts == 0
    assert result[0].stl is None and result[0].fg_pct is None
    rendered = format_game_log(PlayerBioDTO(player_id=123, name="DB Player", photo_url=""), result)
    assert "FG —" in rendered and "0 PTS" in rendered
