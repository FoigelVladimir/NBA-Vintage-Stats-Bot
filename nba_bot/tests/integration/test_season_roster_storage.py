"""Season participation and roster snapshots survive sessions without invented data."""
from datetime import datetime, timezone

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from bot.database.base import Base
from bot.database.repositories.season_roster import SeasonRosterRepository
from bot.schemas.team import RosterPlayerDTO, TeamRosterSnapshotDTO, TeamSeasonAppearanceDTO


NOW = datetime(2026, 10, 6, tzinfo=timezone.utc)


def appearance(team_id: int, tri: str, *, season_type: str = "Regular Season", games: int = 5):
    return TeamSeasonAppearanceDTO(
        season="2022-23", season_type=season_type,
        team_id=team_id, team_name=tri, team_tri=tri,
        player_id=123, player_name="Sample Player", games_played=games,
        points=50, fgm=20, fga=40, ftm=10, fta=12,
        source="nba_api_playercareerstats", source_version="2026-10-06",
        fetched_at=NOW, coverage_status="partial",
    )


@pytest.mark.asyncio
async def test_two_team_split_idempotence_and_conflict():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        maker = async_sessionmaker(engine, expire_on_commit=False)
        async with maker() as session:
            repo = SeasonRosterRepository(session)
            two_teams = [appearance(1, "LAL", games=52), appearance(2, "LAC", games=21)]
            assert await repo.save_appearances(two_teams) == 2
            assert await repo.save_appearances(two_teams) == 0
            assert await repo.save_appearances([appearance(1, "LAL", season_type="Playoffs")]) == 1
            with pytest.raises(ValueError, match="duplicate participation"):
                await repo.save_appearances([two_teams[0], two_teams[0]])
            with pytest.raises(ValueError, match="conflicting source"):
                await repo.save_appearances([appearance(1, "LAL", games=53)])
        async with maker() as session:
            repo = SeasonRosterRepository(session)
            regular = await repo.get_player_teams(123, "2022-23")
            assert [(row.team_tri, row.games_played) for row in regular] == [("LAC", 21), ("LAL", 52)]
            assert sum(row.games_played for row in regular) == 73
            assert len(await repo.get_player_teams(123, "2022-23", "Playoffs")) == 1
            assert len(await repo.get_appearances(1, "2022-23")) == 1
    finally:
        await engine.dispose()


def test_total_row_is_not_a_team():
    with pytest.raises(ValueError, match="TOT"):
        appearance(1, "TOT")


@pytest.mark.asyncio
async def test_disputed_george_period_hidden_without_deleting_ed_or_source_rows():
    from sqlalchemy import func, select
    from bot.database.models import TeamSeasonAppearance
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        maker = async_sessionmaker(engine, expire_on_commit=False)
        async with maker() as session:
            repo = SeasonRosterRepository(session)
            def mikan(pid, name, team=1610612758, version="515"):
                return appearance(team, "ROC").model_copy(update={
                    "player_id": pid, "player_name": name, "season": "1950-51",
                    "source": "kaggle:eoinamoore/PlayerStatistics.csv", "source_version": version})
            await repo.save_appearances([mikan(600012, "George Mikan"),
                mikan(600012, "George Mikan", 1610612747), mikan(77590, "Ed Mikan")])
            from bot.database.repositories.sync import SyncRepository
            await SyncRepository(session).quarantine(issue_key='test-disputed-person-period',
                source='kaggle:eoinamoore/PlayerStatistics.csv', source_sha256='a'*64,
                evidence={'kind':'participation', 'player_id':600012, 'season':'1950-51',
                          'source_version':'515', 'reason':'Conflicting person identity'})
            assert [row.player_id for row in await repo.get_appearances(1610612758, "1950-51")] == [77590]
            assert await repo.get_player_teams(600012, "1950-51") == []
            assert await repo.get_player_season_appearances(600012) == []
            assert await repo.get_multi_team_player_ids([600012], "1950-51") == set()
            assert await session.scalar(select(func.count()).select_from(TeamSeasonAppearance)) == 3
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_dated_roster_snapshot_keeps_unplayed_player():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        maker = async_sessionmaker(engine, expire_on_commit=False)
        snapshot = TeamRosterSnapshotDTO(
            team_id=1, team_name="Los Angeles Lakers", team_tri="LAL",
            season="2026-27", season_type="Preseason", as_of=NOW,
            fetched_at=NOW, source="nba_api_commonteamroster", source_version="2026-10-06",
            coverage_status="complete", players=[RosterPlayerDTO(player_id=123, full_name="Sample Player")],
        )
        async with maker() as session:
            repo = SeasonRosterRepository(session)
            assert await repo.save_snapshot(snapshot) is True
            assert await repo.save_snapshot(snapshot) is False
            with pytest.raises(ValueError, match="conflicting roster"):
                await repo.save_snapshot(snapshot.model_copy(update={"players": []}))
        async with maker() as session:
            repo = SeasonRosterRepository(session)
            persisted = await repo.get_latest_snapshot(1, "2026-27", "Preseason")
            assert persisted is not None
            assert persisted.players[0].player_id == 123
            assert persisted.as_of == NOW
            assert await repo.get_appearances(1, "2026-27") == []
    finally:
        await engine.dispose()
