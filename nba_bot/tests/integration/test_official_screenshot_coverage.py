"""All seasons use saved source evidence, local reads and working navigation."""
import pytest
from bot.database.primary_history import rows, season_awards
from bot.services.local_stats_provider import LocalStatsProvider
from bot.archive.keyboards import get_archive_standings_kb, get_archive_playoffs_kb
from bot.presentation.grid_formatter import format_playoffs_summary_view
from bot.teams.handlers import format_standings_text


@pytest.mark.asyncio
@pytest.mark.parametrize('start', range(1946, 2026))
async def test_every_historical_season_source_to_provider_and_navigation(start):
    period = f'{start}-{(start+1)%100:02d}'
    provider = LocalStatsProvider()
    evidence = rows("SELECT record_key FROM guide_import_evidence WHERE section='standings' AND season=?", (period,))
    assert evidence, f'No dated official standings source for {period}'
    standings = await provider.get_standings(period)
    all_teams = standings.east + standings.west + standings.central + standings.unclassified
    assert len({team.team_id for team in all_teams}) == len(all_teams)
    assert len(all_teams) == len(evidence)
    assert standings.east and standings.west
    if start >= 1970:
        assert not standings.central
    if start >= 2004:
        assert len(standings.east) == len(standings.west) == 15
    if start == 1946:
        assert len(all_teams) == 11
        assert any(team.team_id < 0 for team in all_teams)
    if start == 1949:
        assert (len(standings.east), len(standings.central), len(standings.west)) == (6, 5, 6)
    keyboard = get_archive_standings_kb(period, east_count=len(standings.east),
        west_count=len(standings.west), central_count=len(standings.central))
    assert not any('1–0' in button.text for line in keyboard.inline_keyboard for button in line)
    bracket = await provider.get_playoffs_summary(period)
    assert bracket.series
    if start >= 1983:
        assert len(bracket.series) == 15
    if start == 1946:
        assert len(bracket.series) == 5
    assert '<pre>' in format_playoffs_summary_view(bracket, 'all')
    assert get_archive_playoffs_kb(period, all_season_series=bracket.series).inline_keyboard


@pytest.mark.asyncio
async def test_current_membership_renders_without_invented_results(monkeypatch, production_writer, test_session_maker):
    monkeypatch.setattr('bot.services.local_stats_provider.current_season', lambda: '2026-27')
    # Absence of accepted results is a test scenario, not a property of today's DB.
    standings = await LocalStatsProvider(session_factory=test_session_maker).get_standings('2026-27')
    assert len(standings.east) == len(standings.west) == 15
    assert standings.results_available is False
    assert all(team.wins is None and team.losses is None for team in standings.east + standings.west)
    text = format_standings_text('East', standings)
    assert 'None' not in text and '0-0' not in text
    assert 'Результаты текущего сезона ещё не подтверждены' in text


@pytest.mark.asyncio
async def test_announced_2026_honors_and_season_awards():
    provider = LocalStatsProvider()
    nba = await provider.get_historical_all_nba('2025-26')
    defense = await provider.get_all_defensive_team('2025-26')
    rookie = await provider.get_all_rookie_team('2025-26')
    assert [len(team.players) for team in nba] == [5, 5, 5]
    assert len(defense.first_team) == len(defense.second_team) == 5
    assert len(rookie.players) == len(rookie.second_team) == 5
    assert all(member.player_id > 0 for team in nba for member in team.players)
    awards = season_awards('2025-26')
    assert awards.coty and awards.scoring_leader
    assert awards.scoring_ppg == 33.5


@pytest.mark.asyncio
async def test_round_robin_keeps_played_and_cancelled_games_separate():
    bracket = await LocalStatsProvider().get_playoffs_summary('1953-54')
    assert len(bracket.series) == 3
    assert len(bracket.group_games) == 12
    assert sum(game.status == 'played' for game in bracket.group_games) == 11
    cancelled = [game for game in bracket.group_games if game.status == 'cancelled']
    assert len(cancelled) == 1
    assert cancelled[0].score_1 is None and cancelled[0].score_2 is None
    assert cancelled[0].group == 'Запад'
    text = format_playoffs_summary_view(bracket, 'group')
    assert 'Круговой этап' in text and 'отменён' in text
    assert 'Восток' in text and 'Запад' in text
    keyboard = get_archive_playoffs_kb('1953-54', all_season_series=bracket.series, has_group_games=True)
    assert any(':group:' in button.callback_data for line in keyboard.inline_keyboard for button in line)
