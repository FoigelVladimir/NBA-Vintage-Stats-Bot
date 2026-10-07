"""Local screen reads, honest legacy values and durable refresh without transport."""
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from bot.database.base import Base
from bot.database.models import Player, SyncJob, TeamSeasonAppearance
from bot.database.repositories.sync import SyncRepository
from bot.database.writer import AsyncDatabaseWriter
from bot.schemas.sync import SnapshotInput
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.local_stats_provider import LocalStatsProvider, request_key, local_career_dto


@pytest_asyncio.fixture
async def maker(tmp_path, monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///" + (tmp_path / "local.sqlite").as_posix())
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    writer = AsyncDatabaseWriter(factory)
    import bot.database.session as production
    monkeypatch.setattr(production, "engine", engine)
    monkeypatch.setattr(production, "db_writer", writer)
    # Any accidental use of the transport fails, including its local fallback path.
    from bot.services.nba_api_adapter import NBAApiAdapter
    def forbidden(*args, **kwargs):
        raise AssertionError("transport is forbidden on the local screen path")
    monkeypatch.setattr(NBAApiAdapter, "__init__", forbidden)
    writer.start()
    try:
        yield factory
    finally:
        await writer.stop()
        await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("stale", [False, True])
async def test_persisted_scoreboard_freshness_and_dedup(maker, stale):
    now = datetime.now(timezone.utc) - timedelta(minutes=5 if stale else 0)
    args = {"game_date": "2026-10-06"}
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_scoreboard", args), kind="get_scoreboard",
            payload={"value": {"date_str": args["game_date"], "games": []}},
            source="reference", source_version="1", source_family="test", fetched_at=now,
            fresh_until=now + timedelta(seconds=60)))
    local = LocalStatsProvider(session_factory=maker)
    for _ in range(3):
        assert (await local.get_scoreboard(args["game_date"])).date_str == args["game_date"]
    async with maker() as session:
        assert await session.scalar(select(func.count(SyncJob.id))) == int(stale)


@pytest.mark.asyncio
async def test_missing_reads_merge_and_force_is_only_queue(maker):
    local = LocalStatsProvider(session_factory=maker)
    for _ in range(3):
        with pytest.raises(StatsServiceUnavailableError, match="ещё не сохранены"):
            await local.get_scoreboard("2026-10-06")
    await local.invalidate_scoreboard_cache("2026-10-06")
    async with maker() as session:
        assert await session.scalar(select(func.count(SyncJob.id))) == 1
        assert (await session.scalar(select(SyncJob))).state == "pending"


@pytest.mark.asyncio
async def test_retired_career_and_seasons_no_network_or_jobs(maker):
    async with maker() as session:
        session.add(Player(id=42, first_name="Historical", last_name="Player", full_name="Historical Player",
            is_active=False, gp_career=10, pts_career=123, reb_career=60, ast_career=30,
            fg_pct=.5, ft_pct=.8))
        for team, gp, pts in ((1, 4, 43), (2, 6, 80)):
            session.add(TeamSeasonAppearance(player_id=42, player_name="Historical Player",
                team_id=team, team_name="Club", team_tri="AA" if team == 1 else "BB",
                season="1995-96", season_type="Regular Season", games_played=gp, points=pts,
                source="reference", source_version="1", fetched_at=datetime.now(timezone.utc),
                coverage_status="partial"))
        await session.commit()
    local = LocalStatsProvider(session_factory=maker)
    assert not (await local.get_player_bio(42)).is_active
    career = await local.get_career_stats(42)
    assert career.pts_per_game == 12.3 and career.min_total is None and career.fg3_pct is None
    summary = (await local.get_seasons_list(42))[0]
    assert summary.pts_per_game == 12.3 and summary.gp == 10
    assert summary.is_traded and summary.traded_teams == ["AA", "BB"]
    detail = await local.get_season_detail(42, "1995-96")
    assert detail.pts_per_game == 12.3 and detail.ast_per_game is None and detail.fg3_pct is None
    async with maker() as session:
        assert await session.scalar(select(func.count(SyncJob.id))) == 0


@pytest.mark.asyncio
async def test_archival_rules_work_without_adapter(maker):
    local = LocalStatsProvider(session_factory=maker)
    assert (await local.get_playoffs_summary("1956-57")).season == "1956-57"
    assert await local.get_historical_all_nba("1995-96") == []
    assert await local.get_standings("2015-16") is None
    async with maker() as session:
        assert await session.scalar(select(func.count(SyncJob.id))) == 0


def test_persisted_career_uses_observed_totals_no_placeholder_three_points():
    raw = dict(GP=10, PTS=200, REB=50, AST=30, MIN=300, STL=None, BLK=None,
        FGM=70, FGA=140, FTM=60, FTA=80, FG3M=0, FG3A=0)
    record = dict(gp_career=10, pts_career=200, reb_career=50, ast_career=30,
        career_payload={"resultSets": [{"name": "CareerTotalsRegularSeason",
            "headers": list(raw), "rowSet": [list(raw.values())]}]})
    career = local_career_dto(record)
    assert career.min_per_game == 30 and career.fg_pct == .5 and career.ft_pct == .75
    assert career.fg3_pct is None and career.stl_per_game is None


@pytest.mark.asyncio
@pytest.mark.parametrize("game_id", [123, "002260001", "../../oops", "002260000x"])
async def test_invalid_game_ids_are_never_queued(maker, game_id):
    with pytest.raises(StatsServiceUnavailableError):
        await LocalStatsProvider(session_factory=maker).get_game_box_score(game_id)
    async with maker() as session:
        assert await session.scalar(select(func.count(SyncJob.id))) == 0
