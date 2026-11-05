"""General archive mechanisms, tested on the isolated primary snapshot."""
import sqlite3

import pytest
from bot.database.archive_read_repository import get_archive_draft, get_player_on_off
from bot.database.primary_history import season_awards
from bot.database.session import get_database_file_path
from bot.players.handlers import format_full_season_detail, season_report_pages
from bot.presentation.grid_formatter import (
    format_game_log_header,
    format_head_to_head_screen,
)
from bot.services.local_stats_provider import LocalStatsProvider
from bot.services.official_analytics_service import OfficialAnalyticsService


def test_historical_draft_identity_and_unknown_numbers():
    draft=get_archive_draft(1947)
    assert len(draft.picks)==78
    assert all(p.player_id is not None for p in draft.picks)
    assert any(p.player_id<0 for p in draft.picks)
    assert [p.round_pick for p in draft.picks if p.round_num==1]==list(range(1,11))
    assert all(p.overall_pick is None for p in draft.picks if p.round_num==8)


@pytest.mark.parametrize('season,tri,count',[('1946-47','CHS',16),('1984-85','BOS',13)])
@pytest.mark.asyncio
async def test_source_rosters_have_no_unresolved_members(season,tri,count):
    provider = LocalStatsProvider()
    with sqlite3.connect(get_database_file_path()) as db:
        assert db.execute("SELECT count(*) FROM team_season_appearances WHERE season=? AND team_tri=? AND season_type='Regular Season'",(season,tri)).fetchone()[0]==count
        ids = [row[0] for row in db.execute("SELECT player_id FROM team_season_appearances WHERE season=? AND team_tri=?",(season,tri))]
    # An archive card is valid without membership in today's NBA catalogue.
    for pid in ids:
        bio = await provider.get_player_bio(pid)
        assert bio.player_id == pid and bio.name


@pytest.mark.parametrize('player,season',[(2544,'2024-25'),(1629029,'2023-24'),(201939,'2015-16')])
def test_on_off_is_explicit_and_period_specific(player,season):
    data=get_player_on_off(player,season)
    assert data and data['on_off_differential']==pytest.approx(data['on_court_net_rating']-data['off_court_net_rating'])
    assert get_player_on_off(player,'Career')=={}


@pytest.mark.asyncio
async def test_season_benchmarks_and_comparison_preserve_periods(production_writer):
    await _check_season_benchmarks()


async def _check_season_benchmarks():
    provider=LocalStatsProvider()
    stats=await provider.get_season_detail(2544,'2024-25')
    advanced=await provider.get_advanced_stats(2544,season='2024-25')
    bio=await provider.get_player_bio(2544)
    text=format_full_season_detail(bio,stats,advanced)
    assert 'лига:' in text and 'SF:' in text
    assert stats.benchmarks['TS%']['league']==pytest.approx(.5761895378581693)
    assert advanced.on_off_differential==-5.3
    assert all(len(page)<=3500 for page in season_report_pages(text))
    payload=await OfficialAnalyticsService(provider).build_compare_payload(2544,1629029,compare_mode='season',season1='2024-25',season2='2023-24')
    screen=format_head_to_head_screen(payload)
    assert 'Лига' in screen and payload.player_1.season=='2024-25' and payload.player_2.season=='2023-24'
    assert len(screen)<=4096


def test_long_game_names_never_lose_opponent():
    assert 'Oklahoma City Thunder' in format_game_log_header('2026-05-11','Los Angeles Lakers vs. Oklahoma City Thunder','L')
    assert 'Okl' in format_game_log_header('2026-05-11','Los Angeles Lakers vs. Okl','L')


def test_early_awards_do_not_create_later_awards():
    awards=season_awards('1954-55')
    assert awards.roty=='Bob Pettit' and awards.all_star_mvp=='Bill Sharman'
    assert awards.mvp is None and awards.finals_mvp is None and awards.coty is None


@pytest.mark.asyncio
async def test_all_archived_draft_cards_can_be_read_without_api():
    provider=LocalStatsProvider()
    for pick in get_archive_draft(1947).picks:
        if pick.player_id<0:
            bio=await provider.get_player_bio(pick.player_id)
            assert bio.name and bio.is_active is not True and bio.photo_url==''
