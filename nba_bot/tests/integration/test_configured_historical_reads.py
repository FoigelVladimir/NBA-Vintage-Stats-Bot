"""Repository and sync compatibility paths read the same explicitly configured file."""
from datetime import datetime, timezone
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
import pytest
from bot.database.base import Base
from bot.database.models import HistoricalDraftPick, HistoricalPlayoffSeries, HistoricalStanding, Player
from bot.database.historical_reads import HistoricalReader, read_rows
from bot.analytics.rules.draft_history import get_historical_draft
from bot.analytics.rules.playoffs_history import build_playoffs_summary
from bot.analytics.rules.standings_history import get_historical_standings
from bot.services.nba_api_adapter import NBAApiAdapter
from bot.services.local_stats_provider import LocalStatsProvider


async def test_alternative_database_and_priority(tmp_path, monkeypatch):
    path = tmp_path / "alternative archive.db"
    sync = create_engine("sqlite:///" + str(path))
    Base.metadata.create_all(sync)
    with sync.begin() as connection:
        connection.execute(HistoricalDraftPick.__table__.insert(), [dict(season="2030-31", draft_year=2030,
            overall_pick=i, round_num=1, team_id=1, team_name="Fixture", team_tri="FIX",
            player_id=i, player_name=f"Pick fixture {i}", organization="College") for i in range(1, 11)])
        connection.execute(HistoricalStanding.__table__.insert(), dict(season="2030-31", conference="East",
            rank=1, team_id=1, team_name="Fixture", abbreviation="FIX", wins=0, losses=2, win_pct=0,
            games_back="0", streak="L2", l10="0-2", points_pg=None, opp_points_pg=100))
        connection.execute(HistoricalPlayoffSeries.__table__.insert(), dict(season="2030-31", round_slug="finals",
            round_name="Finals", round_order=1, team_home_tri="FIX", team_away_tri="OTH", score="4-0", winner_tri="FIX"))
        connection.execute(Player.__table__.insert(), dict(id=987654, full_name="Fixture Player",
            first_name="Fixture", last_name="Player", is_active=False, gp_career=10, pts_career=0, reb_career=0, ast_career=0, fg_pct=0,
            ft_pct=None, height="6-8", weight="220", position="F"))
    monkeypatch.setattr("bot.database.session.engine", sync)
    engine = create_async_engine("sqlite+aiosqlite:///" + str(path))
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            reader = HistoricalReader(session)
            assert (await reader.draft("2030-31")) == get_historical_draft("2030-31")
            assert (await reader.standings("2030-31")) == get_historical_standings("2030-31")
            assert (await reader.playoffs("2030-31", "Fixture", "Other", "4-0")) == build_playoffs_summary("2030-31", "Fixture", "Other", "4-0")
            row = await reader.player(987654)
            assert row == NBAApiAdapter._get_local_player_row(987654)
            assert row["fg_pct"] == 0 and row["ft_pct"] is None
            # Curated and repaired records keep their priority even with contradictory input.
            assert get_historical_draft("2024-25", rows=[{}]) == get_historical_draft("2024-25", rows=[])
            assert get_historical_standings("2024-25", rows=[{}]) == get_historical_standings("2024-25", rows=[])
            assert build_playoffs_summary("1995-96", "Bulls", "Sonics", "4-2", rows=[{}]) == build_playoffs_summary("1995-96", "Bulls", "Sonics", "4-2", rows=[])
        local = LocalStatsProvider(session_factory=factory)
        monkeypatch.setattr("bot.services.local_stats_provider.current_season", lambda: "2031-32")
        assert (await local.get_draft_history("2030-31")).picks[0].player_name == "Pick fixture 1"
        assert (await local.get_standings("2030-31")).east[0].wins == 0
        assert (await local.get_player_bio(987654)).name == "Fixture Player"
        assert (await local.get_career_stats(987654)).fg_pct == 0
    finally:
        await engine.dispose()
        sync.dispose()


def test_missing_database_read_does_not_create_file(tmp_path, monkeypatch):
    path = tmp_path / "missing.db"
    engine = create_engine("sqlite:///" + str(path))
    monkeypatch.setattr("bot.database.session.engine", engine)
    assert read_rows("SELECT * FROM players") == []
    assert not path.exists()
    engine.dispose()


@pytest.mark.parametrize("date,expected", [("2027-06-30", "2026-27"), ("2027-07-01", "2027-28")])
def test_season_transition(date, expected):
    from bot.utils.season import current_season
    assert current_season(datetime.fromisoformat(date).replace(tzinfo=timezone.utc)) == expected
