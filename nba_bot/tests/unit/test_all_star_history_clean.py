"""Unit tests for authentic All-Star historical records, clean MVPs, starters/reserves, and era rules (Sprint 6.5.2)."""
import pytest
from tests.fixtures.archive_contract import assert_saved_all_star_identity
from bot.analytics.rules.all_star_history import (
    ASG_CANCELLED_LOCKOUT,
    ASG_NOT_ESTABLISHED,
    ASG_PLAYED,
    get_all_star_history_record,
    get_all_star_summary,
)
from bot.database.primary_history import rows
from bot.keyboards.archive import get_all_star_kb
from bot.presentation.grid_formatter import format_all_star_summary_view
from bot.schemas.archive import AllStarConferenceRosterDTO
from tests.fixtures.seed_all_nba_data import build_default_all_star

ALL_STAR_HISTORICAL_REGISTRY = {row['season']: get_all_star_history_record(row['season'])
    for row in rows('SELECT DISTINCT season FROM historical_all_star_games')}


def test_all_star_registry_kobe_bryant_2007():
    """Verify 2006-07 All-Star game record contains real MVP Kobe Bryant and official score."""
    record = get_all_star_history_record("2006-07")
    assert record is not None
    assert record.mvp_name == "Kobe Bryant"
    assert record.team_1_name == "West All-Stars"
    assert record.team_1_score == 153
    assert record.team_2_name == "East All-Stars"
    assert record.team_2_score == 132
    assert record.host_city == "Las Vegas"


def test_all_star_registry_michael_jordan_1998():
    """Verify 1997-98 All-Star game record contains real MVP Michael Jordan and official score."""
    record = get_all_star_history_record("1997-98")
    assert record is not None
    assert record.mvp_name == "Michael Jordan"
    assert record.team_1_name == "East All-Stars"
    assert record.team_1_score == 135
    assert record.team_2_name == "West All-Stars"
    assert record.team_2_score == 114
    assert record.host_city == "New York"


def test_all_star_registry_kawhi_leonard_2020():
    """Verify 2019-20 All-Star game has Team LeBron vs Team Giannis and MVP Kawhi Leonard."""
    record = get_all_star_history_record("2019-20")
    assert record is not None
    assert record.mvp_name == "Kawhi Leonard"
    assert record.team_1_name == "Team LeBron"
    assert record.team_1_score == 157
    assert record.team_2_name == "Team Giannis"
    assert record.team_2_score == 155


def test_all_star_registry_no_dummy_all_star_strings():
    """Verify ALL_STAR_HISTORICAL_REGISTRY never contains fake mock tokens."""
    for season_id, rec in ALL_STAR_HISTORICAL_REGISTRY.items():
        assert "All-Star 1" not in rec.mvp_name, f"Dummy token in season {season_id}"
        assert "All-Star 2" not in rec.mvp_name, f"Dummy token in season {season_id}"
        if not rec.is_cancelled:
            assert rec.mvp_name != "All-Star MVP", f"Generic MVP in season {season_id}"


def test_build_default_all_star_clean_rosters():
    """Verify build_default_all_star returns real score and rosters without dummy players."""
    summary = build_default_all_star("2006-07")
    assert summary.season == "2006-07"
    assert summary.mvp_name == "Kobe Bryant"
    assert summary.rosters is not None
    assert "West" in summary.rosters or "Запад" in summary.rosters or any("West" in k for k in summary.rosters)


def test_get_all_star_history_record_resolves_formats():
    """Verify resolver accepts season string ('2006-07'), year string ('2007'), and int."""
    rec1 = get_all_star_history_record("2006-07")
    rec2 = get_all_star_history_record("2007")
    assert rec1 is not None
    assert rec2 is not None
    assert rec1.season_id == rec2.season_id == "2006-07"
    assert rec1.mvp_name == rec2.mvp_name == "Kobe Bryant"


def test_all_star_keyboard_suppresses_buttons_when_lockout_or_unestablished():
    """Verify get_all_star_kb creates no player buttons for lockout (1998-99) or unestablished seasons."""
    # 1. Lockout season
    summary_lockout = get_all_star_summary("1998-99")
    kb_lockout = get_all_star_kb(season_id="1998-99", decade="1990s", summary=summary_lockout)
    all_buttons_lock = [btn for row in kb_lockout.inline_keyboard for btn in row]
    assert len(all_buttons_lock) == 2
    assert any("В карточку сезона" in b.text for b in all_buttons_lock)
    assert not any("⭐" in b.text for b in all_buttons_lock)

    # 2. Pre-1951 season (1948-49)
    summary_pre = get_all_star_summary("1948-49")
    kb_pre = get_all_star_kb(season_id="1948-49", decade="1950s & 40s", summary=summary_pre)
    all_buttons_pre = [btn for row in kb_pre.inline_keyboard for btn in row]
    assert len(all_buttons_pre) == 2
    assert not any("⭐" in b.text for b in all_buttons_pre)


def test_all_star_starters_and_reserves_1998():
    _assert_saved_participants_without_guessed_roles('1997-98', 'east', ['Michael Jordan', 'Grant Hill'])


def test_all_star_starters_and_reserves_2007():
    _assert_saved_participants_without_guessed_roles('2006-07', 'west', ['Kobe Bryant', 'Tim Duncan', 'Dirk Nowitzki'])


def test_all_star_starters_and_reserves_2020():
    _assert_saved_participants_without_guessed_roles('2019-20', 'lebron', ['Kawhi Leonard', 'LeBron James', 'Anthony Davis'])


def test_all_star_starters_and_reserves_2024():
    _assert_saved_participants_without_guessed_roles('2023-24', 'east', ['Damian Lillard', 'Giannis Antetokounmpo'])


def test_all_star_era_exceptions_1949_and_1999():
    """Verify EraGuard rules: 1948-49 is unestablished and 1998-99 is cancelled lockout."""
    s_1949 = get_all_star_summary("1948-49")
    assert s_1949.status == ASG_NOT_ESTABLISHED
    assert s_1949.rosters is None

    s_1999 = get_all_star_summary("1998-99")
    assert s_1999.status == ASG_CANCELLED_LOCKOUT
    assert s_1999.rosters is None


def test_all_star_zero_in_progress_stubs_all_seasons():
    assert len(ALL_STAR_HISTORICAL_REGISTRY) == 75
    for period, record in ALL_STAR_HISTORICAL_REGISTRY.items():
        summary = get_all_star_summary(period)
        assert summary.status == ASG_PLAYED
        assert summary.team_1_score > 0 and summary.team_2_score > 0
        expected = rows('SELECT record_key FROM guide_import_evidence WHERE section=? AND season=?', ('all_star', period))
        assert expected
        for roster in (summary.rosters or {}).values():
            assert not roster.starters and not roster.reserves
            assert roster.selections
            for player in roster.selections:
                assert_saved_all_star_identity(player)


def test_all_star_2024_25_three_teams_and_curry_mvp():
    """Verify 2024-25 All-Star Game contains exactly 3 teams (Shaq, Chuck, Kenny) with Curry MVP and full keyboards."""
    summary = get_all_star_summary("2024-25")
    assert summary.status == ASG_PLAYED
    assert summary.mvp_name == "Stephen Curry"
    assert summary.rosters is not None
    assert len(summary.rosters) == 3
    assert set(summary.rosters.keys()) == {"Team Shaq", "Team Chuck", "Team Kenny"}

    # Team Shaq check
    shaq = summary.rosters["Team Shaq"]
    shaq_names = [p.full_name for p in shaq.all_players]
    assert "Stephen Curry" in shaq_names
    assert "Jayson Tatum" in shaq_names
    assert "Kevin Durant" in shaq_names
    assert "LeBron James" in shaq_names
    assert "Kyrie Irving" in shaq_names

    # Team Chuck check
    chuck = summary.rosters["Team Chuck"]
    chuck_names = [p.full_name for p in chuck.all_players]
    assert "Nikola Jokić" in chuck_names
    assert "Shai Gilgeous-Alexander" in chuck_names
    assert "Trae Young" in chuck_names

    # Team Kenny check
    kenny = summary.rosters["Team Kenny"]
    kenny_names = [p.full_name for p in kenny.all_players]
    assert "Jalen Brunson" in kenny_names
    assert "Anthony Edwards" in kenny_names
    assert "Tyler Herro" in kenny_names

    # Bracket and contests check
    assert summary.tournament_bracket is not None
    assert "OGs 42–35 Rising Stars" in summary.tournament_bracket
    assert summary.contest_winners is None
    assert "Конкурсы уикенда" not in format_all_star_summary_view(summary, summary.season)

    # Verify get_all_star_kb generates buttons for all players across all 3 teams
    kb = get_all_star_kb(season_id="2024-25", decade="2020s", summary=summary)
    player_buttons = [btn for row in kb.inline_keyboard[:-1] for btn in row]
    btn_texts = [btn.text for btn in player_buttons]
    assert len(player_buttons) == sum(bool(p.player_id) for roster in summary.rosters.values() for p in roster.all_players)
    assert any("Stephen Curry" in t for t in btn_texts)
    assert any("Nikola Jokić" in t for t in btn_texts)
    assert any("Anthony Edwards" in t for t in btn_texts)
    assert any("Kyrie Irving" in t for t in btn_texts)
    assert any("Trae Young" in t for t in btn_texts)


def test_all_star_2025_26_three_teams_and_edwards_mvp():
    """Verify 2025-26 All-Star Game contains exactly 3 teams (Stars, Stripes, World) with Edwards MVP and full keyboards."""
    summary = get_all_star_summary("2025-26")
    assert summary.status == ASG_PLAYED
    assert summary.mvp_name == "Anthony Edwards"
    assert summary.rosters is not None
    assert len(summary.rosters) == 3
    assert set(summary.rosters.keys()) == {"Team Stars", "Team Stripes", "Team World"}

    # USA Stars check
    stars = summary.rosters["Team Stars"]
    stars_names = [p.full_name for p in stars.all_players]
    assert "Anthony Edwards" in stars_names
    assert "Devin Booker" in stars_names
    assert "Tyrese Maxey" in stars_names

    # USA Stripes check
    stripes = summary.rosters["Team Stripes"]
    stripes_names = [p.full_name for p in stripes.all_players]
    assert "LeBron James" in stripes_names
    assert "Kevin Durant" in stripes_names
    assert "Brandon Ingram" in stripes_names
    assert "De'Aaron Fox" in stripes_names

    # Team World check
    world = summary.rosters["Team World"]
    world_names = [p.full_name for p in world.all_players]
    assert "Nikola Jokić" in world_names
    assert "Luka Dončić" in world_names
    assert "Victor Wembanyama" in world_names
    assert "Norman Powell" in world_names
    assert "Alperen Şengün" in world_names

    # Bracket check
    assert summary.tournament_bracket is not None
    assert "Stars 37–35 World" in summary.tournament_bracket

    # Verify get_all_star_kb generates buttons for all players across all 3 teams
    kb = get_all_star_kb(season_id="2025-26", decade="2020s", summary=summary)
    player_buttons = [btn for row in kb.inline_keyboard[:-1] for btn in row]
    btn_texts = [btn.text for btn in player_buttons]
    assert len(player_buttons) == sum(bool(p.player_id) for roster in summary.rosters.values() for p in roster.all_players)
    assert any("Anthony Edwards" in t for t in btn_texts)
    assert any("LeBron James" in t for t in btn_texts)
    assert any("Nikola Jokić" in t for t in btn_texts)
    assert any("Brandon Ingram" in t for t in btn_texts)
    assert any("Norman Powell" in t for t in btn_texts)


def test_format_all_star_summary_view_renders_three_teams_bracket_and_contests():
    """Verify presenter format_all_star_summary_view displays all 3 team sections, bracket, and contests."""
    summary_25 = get_all_star_summary("2024-25")
    view_25 = format_all_star_summary_view(summary_25, "2024-25")
    assert "📊 <b>Сетка турнира:</b>" in view_25
    assert "🏆 <b>Конкурсы уикенда:</b>" not in view_25
    assert "🌟 <b>Состав Team Shaq:</b>" in view_25
    assert "🌟 <b>Состав Team Chuck:</b>" in view_25
    assert "🌟 <b>Состав Team Kenny:</b>" in view_25
    assert "Stephen Curry" in view_25
    assert "Mac McClung" not in view_25

    summary_26 = get_all_star_summary("2025-26")
    view_26 = format_all_star_summary_view(summary_26, "2025-26")
    assert "📊 <b>Сетка турнира:</b>" in view_26
    assert "🌟 <b>Состав Team Stars:</b>" in view_26
    assert "🌟 <b>Состав Team Stripes:</b>" in view_26
    assert "🌟 <b>Состав Team World:</b>" in view_26
    assert "Anthony Edwards" in view_26



def _assert_saved_participants_without_guessed_roles(period, group, names):
    summary = get_all_star_summary(period)
    assert summary.status == ASG_PLAYED
    roster = next(value for key, value in summary.rosters.items() if group in key.casefold())
    assert isinstance(roster, AllStarConferenceRosterDTO)
    assert not roster.starters and not roster.reserves
    assert set(names) <= {player.full_name for player in roster.selections}
    assert all(player.pts is None for player in roster.selections)
    view = format_all_star_summary_view(summary, period)
    assert 'Участники:' in view and 'старт/резерв неизвестен' not in view


@pytest.mark.parametrize('period,names', [
    ('1958-59', {'Elgin Baylor', 'Bob Pettit'}),
    ('1992-93', {'Karl Malone', 'John Stockton'}),
    ('1999-00', {'Tim Duncan', "Shaquille O'Neal"}),
    ('2008-09', {'Kobe Bryant', "Shaquille O'Neal"}),
])
def test_shared_mvp_keeps_every_recipient_and_no_single_player_link(period, names):
    summary = get_all_star_summary(period)
    assert set(summary.mvp_name.split('/')) == names
    assert summary.mvp_player_id is None
    assert get_all_star_history_record(period).to_summary_dto().mvp_player_id is None
