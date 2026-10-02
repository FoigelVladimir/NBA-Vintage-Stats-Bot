"""Unit tests for Ground-Truth Historical Archive and Data Purity.

Verifies:
1. Strict ground truth for completed seasons up to 2023-24 (Boston Celtics 4-1 Dallas Mavericks).
2. Elimination of all synthetic/hallucinated data for seasons 2024-25, 2025-26, 2026-27.
3. In-progress / TBD status, empty/None awards, rosters, and brackets for start_year >= 2024.
4. Button isolation and service banner for in-progress seasons in UI/UX keyboards and cards.
"""
import pytest

from bot.analytics.rules.all_defensive_history import (
    get_all_defensive_team,
)
from bot.analytics.rules.all_nba_history import (
    get_historical_all_nba_roster,
)
from bot.analytics.rules.all_rookie_history import (
    get_all_rookie_team,
)
from bot.analytics.rules.all_star_history import (
    ASG_PLAYED,
    ASG_UPCOMING,
    get_all_star_history_record,
    get_all_star_summary,
)
from bot.analytics.rules.awards_history import (
    get_season_awards,
)
from bot.analytics.rules.playoffs_history import (
    CURATED_PLAYOFFS_SERIES,
    build_playoffs_summary,
)
from bot.database.seed_archive_data import HISTORICAL_SEASONS
from bot.handlers.archive import format_season_card_text
from bot.keyboards.archive import get_season_card_kb


def test_seasons_ground_truth_seed_data():
    """Verify 2023-24 is authentic ground truth while 2024-25, 2025-26, 2026-27 are TBD / In-Progress."""
    seasons_by_id = {s["season_id"]: s for s in HISTORICAL_SEASONS}

    # 2023-24: Authentic completed season
    assert "2023-24" in seasons_by_id
    s_23 = seasons_by_id["2023-24"]
    assert s_23["champion_name"] == "Boston Celtics"
    assert s_23["runner_up_name"] == "Dallas Mavericks"
    assert s_23["finals_score"] == "4-1"
    assert s_23["finals_mvp"] == "Jaylen Brown"
    assert s_23["season_mvp"] == "Nikola Jokic"
    assert s_23["scoring_leader"] == "Luka Doncic (33.9 PPG)"
    assert s_23["champion_team_id"] == 1610612738

    # 2024-25, 2025-26, 2026-27: Strictly TBD / In-Progress
    for s_id in ["2024-25", "2025-26", "2026-27"]:
        assert s_id in seasons_by_id, f"Season {s_id} missing from registry"
        s = seasons_by_id[s_id]
        assert s["champion_name"] == "TBD / In-Progress"
        assert s["runner_up_name"] == "TBD"
        assert s["finals_score"] == "TBD"
        assert s["champion_team_id"] is None
        assert s["finals_mvp"] is None
        assert s["season_mvp"] is None
        assert s["scoring_leader"] is None


def test_seasons_awards_ground_truth_and_in_progress_none():
    """Verify awards exist for 2023-24, and are strictly None for 2024-25, 2025-26, 2026-27."""
    # 2023-24: Full authentic awards
    awards_23 = get_season_awards("2023-24")
    assert awards_23 is not None
    assert awards_23.mvp == "Nikola Jokic"
    assert awards_23.finals_mvp == "Jaylen Brown"
    assert awards_23.dpoy == "Rudy Gobert"
    assert awards_23.roty == "Victor Wembanyama"
    assert awards_23.sixth_man == "Naz Reid"
    assert awards_23.mip == "Tyrese Maxey"
    assert awards_23.clutch_poy == "Stephen Curry"
    assert awards_23.coty == "Mark Daigneault"
    assert "Luka Doncic" in (awards_23.scoring_leader or "")

    # In-progress seasons must return None
    for s_id in ["2024-25", "2025-26", "2026-27"]:
        assert get_season_awards(s_id) is None, f"Awards for {s_id} must be None"


def test_seasons_all_nba_ground_truth_and_in_progress_empty():
    """Verify All-NBA rosters exist for 2023-24 and return empty lists for seasons >= 2024."""
    teams_23 = get_historical_all_nba_roster("2023-24")
    assert len(teams_23) == 3
    t1_23 = [p.full_name for p in teams_23[0].players]
    assert any("Jokic" in p or "Jokić" in p for p in t1_23)
    assert any("Shai" in p for p in t1_23)
    assert any("Doncic" in p or "Dončić" in p for p in t1_23)
    assert any("Giannis" in p for p in t1_23)
    assert any("Tatum" in p for p in t1_23)

    for s_id in ["2024-25", "2025-26", "2026-27"]:
        assert get_historical_all_nba_roster(s_id) == [], f"All-NBA for {s_id} must be empty"


def test_seasons_all_defensive_and_all_rookie_in_progress_none():
    """Verify All-Defensive and All-Rookie return authentic DTO for 2023-24 and None for >= 2024."""
    # 2023-24
    def_23 = get_all_defensive_team("2023-24")
    assert def_23 is not None
    assert any("Gobert" in p.full_name for p in def_23.first_team)
    assert any("Wembanyama" in p.full_name for p in def_23.first_team)

    rookie_23 = get_all_rookie_team("2023-24")
    assert rookie_23 is not None
    assert any("Wembanyama" in p.full_name for p in rookie_23.players)
    assert any("Holmgren" in p.full_name for p in rookie_23.players)

    # >= 2024
    for s_id in ["2024-25", "2025-26", "2026-27"]:
        assert get_all_defensive_team(s_id) is None, f"All-Defensive for {s_id} must be None"
        assert get_all_rookie_team(s_id) is None, f"All-Rookie for {s_id} must be None"


def test_seasons_all_star_game_records():
    """Verify All-Star Game is PLAYED for 2023-24, and UPCOMING with notice for >= 2024."""
    asg_23 = get_all_star_history_record("2023-24")
    assert asg_23 is not None
    assert asg_23.status == ASG_PLAYED
    assert asg_23.mvp_name == "Damian Lillard"

    for s_id in ["2024-25", "2025-26", "2026-27"]:
        asg = get_all_star_history_record(s_id)
        assert asg is not None
        assert asg.status == ASG_UPCOMING


def test_seasons_playoffs_brackets_ground_truth():
    """Verify 2023-24 has 15-series bracket while seasons >= 2024 contain 0 series."""
    # 2023-24
    series_23 = CURATED_PLAYOFFS_SERIES.get("2023-24")
    assert series_23 is not None
    assert len(series_23) == 15
    finals_23 = [s for s in series_23 if s.round_name == "Finals"][0]
    assert finals_23.winner == "BOS"
    assert finals_23.score == "4-1"

    # >= 2024
    for s_id in ["2024-25", "2025-26", "2026-27"]:
        assert s_id not in CURATED_PLAYOFFS_SERIES, f"{s_id} must not be in CURATED_PLAYOFFS_SERIES"
        summary = build_playoffs_summary(s_id, "TBD", "TBD", "TBD")
        assert len(summary.series) == 0, f"Playoff summary for {s_id} must have 0 series"


def test_season_in_progress_banner_and_button_isolation_for_all_2024_plus():
    """Verify banner and button isolation for all seasons >= 2024."""
    for s_id in ["2024-25", "2025-26", "2026-27"]:
        text = format_season_card_text(
            season_id=s_id,
            champion_name="TBD / In-Progress",
            runner_up_name="TBD",
            finals_score="TBD",
        )
        assert f"🏀 Сезон NBA {s_id} находится в процессе. Итоговые награды лиги, чемпион и сетка плей-офф будут сформированы по завершении чемпионата." in text
        assert "🥇 <b>Чемпион:</b>" not in text

        kb = get_season_card_kb(s_id, "2020s")
        flat = [btn.text for row in kb.inline_keyboard for btn in row]
        assert not any("All-NBA" in t for t in flat)
        assert not any("All-Defensive" in t for t in flat)
        assert not any("All-Rookie" in t for t in flat)
        assert not any("Сетка плей-офф" in t for t in flat)
        assert not any("Состав" in t for t in flat)
        assert any("Таблица регулярки" in t for t in flat)
        assert any("All-Star Game" in t for t in flat)
        assert any("К списку сезонов" in t for t in flat)
        assert any("Главное меню" in t for t in flat)
        assert len(flat) == 4

    # 2023-24 should display full buttons and completed card
    kb_23 = get_season_card_kb("2023-24", "2020s", champ_team_id=1610612738, champ_name="Boston Celtics")
    flat_23 = [btn.text for row in kb_23.inline_keyboard for btn in row]
    assert any("All-NBA" in t for t in flat_23)
    assert any("All-Defensive" in t for t in flat_23)
    assert any("All-Rookie" in t for t in flat_23)
    assert any("Сетка плей-офф" in t for t in flat_23)
    assert any("Состав" in t for t in flat_23)
