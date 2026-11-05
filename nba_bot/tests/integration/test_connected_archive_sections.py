"""Positive regression checks against the connected primary SQLite snapshot."""
import sqlite3
from pathlib import Path
import pytest
from bot.database.session import get_database_file_path, get_session
from bot.database.repositories.archive import ArchiveRepository
from bot.database.repositories.season_roster import SeasonRosterRepository
from bot.services.local_stats_provider import LocalStatsProvider
from bot.database.primary_history import season_awards, team_identity
from bot.presentation.grid_formatter import format_standings_grid, format_all_star_summary_view
from bot.teams.handlers import format_team_stats_text
from bot.teams.keyboards import TeamNavCallback, get_team_roster_kb
from bot.services.screen_data_status import screen_reads, note_read, append_data_status
from tests.integration.test_primary_routing_contract import primary


def archive_rows(sql):
    path=get_database_file_path()
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as db:
        return db.execute(sql).fetchall()


def test_screenshot_metrics_and_draft_regressions():
    from bot.database.archive_read_repository import (get_player_season_detail,
        get_player_career_metric_inputs, get_player_archive_draft, get_player_archive_advanced)
    from bot.analytics.feature_extractor import FeatureExtractor
    stats = get_player_season_detail(2544, '2024-25')
    metrics = FeatureExtractor.extract_available_metrics(stats)
    assert all(getattr(metrics, name) is not None for name in ('true_shooting_pct',
        'effective_fg_pct','three_point_attempt_rate','free_throw_attempt_rate',
        'game_score','ast_to_tov_ratio'))
    career = get_player_career_metric_inputs(2544)
    career_metrics = FeatureExtractor.extract_available_metrics(career)
    assert career.season == 'Career' and career.tov_per_game > 0
    assert career_metrics.true_shooting_pct is not None
    assert career_metrics.game_score is not None
    assert get_player_archive_draft(2544) == '2003 · раунд 1 · общий пик 1'
    advanced = get_player_archive_advanced(2544, '2024-25')
    assert advanced and 0 < advanced.usg_pct < 1
    assert get_player_career_metric_inputs(-1) is None


@pytest.mark.asyncio
async def test_all_2008_rounds_are_visible_and_clubs_named():
    from bot.presentation.playoff_stage import describe_stage
    summary = await LocalStatsProvider().get_playoffs_summary('2007-08')
    counts = {}
    for series in summary.series:
        key = describe_stage(series.round_name, '2007-08').key
        counts[key] = counts.get(key, 0) + 1
    assert counts == {'round1':8,'semis':4,'conf_finals':2,'finals':1}
    async with get_session() as session:
        clubs = await SeasonRosterRepository(session).get_season_clubs([1627824], '2025-26')
    assert len(clubs[1627824]) >= 2


@pytest.mark.asyncio
async def test_career_comparison_has_metrics_without_current_advanced_request(monkeypatch, production_writer):
    from bot.services.official_analytics_service import OfficialAnalyticsService
    provider = LocalStatsProvider()
    read_advanced = provider.get_advanced_stats
    async def denied(*args, **kwargs):
        assert kwargs.get('season') == 'Career', 'Career comparison requested current advanced data'
        return await read_advanced(*args, **kwargs)
    monkeypatch.setattr(provider, 'get_advanced_stats', denied)
    result = await OfficialAnalyticsService(provider).build_compare_payload(2544,1629029,compare_mode='career')
    for item in (result.player_1, result.player_2):
        assert item.official_metrics.true_shooting_pct is not None
        assert item.official_metrics.game_score is not None
        assert item.tov is not None


@pytest.mark.asyncio
async def test_archive_draft_enriches_even_an_existing_bio_snapshot(monkeypatch):
    from bot.schemas.stats import PlayerBioDTO
    provider = LocalStatsProvider()
    async def cached(*args, **kwargs):
        return PlayerBioDTO(player_id=2544,name='LeBron James',draft='Нет данных',photo_url='https://cdn.nba.com/test.png')
    monkeypatch.setattr(provider, '_read', cached)
    assert (await provider.get_player_bio(2544)).draft == '2003 · раунд 1 · общий пик 1'


@pytest.mark.asyncio
async def test_combined_early_epoch_contains_all_covered_seasons():
    async with get_session() as session:
        found=await ArchiveRepository(session).get_by_decade('1950s & 40s')
    assert {r.season_id for r in found} == {f'{y}-{(y+1)%100:02d}' for y in range(1946,1960)}


@pytest.mark.asyncio
async def test_all_imported_sections_read_and_render_without_network(monkeypatch):
    import requests
    def denied(*args,**kwargs): raise AssertionError('Historical reads attempted network')
    monkeypatch.setattr(requests.sessions.Session,'request',denied)
    provider=LocalStatsProvider()
    seasons=[r[0] for r in archive_rows('SELECT season_id FROM season_archives')]
    assert len(seasons)==80
    for year in seasons:
        for team in await provider.get_historical_all_nba(year):
            assert team.players
        defense=await provider.get_all_defensive_team(year)
        rookie=await provider.get_all_rookie_team(year)
        star=await provider.get_all_star_game_summary(year)
        text=format_all_star_summary_view(star,year)
        assert 'None' not in text and 'обработке' not in text
        standings=await provider.get_standings(year)
        if standings:
            text=format_standings_grid(standings.east+standings.west+standings.unclassified)
            assert 'None' not in text
        for item in await provider.get_league_team_ratings(year):
            assert 'None' not in format_team_stats_text(item.team_name,item)
        await provider.get_playoffs_summary(year)


@pytest.mark.asyncio
async def test_2016_sections_and_brooklyn_history_are_present():
    provider=LocalStatsProvider()
    teams=await provider.get_historical_all_nba('2015-16')
    assert len(teams)==3 and sum(len(t.players) for t in teams)==15
    assert season_awards('2015-16').mvp=='Stephen Curry'
    ratings=await provider.get_league_team_ratings('2015-16')
    assert len(ratings)==30
    assert any(t.team_id==1610612751 for t in ratings)
    identity=team_identity(1610612751,'2015-16')
    assert identity['team_name']=='Brooklyn Nets'
    async with get_session() as session:
        entries=await SeasonRosterRepository(session).get_appearances(1610612751,'2015-16')
    assert len(entries)>10
    finals=await provider.get_playoffs_summary('2015-16')
    assert any(s.winner=='CLE' and s.score=='4-3' for s in finals.series)


def test_unknown_all_star_starter_status_is_not_reserve_status():
    from bot.database.primary_history import all_star
    star=all_star('2015-16')
    assert star.status=='played'  # Official guide now supplies the match result.
    assert (star.team_1_score, star.team_2_score) == (196, 173)
    assert sum(len(r.selections) for r in star.rosters.values())>20
    assert all(not r.reserves and not r.starters for r in star.rosters.values())


def test_2026_all_star_results_do_not_include_rising_stars():
    from bot.database.primary_history import all_star
    star=all_star('2025-26')
    assert (star.team_1_score,star.team_2_score)==(21,47)
    assert len(archive_rows("SELECT game_id FROM archive_all_star_results WHERE season='2025-26'"))==4
    assert 'Rising Stars' not in star.tournament_bracket
    assert star.mvp_name=='Anthony Edwards'


@pytest.mark.asyncio
async def test_unlabelled_terminal_finals_and_pandemic_season_are_recovered():
    provider=LocalStatsProvider()
    finals=await provider.get_playoffs_summary('1995-96')
    assert any(s.round_name=='NBA Finals' and s.winner=='CHI' and s.score=='4-2' for s in finals.series)
    finals=await provider.get_playoffs_summary('2019-20')
    assert any(s.round_name=='NBA Finals' and s.winner=='LAL' and s.score=='4-2' for s in finals.series)
    from bot.database.primary_history import game_log
    games=game_log(2544,'2019-20','Playoffs',limit=5)
    assert games[0].game_date=='2020-10-11'
    assert all(g.game_date>='2020-01-01' and g.game_date<'2021-01-01' for g in games)


def test_queue_footer_requires_actual_pending_job():
    token=screen_reads.set(())
    try:
        note_read(unavailable=True)
        assert 'очереди' not in append_data_status('Нет данных')
        note_read(unavailable=True,queued=True)
        assert 'очереди' not in append_data_status('Нет данных')
        assert screen_reads.get()[-1][3] is True
    finally: screen_reads.reset(token)


def test_historical_team_pagination_preserves_season():
    from bot.schemas.team import RosterPlayerDTO
    kb=get_team_roster_kb(1610612751,[RosterPlayerDTO(player_id=i,full_name=f'Player {i}') for i in range(1,15)],
        season='2015-16',action='season_players')
    callbacks=[TeamNavCallback.unpack(b.callback_data) for row in kb.inline_keyboard for b in row if b.callback_data.startswith('team:season_players:')]
    assert callbacks and all(c.season=='2015-16' for c in callbacks)
    assert all(len(b.callback_data.encode())<=64 for row in kb.inline_keyboard for b in row)
    old=TeamNavCallback.unpack('team:card:1610612751:East:1')
    assert old.team_id==1610612751 and old.season is None


def test_all_materialized_rows_have_evidence_and_unknown_rank_stays_null():
    for table in ['team_season_appearances','historical_honors_rosters','team_ratings','historical_playoffs_series']:
        assert archive_rows(f"SELECT count(*) FROM section_import_evidence WHERE target_table='{table}'")[0][0]>0
    assert archive_rows('SELECT count(*) FROM historical_standings WHERE rank IS NOT NULL')[0][0]==0
    assert archive_rows('PRAGMA foreign_key_check')==[]


@pytest.mark.asyncio
async def test_current_team_card_reads_saved_standings_without_transport(primary,monkeypatch):
    from contextlib import asynccontextmanager
    from datetime import datetime,timezone
    from bot.database.models import Team
    from bot.database.repositories.team import TeamRepository
    from bot.database.repositories.sync import SyncRepository
    from bot.schemas.sync import SnapshotInput
    from bot.services.local_stats_provider import current_season,request_key
    from bot.teams.handlers import callback_team_card
    from tests.conftest import create_mock_callback
    maker,provider=primary
    monkeypatch.setattr('bot.teams.handlers.stats_provider',provider)
    @asynccontextmanager
    async def local_session():
        async with maker() as session: yield session
    monkeypatch.setattr('bot.database.session.get_session',local_session)
    body={'season':current_season(),'east':[{'team_id':1610612738,'team_name':'Boston Celtics','abbreviation':'BOS',
            'conference':'East','rank':1,'wins':52,'losses':14,'win_pct':52/66,'streak':'W5'}],'west':[]}
    async with maker() as session:
        session.add(Team(id=1610612738,full_name='Boston Celtics',abbreviation='BOS',conference='East',division='Atlantic'))
        await session.commit()
        await SyncRepository(session).publish(SnapshotInput(data_key=request_key('get_standings',{'season':current_season()}),kind='get_standings',
            payload={'value':body},source='test_verified',source_version='1',source_family='test',fetched_at=datetime.now(timezone.utc)))
        data=TeamNavCallback(action='card',team_id=1610612738,conference='East')
        cb=create_mock_callback(data.pack())
        await callback_team_card(cb,data,TeamRepository(session))
        text=cb.message.edit_text.call_args.kwargs['text']
        assert '#1 на Востоке' in text and '52-14' in text and 'W5' in text


@pytest.mark.asyncio
async def test_current_metadata_is_persisted_with_proof_but_history_cannot_replace_it(primary):
    from datetime import datetime,timezone
    from bot.database.models import Team
    from bot.database.team_metadata import publish_standings_metadata
    from bot.schemas.sync import SnapshotInput
    from bot.services.local_stats_provider import current_season
    maker,_=primary
    body={'season':current_season(),'east':[{'team_id':1610612738,'conference':'East','division':'Atlantic'}]}
    observation=SnapshotInput(data_key='metadata-test',kind='get_standings',payload={'value':body,'responses':[{'sha256':'proof'}]},
        source='official',source_version='1',source_family='nba',fetched_at=datetime.now(timezone.utc))
    async with maker() as session:
        session.add(Team(id=1610612738,full_name='Boston Celtics',abbreviation='BOS',conference='',division=''))
        await session.commit()
        await publish_standings_metadata(session,observation)
        session.expire_all()
        team=await session.get(Team,1610612738)
        assert team.conference=='East' and team.division=='Atlantic'
        old=observation.model_copy(update={'payload':{'value':{'season':'2015-16','west':[{'team_id':1610612738,'conference':'West'}]}}})
        await publish_standings_metadata(session,old)
        session.expire_all()
        assert (await session.get(Team,1610612738)).conference=='East'


@pytest.mark.asyncio
@pytest.mark.parametrize('fail_evidence', [False, True])
async def test_standings_metadata_batch_is_bounded_and_atomic(primary, fail_evidence):
    from datetime import datetime, timezone
    from sqlalchemy import event, text
    from bot.database.models import Team
    from bot.database.team_metadata import publish_standings_metadata
    from bot.schemas.sync import SnapshotInput
    from bot.schemas.operations import current_season

    maker, _ = primary
    teams = [{'team_id': i, 'conference': 'East' if i < 16 else 'West',
              'division': 'Atlantic' if i < 16 else 'Pacific'} for i in range(1, 31)]
    observation = SnapshotInput(
        data_key='metadata-batch-test', kind='get_standings', source='official',
        source_version='1', source_family='nba', fetched_at=datetime.now(timezone.utc),
        payload={'value': {'season': current_season(), 'east': teams[:15], 'west': teams[15:]},
                 'responses': [{'sha256': 'batch-proof'}]},
    )
    async with maker() as session:
        session.add_all([Team(id=row['team_id'], full_name=f"Club {row['team_id']}",
                              abbreviation=str(row['team_id']), conference='', division='')
                         for row in teams])
        await session.commit()
        calls = []

        def record(connection, cursor, statement, parameters, context, executemany):
            calls.append((statement, executemany))
            if fail_evidence and statement.startswith('INSERT OR REPLACE'):
                raise RuntimeError('injected evidence failure')

        engine = session.bind.sync_engine
        event.listen(engine, 'before_cursor_execute', record)
        try:
            if fail_evidence:
                with pytest.raises(RuntimeError, match='injected evidence failure'):
                    await publish_standings_metadata(session, observation)
            else:
                await publish_standings_metadata(session, observation)
        finally:
            event.remove(engine, 'before_cursor_execute', record)
        # 30 teams/60 fields still use four driver calls, all in one transaction.
        assert len(calls) == 4
        assert all(many for _, many in calls[1:])
        session.expire_all()
        for row in teams:
            team = await session.get(Team, row['team_id'])
            assert team.conference == ('' if fail_evidence else row['conference'])
            assert team.division == ('' if fail_evidence else row['division'])
        if not fail_evidence:
            records = (await session.execute(text(
                'SELECT value,source,source_hashes,fetched_at FROM current_team_metadata_evidence'
            ))).all()
            assert len(records) == 60
            assert all(r.source == 'official' and 'batch-proof' in r.source_hashes
                       and r.fetched_at == observation.fetched_at.isoformat() for r in records)
