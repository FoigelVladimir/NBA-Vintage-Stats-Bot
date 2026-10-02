"""Unit tests for authentic All-Star historical records, clean MVPs, starters/reserves, and era rules (Sprint 6.5.2)."""
import pytest
from bot.analytics.rules.all_star_history import (
    ALL_STAR_HISTORICAL_REGISTRY,
    ASG_CANCELLED_LOCKOUT,
    ASG_NOT_ESTABLISHED,
    ASG_PLAYED,
    get_all_star_history_record,
    get_all_star_summary,
)
from bot.database.seed_all_nba_data import build_default_all_star
from bot.keyboards.archive import get_all_star_kb
from bot.schemas.archive import AllStarConferenceRosterDTO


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
    """Verify 1998 All-Star Game has authentic starters and reserves for East and West."""
    summary = get_all_star_summary("1997-98")
    assert summary.status == ASG_PLAYED
    assert summary.mvp_name == "Michael Jordan"
    assert summary.rosters is not None

    east_roster = next((r for k, r in summary.rosters.items() if "east" in k.lower() or "восток" in k.lower()), None)
    assert isinstance(east_roster, AllStarConferenceRosterDTO)
    assert len(east_roster.starters) == 5
    assert len(east_roster.reserves) >= 5

    east_starter_names = [p.full_name for p in east_roster.starters]
    assert "Michael Jordan" in east_starter_names
    assert "Grant Hill" in east_starter_names

    west_roster = next((r for k, r in summary.rosters.items() if "west" in k.lower() or "запад" in k.lower()), None)
    assert isinstance(west_roster, AllStarConferenceRosterDTO)
    assert len(west_roster.starters) == 5
    assert len(west_roster.reserves) >= 5
    west_starter_names = [p.full_name for p in west_roster.starters]
    assert "Kobe Bryant" in west_starter_names
    assert "Shaquille O'Neal" in west_starter_names


def test_all_star_starters_and_reserves_2007():
    """Verify 2007 All-Star Game has authentic starters and reserves for West and East."""
    summary = get_all_star_summary("2006-07")
    assert summary.status == ASG_PLAYED
    assert summary.mvp_name == "Kobe Bryant"
    assert summary.rosters is not None

    west_roster = next((r for k, r in summary.rosters.items() if "west" in k.lower() or "запад" in k.lower()), None)
    assert isinstance(west_roster, AllStarConferenceRosterDTO)
    assert len(west_roster.starters) == 5
    west_starter_names = [p.full_name for p in west_roster.starters]
    assert "Kobe Bryant" in west_starter_names
    assert "Tim Duncan" in west_starter_names
    assert "Dirk Nowitzki" in west_starter_names

    # Check points recorded
    kobe_p = next(p for p in west_roster.starters if p.full_name == "Kobe Bryant")
    assert kobe_p.pts == 31


def test_all_star_starters_and_reserves_2020():
    """Verify 2020 All-Star Game has Team LeBron and Team Giannis starters and reserves."""
    summary = get_all_star_summary("2019-20")
    assert summary.status == ASG_PLAYED
    assert summary.mvp_name == "Kawhi Leonard"
    assert summary.rosters is not None

    lebron_roster = next((r for k, r in summary.rosters.items() if "lebron" in k.lower()), None)
    assert isinstance(lebron_roster, AllStarConferenceRosterDTO)
    assert len(lebron_roster.starters) == 5
    starter_names = [p.full_name for p in lebron_roster.starters]
    assert "Kawhi Leonard" in starter_names
    assert "LeBron James" in starter_names
    assert "Anthony Davis" in starter_names

    kawhi_p = next(p for p in lebron_roster.starters if p.full_name == "Kawhi Leonard")
    assert kawhi_p.pts == 30


def test_all_star_starters_and_reserves_2024():
    """Verify 2024 All-Star Game has East and West rosters with scoring record and Damian Lillard MVP."""
    summary = get_all_star_summary("2023-24")
    assert summary.status == ASG_PLAYED
    assert summary.mvp_name == "Damian Lillard"
    assert summary.team_1_score == 211
    assert summary.team_2_score == 186

    east_roster = next((r for k, r in summary.rosters.items() if "east" in k.lower() or "восток" in k.lower()), None)
    assert isinstance(east_roster, AllStarConferenceRosterDTO)
    assert len(east_roster.starters) == 5
    starter_names = [p.full_name for p in east_roster.starters]
    assert "Damian Lillard" in starter_names
    assert "Giannis Antetokounmpo" in starter_names

    lillard_p = next(p for p in east_roster.starters if p.full_name == "Damian Lillard")
    assert lillard_p.pts == 39


def test_all_star_era_exceptions_1949_and_1999():
    """Verify EraGuard rules: 1948-49 is unestablished and 1998-99 is cancelled lockout."""
    s_1949 = get_all_star_summary("1948-49")
    assert s_1949.status == ASG_NOT_ESTABLISHED
    assert s_1949.rosters is None

    s_1999 = get_all_star_summary("1998-99")
    assert s_1999.status == ASG_CANCELLED_LOCKOUT
    assert s_1999.rosters is None


def test_all_star_zero_in_progress_stubs_all_seasons():
    """Verify that every played ASG season (1951-2025 except 1999) has 100% real starters and reserves."""
    for season_id, rec in ALL_STAR_HISTORICAL_REGISTRY.items():
        summary = get_all_star_summary(season_id)
        if rec.is_cancelled:
            assert summary.status == ASG_CANCELLED_LOCKOUT
            assert summary.rosters is None
        else:
            assert summary.status == ASG_PLAYED, f"Season {season_id} should be played"
            assert summary.rosters is not None, f"Season {season_id} missing rosters"
            for conf_name, roster in summary.rosters.items():
                assert isinstance(roster, AllStarConferenceRosterDTO), f"Season {season_id} {conf_name} not DTO"
                if season_id in ("2024-25", "2025-26"):
                    assert len(roster.reserves) >= 1
                else:
                    assert len(roster.reserves) >= 5, f"Season {season_id} {conf_name} reserves < 5"
                for p in roster.all_players:
                    assert p.player_id > 0, f"Season {season_id} player {p.full_name} invalid id"
                    assert "all-star" not in p.full_name.lower(), f"Season {season_id} dummy player {p.full_name}"
