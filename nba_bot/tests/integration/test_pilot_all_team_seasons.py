"""All materialized historical team seasons read locally, not just screenshot examples."""
import sqlite3
import pytest
from bot.database.session import get_database_file_path
from bot.services.local_stats_provider import LocalStatsProvider
from bot.teams.handlers import format_team_stats_text


@pytest.mark.asyncio
async def test_every_materialized_team_season_reads_without_network_or_queue(monkeypatch):
    import requests
    def denied(*args,**kwargs):
        raise AssertionError('historical team query attempted network')
    monkeypatch.setattr(requests.sessions.Session,'request',denied)
    with sqlite3.connect(get_database_file_path()) as db:
        pairs=db.execute('SELECT DISTINCT team_id,season FROM team_ratings ORDER BY season,team_id').fetchall()
        jobs_before=db.execute('SELECT count(*) FROM sync_jobs').fetchone()[0]
    assert len(pairs)>1600
    provider=LocalStatsProvider()
    for ident,season in pairs:
        stats=await provider.get_team_stats(ident,season)
        assert stats is not None, (ident,season)
        rendered=format_team_stats_text(stats.team_name,stats)
        assert 'None' not in rendered, (ident,season)
        assert stats.season==season, (ident,season,stats.season)
    with sqlite3.connect(get_database_file_path()) as db:
        assert db.execute('SELECT count(*) FROM sync_jobs').fetchone()[0]==jobs_before
