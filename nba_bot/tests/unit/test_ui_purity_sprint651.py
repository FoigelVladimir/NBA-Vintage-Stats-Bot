"""Unit tests for Sprint 6.5.1: UI/UX Hardening (All-NBA purity, paginated standings & bracket rounds)."""
from unittest.mock import AsyncMock

import pytest
from tests.fixtures.archive_contract import assert_saved_all_star_identity, assert_saved_honor_identity
from bot.analytics.rules.playoffs_history import (
    build_playoffs_summary,
    resolve_team_tricode,
)
from bot.handlers.archive import (
    callback_archive_all_nba,
    callback_archive_standings,
)
from bot.keyboards.archive import (
    ArchiveNavCallback,
    ArchivePlayoffsCallback,
    ArchiveStandingsCallback,
    get_all_nba_kb,
    get_archive_playoffs_kb,
    get_archive_standings_kb,
)
from bot.presentation.grid_formatter import format_playoffs_summary_view
from bot.schemas.archive import (
    AllNBAPlayerDTO,
    AllNBATeamDTO,
    SeasonPlayoffsSummaryDTO,
)
from bot.schemas.team import (
    LeagueStandingsDTO,
    TeamStandingEntryDTO,
)
from tests.conftest import create_mock_callback
from tests.fixtures.seed_all_nba_data import build_default_all_nba


def test_all_nba_mock_players_completely_absent():
    """Verify that build_default_all_nba does NOT return dummy mock players and curated datasets are pure."""
    from tests.fixtures.seed_all_nba_data import CURATED_ALL_NBA, CURATED_ALL_STAR

    # For a non-existent historical season, build_default_all_nba returns empty list
    res = build_default_all_nba("1920-21")
    assert res == []

    # For 1948-49, it returns pure authentic rosters without mocks
    teams_1949 = build_default_all_nba("1948-49")
    assert len(teams_1949) == 2
    for team in teams_1949:
        assert len(team.players) == 5
        for p in team.players:
            assert "all-nba" not in p.full_name.lower()
            assert_saved_honor_identity(p)
            # Unresolved source identities stay visible; their ID is not invented.

    # Verify curated All-NBA teams have real players without mock strings
    for season_id, teams in CURATED_ALL_NBA.items():
        assert len(teams) >= 2, f"Season {season_id} should have at least 1st and 2nd team"
        for team in teams:
            assert len(team.players) == 5, f"Team {team.team_number} in {season_id} should have 5 players"
            for p in team.players:
                assert "all-nba" not in p.full_name.lower()
                assert_saved_honor_identity(p)

    # Verify curated All-Star summaries have real rosters
    for season_id, summary in CURATED_ALL_STAR.items():
        assert summary.rosters is not None, f"Season {season_id} should have rosters"
        for conf_name, players in summary.rosters.items():
            assert len(players) >= 5, f"Conference {conf_name} in {season_id} should have at least 5 players"
            for p in players:
                assert "all-star" not in p.full_name.lower()
                assert_saved_all_star_identity(p)


def test_get_all_nba_kb_filters_mock_players_and_hides_player_buttons_when_empty():
    """Verify that get_all_nba_kb filters out mock dummy players and only returns navigation buttons when empty."""
    dummy_player = AllNBAPlayerDTO(player_id=999, full_name="All-NBA Guard 1", position="G", team_abbreviation="NBA")
    dummy_team = AllNBATeamDTO(season="2020-21", team_number=1, players=[dummy_player])

    kb = get_all_nba_kb(season_id="2020-21", teams=[dummy_team], decade="2020s")
    buttons = [btn for row in kb.inline_keyboard for btn in row]

    # No player buttons should exist
    assert not any("All-NBA Guard" in b.text for b in buttons)
    assert not any("👤" in b.text or "🥇" in b.text for b in buttons)

    # Only season card and main menu buttons
    assert len(kb.inline_keyboard) == 1
    assert any("В карточку сезона" in b.text for b in buttons)
    assert any("Главное меню" in b.text for b in buttons)


@pytest.mark.asyncio
async def test_callback_archive_all_nba_shows_notice_when_empty(monkeypatch):
    """Verify that callback_archive_all_nba and callback_archive_all_star display historical notices appropriately."""
    from bot.handlers import archive as archive_handler
    from bot.handlers.archive import callback_archive_all_star

    dummy_player = AllNBAPlayerDTO(player_id=999, full_name="All-NBA Guard 1", position="G", team_abbreviation="NBA")
    dummy_team = AllNBATeamDTO(season="1950-51", team_number=1, players=[dummy_player])

    mock_provider = AsyncMock()
    mock_provider.get_historical_all_nba = AsyncMock(return_value=[dummy_team])
    archive_handler.set_archive_stats_provider(mock_provider)

    cb = create_mock_callback(ArchiveNavCallback(action="all_nba", season_id="1950-51", decade="1950s & 40s").pack())
    cb_data = ArchiveNavCallback(action="all_nba", season_id="1950-51", decade="1950s & 40s")

    await callback_archive_all_nba(cb, cb_data)

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""

    assert "нет записей символических сборных" in sent_text
    assert "находятся в обработке" not in sent_text
    assert "All-NBA Guard" not in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    btn_texts = [btn.text for row in markup.inline_keyboard for btn in row]
    assert not any("All-NBA Guard" in t for t in btn_texts)

    # Test pre-1951 All-Star Game league rule notice
    cb_pre = create_mock_callback(ArchiveNavCallback(action="all_star", season_id="1948-49", decade="1950s & 40s").pack())
    cb_data_pre = ArchiveNavCallback(action="all_star", season_id="1948-49", decade="1950s & 40s")
    await callback_archive_all_star(cb_pre, cb_data_pre)
    edit_mock_pre = cb_pre.message.edit_text if cb_pre.message.edit_text.called else cb_pre.message.edit_caption
    sent_pre = edit_mock_pre.call_args.kwargs.get("text") or edit_mock_pre.call_args.kwargs.get("caption") or ""
    assert "не проводился" in sent_pre
    assert "2 марта 1951" in sent_pre
    assert "0 : 0" not in sent_pre

    # Test 1998-99 Lockout All-Star Game league rule notice
    cb_lock = create_mock_callback(ArchiveNavCallback(action="all_star", season_id="1998-99", decade="1990s").pack())
    cb_data_lock = ArchiveNavCallback(action="all_star", season_id="1998-99", decade="1990s")
    await callback_archive_all_star(cb_lock, cb_data_lock)
    edit_mock_lock = cb_lock.message.edit_text if cb_lock.message.edit_text.called else cb_lock.message.edit_caption
    sent_lock = edit_mock_lock.call_args.kwargs.get("text") or edit_mock_lock.call_args.kwargs.get("caption") or ""
    assert "отменен" in sent_lock
    assert "локаут" in sent_lock
    assert "0 : 0" not in sent_lock


def test_archive_standings_callback_schema_and_packing():
    """Verify ArchiveStandingsCallback serializes and deserializes properly."""
    cb = ArchiveStandingsCallback(season_id="2023-24", conf="West", decade="2020s")
    packed = cb.pack()
    assert "arch_stnd" in packed
    unpacked = ArchiveStandingsCallback.unpack(packed)
    assert unpacked.season_id == "2023-24"
    assert unpacked.conf == "West"
    assert unpacked.decade == "2020s"


def test_archive_standings_keyboard_conference_toggle():
    """Verify get_archive_standings_kb highlights selected conference."""
    kb_east = get_archive_standings_kb(season_id="1995-96", conf="East", decade="1990s")
    texts_east = [b.text for row in kb_east.inline_keyboard for b in row]
    assert any("🔹 Восток (15 команд)" in t for t in texts_east)
    assert any(t == "Запад (15 команд)" for t in texts_east)

    kb_west = get_archive_standings_kb(season_id="1995-96", conf="West", decade="1990s")
    texts_west = [b.text for row in kb_west.inline_keyboard for b in row]
    assert any("🔸 Запад (15 команд)" in t for t in texts_west)
    assert any(t == "Восток (15 команд)" for t in texts_west)


@pytest.mark.asyncio
async def test_callback_archive_standings_full_15_teams_east(monkeypatch):
    """Verify that callback_archive_standings displays all 15 teams of Eastern conference."""
    from bot.handlers import archive as archive_handler

    east_teams = [
        TeamStandingEntryDTO(team_id=100 + i, conference="East", rank=i, team_name=f"East Team {i}", abbreviation=f"E{i:02d}", wins=60 - 2 * i, losses=22 + 2 * i, win_pct=0.6, games_back=i * 2.0, streak="W1")
        for i in range(1, 16)
    ]
    west_teams = [
        TeamStandingEntryDTO(team_id=200 + i, conference="West", rank=i, team_name=f"West Team {i}", abbreviation=f"W{i:02d}", wins=58 - 2 * i, losses=24 + 2 * i, win_pct=0.58, games_back=i * 2.0, streak="L1")
        for i in range(1, 16)
    ]

    mock_provider = AsyncMock()
    mock_provider.get_standings = AsyncMock(return_value=LeagueStandingsDTO(season="2017-18", east=east_teams, west=west_teams))
    archive_handler.set_archive_stats_provider(mock_provider)

    cb = create_mock_callback(ArchiveStandingsCallback(season_id="2017-18", conf="East", decade="2010s").pack())
    cb_data = ArchiveStandingsCallback(season_id="2017-18", conf="East", decade="2010s")

    await callback_archive_standings(cb, cb_data)

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""

    assert "Восточная конференция · 15 команд" in sent_text
    # Verify all 15 teams are in text (including 9-15)
    for i in range(1, 16):
        assert f"E{i:02d}" in sent_text
    # And West teams are not in this message
    assert "W01" not in sent_text


@pytest.mark.asyncio
async def test_callback_archive_standings_full_15_teams_west(monkeypatch):
    """Verify that callback_archive_standings displays all 15 teams of Western conference."""
    from bot.handlers import archive as archive_handler

    east_teams = [
        TeamStandingEntryDTO(team_id=100 + i, conference="East", rank=i, team_name=f"East Team {i}", abbreviation=f"E{i:02d}", wins=60 - 2 * i, losses=22 + 2 * i, win_pct=0.6, games_back=i * 2.0, streak="W1")
        for i in range(1, 16)
    ]
    west_teams = [
        TeamStandingEntryDTO(team_id=200 + i, conference="West", rank=i, team_name=f"West Team {i}", abbreviation=f"W{i:02d}", wins=58 - 2 * i, losses=24 + 2 * i, win_pct=0.58, games_back=i * 2.0, streak="L1")
        for i in range(1, 16)
    ]

    mock_provider = AsyncMock()
    mock_provider.get_standings = AsyncMock(return_value=LeagueStandingsDTO(season="2017-18", east=east_teams, west=west_teams))
    archive_handler.set_archive_stats_provider(mock_provider)

    cb = create_mock_callback(ArchiveStandingsCallback(season_id="2017-18", conf="West", decade="2010s").pack())
    cb_data = ArchiveStandingsCallback(season_id="2017-18", conf="West", decade="2010s")

    await callback_archive_standings(cb, cb_data)

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""

    assert "Западная конференция · 15 команд" in sent_text
    # Verify all 15 West teams are present
    for i in range(1, 16):
        assert f"W{i:02d}" in sent_text
    assert "E01" not in sent_text


@pytest.mark.asyncio
async def test_callback_archive_standings_default_champion_conference(monkeypatch):
    """Verify that default conference resolution selects West for GSW champion (2017-18)."""
    from bot.handlers import archive as archive_handler

    west_teams = [
        TeamStandingEntryDTO(team_id=1610612745, conference="West", rank=1, team_name="Houston Rockets", abbreviation="HOU", wins=65, losses=17, win_pct=0.793, games_back=0.0, streak="W1"),
        TeamStandingEntryDTO(team_id=1610612744, conference="West", rank=2, team_name="Golden State Warriors", abbreviation="GSW", wins=58, losses=24, win_pct=0.707, games_back=7.0, streak="W2"),
    ]
    east_teams = [
        TeamStandingEntryDTO(team_id=1610612761, conference="East", rank=1, team_name="Toronto Raptors", abbreviation="TOR", wins=59, losses=23, win_pct=0.720, games_back=0.0, streak="W1"),
        TeamStandingEntryDTO(team_id=1610612739, conference="East", rank=4, team_name="Cleveland Cavaliers", abbreviation="CLE", wins=50, losses=32, win_pct=0.610, games_back=9.0, streak="L1"),
    ]

    mock_provider = AsyncMock()
    mock_provider.get_standings = AsyncMock(return_value=LeagueStandingsDTO(season="2017-18", east=east_teams, west=west_teams))
    mock_provider.get_playoffs_summary = AsyncMock(
        return_value=SeasonPlayoffsSummaryDTO(
            season="2017-18",
            champion="Golden State Warriors",
            finals_score="4-0",
            series=[],
        )
    )
    archive_handler.set_archive_stats_provider(mock_provider)

    # Access without conf specified (ArchiveNavCallback action="standings")
    cb = create_mock_callback(ArchiveNavCallback(action="standings", season_id="2017-18", decade="2010s").pack())
    cb_data = ArchiveNavCallback(action="standings", season_id="2017-18", decade="2010s")

    await callback_archive_standings(cb, cb_data)

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""

    # Should default to West since GSW is the champion
    assert "Западная конференция" in sent_text
    assert "GSW" in sent_text


def test_archive_playoffs_callback_schema_and_packing():
    """Verify ArchivePlayoffsCallback serializes and deserializes properly."""
    cb = ArchivePlayoffsCallback(season_id="2017-18", round_filter="semis", decade="2010s")
    packed = cb.pack()
    assert "arch_po" in packed
    unpacked = ArchivePlayoffsCallback.unpack(packed)
    assert unpacked.season_id == "2017-18"
    assert unpacked.round_filter == "semis"
    assert unpacked.decade == "2010s"


def test_archive_playoffs_keyboard_rounds_layout():
    """Verify get_archive_playoffs_kb renders buttons for all 4 rounds and highlights active."""
    kb = get_archive_playoffs_kb(season_id="2017-18", round_filter="conf_finals", decade="2010s")
    buttons = [btn for row in kb.inline_keyboard for btn in row]
    btn_texts = [b.text for b in buttons]

    assert any("Первый раунд" in t for t in btn_texts)
    assert any("Полуфиналы конференций" in t for t in btn_texts)
    assert any("🔹 Финалы конференций" in t for t in btn_texts)
    assert any("🏆 Финал NBA" in t for t in btn_texts)
    assert any("В карточку сезона 2017-18" in t for t in btn_texts)


def test_playoffs_summary_cle_tricode_purity_no_truncation():
    """Verify that in 2017-18 Finals GSW 4-0 CLE, CLE is strictly preserved (never truncated to C)."""
    summary = build_playoffs_summary("2017-18", "Golden State Warriors", "Cleveland Cavaliers", "4-0")
    rendered = format_playoffs_summary_view(summary, round_filter="finals")

    # Verify CLE is intact
    assert "CLE" in rendered
    assert "GSW" in rendered

    # Verify no line inside <pre> has truncated 'C ' instead of 'CLE'
    pre_content = rendered.split("<pre>")[1].split("</pre>")[0].strip()
    series_rows = []
    for line in pre_content.splitlines():
        assert len(line) <= 30, f"Line '{line}' exceeds 30 chars"
        if "CLE" in line or "GSW" in line:
            series_rows.append(line)
    assert any("CLE" in line and "GSW" in line for line in series_rows)


def test_format_playoffs_summary_view_round_filtering():
    """Verify that round_filter accurately filters rounds in format_playoffs_summary_view."""
    summary = build_playoffs_summary("2017-18", "Golden State Warriors", "Cleveland Cavaliers", "4-0")

    # Round 1
    r1_view = format_playoffs_summary_view(summary, round_filter="round1")
    assert "Раунд: <b>Первый раунд</b>" in r1_view
    assert "Первый раунд" in r1_view
    assert "Восточная конференция" in r1_view
    assert "Finals" not in r1_view

    # Semis
    semis_view = format_playoffs_summary_view(summary, round_filter="semis")
    assert "Полуфиналы конференций" in semis_view
    assert "Полуфиналы" in semis_view
    assert "Первый раунд" not in semis_view

    # Conf Finals
    cf_view = format_playoffs_summary_view(summary, round_filter="conf_finals")
    assert "Раунд: <b>Финалы конференций</b>" in cf_view
    assert "Финалы конференций" in cf_view
    assert "Восточная конференция" in cf_view
    assert "Западная конференция" in cf_view
    assert "Finals" not in cf_view

    # Finals
    fin_view = format_playoffs_summary_view(summary, round_filter="finals")
    assert "Раунд: <b>Финал NBA</b>" in fin_view
    assert "Финал NBA" in fin_view


def test_resolve_team_tricode_full_names_and_historical():
    """Verify resolve_team_tricode accurately translates team names and franchises."""
    assert resolve_team_tricode("Golden State Warriors") == "GSW"
    assert resolve_team_tricode("Cleveland Cavaliers") == "CLE"
    assert resolve_team_tricode("Chicago Bulls") == "CHI"
    assert resolve_team_tricode("Seattle SuperSonics", "1995-96") == "SEA"
    assert resolve_team_tricode("Oklahoma City Thunder", "2023-24") == "OKC"
    assert resolve_team_tricode("BOS") == "BOS"


def test_database_playoffs_series_2017_18_all_rounds():
    """The same full-round scenario reads the accepted DB, not a retired dictionary."""
    from collections import Counter

    from bot.presentation.playoff_stage import describe_stage
    summary = build_playoffs_summary('2017-18', 'Golden State Warriors', 'Cleveland Cavaliers', '4-0')
    stages = Counter(describe_stage(entry.round_name, '2017-18').key for entry in summary.series)
    assert len(summary.series) == 15
    assert sorted(stages.values()) == [1, 2, 4, 8]
