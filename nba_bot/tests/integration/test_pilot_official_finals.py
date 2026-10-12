import sqlite3
import pytest
from bot.database.session import get_database_file_path,get_session
from bot.database.primary_history import official_final,season_awards
from bot.database.repositories.archive import ArchiveRepository
from bot.analytics.rules.championships_history import get_player_championships
from bot.services.local_stats_provider import LocalStatsProvider


@pytest.mark.asyncio
async def test_every_official_final_reads_with_known_period_without_network(monkeypatch):
    import requests
    def denied(*args,**kwargs):
        raise AssertionError('official final attempted network')
    monkeypatch.setattr(requests.sessions.Session,'request',denied)
    provider=LocalStatsProvider()
    async with get_session() as session:
        repo=ArchiveRepository(session)
        for year in range(1946,2026):
            period=f'{year}-{(year+1)%100:02d}'
            source=official_final(period)
            assert source and source['source_sha256']
            card=await repo.get_season(period)
            assert card.champion_name==source['champion_name']
            assert card.finals_score==source['accepted_score']
            playoffs=await provider.get_playoffs_summary(period)
            assert any(s.round_name=='NBA Finals' for s in playoffs.series)


def test_1952_conflict_keeps_both_sources_and_reads_resolved_score():
    final=official_final('1951-52')
    assert final['score']=='4-1' and final['status']=='conflict'
    assert final['accepted_score']=='4-3'


def test_titles_require_final_evidence_not_regular_season_membership():
    with sqlite3.connect(get_database_file_path()) as db:
        # Either accepted archive evidence or an explicit official-guide player
        # photograph is required; regular-season participation proves neither.
        assert db.execute('''SELECT count(*) FROM historical_champion_rosters r
            WHERE NOT EXISTS (SELECT 1 FROM archive_champion_evidence e
                WHERE e.season=r.season AND e.player_id=r.player_id)
            AND NOT EXISTS (SELECT 1 FROM guide_import_evidence g
                WHERE g.section='champion_roster' AND g.season=r.season
                AND g.record_key=CAST(r.player_id AS TEXT)
                AND g.source_sha256 IS NOT NULL
                AND json_extract(g.values_json, '$[0]')=r.player_id
                AND json_extract(g.values_json, '$[2]')=r.team_id)
            AND NOT EXISTS (SELECT 1 FROM section_import_evidence e
                WHERE e.target_table='historical_champion_rosters'
                AND e.target_key=r.season || '|' || CAST(r.player_id AS TEXT)
                AND e.field='player_id' AND e.source_table='verified_champion_source'
                AND e.source_sha256 IS NOT NULL)''').fetchone()[0]==0
    assert get_player_championships(2544)==['2012','2013','2016','2020']
    assert get_player_championships(893)==['1991','1992','1993','1996','1997','1998']
    assert get_player_championships(-1)==[]


def test_new_2026_awards_read_in_the_general_season_path():
    result=season_awards('2025-26')
    assert result.mvp=='Shai Gilgeous-Alexander'
    assert result.finals_mvp=='Jalen Brunson'
    assert result.roty=='Cooper Flagg'
    assert result.dpoy=='Victor Wembanyama'
