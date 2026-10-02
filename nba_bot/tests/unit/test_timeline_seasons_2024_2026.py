"""Unit tests for Timeline Rectification (Sprint 6.5.7).

Verifies completion of seasons 2024-25 and 2025-26 (champions, awards, All-NBA,
All-Defensive, All-Rookie, All-Star Game, full 15-series playoffs),
and verifies that season 2026-27 acts as the active TBD season with preseason banner
and locked/hidden awards & playoffs buttons.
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


def test_seasons_2024_25_and_2025_26_valid_champions_in_seed_data():
    """Verify 2024-25 and 2025-26 have real champions and scores, while 2026-27 is TBD."""
    seasons_by_id = {s["season_id"]: s for s in HISTORICAL_SEASONS}

    # 2024-25
    assert "2024-25" in seasons_by_id
    s_24 = seasons_by_id["2024-25"]
    assert s_24["champion_name"] == "Oklahoma City Thunder"
    assert s_24["runner_up_name"] == "Indiana Pacers"
    assert s_24["finals_score"] == "4-3"
    assert s_24["champion_team_id"] == 1610612760

    # 2025-26
    assert "2025-26" in seasons_by_id
    s_25 = seasons_by_id["2025-26"]
    assert s_25["champion_name"] == "Oklahoma City Thunder"
    assert s_25["runner_up_name"] == "Boston Celtics"
    assert s_25["finals_score"] == "4-3"
    assert s_25["champion_team_id"] == 1610612760

    # 2026-27
    assert "2026-27" in seasons_by_id
    s_26 = seasons_by_id["2026-27"]
    assert s_26["champion_name"] == "TBD / In-Progress"
    assert s_26["runner_up_name"] == "TBD"
    assert s_26["finals_score"] == "TBD"
    assert s_26["champion_team_id"] is None


def test_seasons_2024_25_and_2025_26_awards_not_none():
    """Verify awards exist and are populated for 2024-25 and 2025-26, and None for 2026-27."""
    # 2024-25
    awards_24 = get_season_awards("2024-25")
    assert awards_24 is not None
    assert awards_24.mvp == "Shai Gilgeous-Alexander"
    assert awards_24.finals_mvp == "Shai Gilgeous-Alexander"
    assert awards_24.dpoy == "Evan Mobley"
    assert awards_24.roty == "Stephon Castle"
    assert awards_24.sixth_man == "Payton Pritchard"
    assert awards_24.mip == "Dyson Daniels"
    assert awards_24.clutch_poy == "Jalen Brunson"
    assert awards_24.coty == "Kenny Atkinson"
    assert awards_24.scoring_leader == "Shai Gilgeous-Alexander (32.7 PPG)"

    # 2025-26
    awards_25 = get_season_awards("2025-26")
    assert awards_25 is not None
    assert awards_25.mvp == "Shai Gilgeous-Alexander"
    assert awards_25.finals_mvp == "Shai Gilgeous-Alexander"
    assert awards_25.dpoy == "Victor Wembanyama"
    assert awards_25.roty == "Cooper Flagg"
    assert awards_25.sixth_man == "Malik Monk"
    assert awards_25.mip == "Jalen Williams"
    assert awards_25.clutch_poy == "Luka Doncic"
    assert awards_25.coty == "Mark Daigneault"
    assert awards_25.scoring_leader == "Luka Doncic (33.1 PPG)"

    # 2026-27 guard
    assert get_season_awards("2026-27") is None


def test_seasons_2024_25_and_2025_26_all_nba_teams():
    """Verify All-NBA rosters are complete with 3 teams for 2024-25 and 2025-26."""
    teams_24 = get_historical_all_nba_roster("2024-25")
    assert len(teams_24) == 3
    t1_24 = [p.full_name for p in teams_24[0].players]
    assert any("Jokic" in p or "Jokić" in p for p in t1_24)
    assert any("Shai" in p for p in t1_24)
    assert any("Doncic" in p or "Dončić" in p for p in t1_24)
    assert any("Giannis" in p for p in t1_24)
    assert any("Tatum" in p for p in t1_24)

    teams_25 = get_historical_all_nba_roster("2025-26")
    assert len(teams_25) == 3
    t1_25 = [p.full_name for p in teams_25[0].players]
    assert any("Shai" in p for p in t1_25)
    assert any("Doncic" in p or "Dončić" in p for p in t1_25)
    assert any("Tatum" in p for p in t1_25)
    assert any("Giannis" in p for p in t1_25)
    assert any("Wembanyama" in p for p in t1_25)

    t2_25 = [p.full_name for p in teams_25[1].players]
    assert any("Jokic" in p or "Jokić" in p for p in t2_25)
    assert any("Edwards" in p for p in t2_25)

    # 2026-27
    assert len(get_historical_all_nba_roster("2026-27")) == 0


def test_seasons_2024_25_and_2025_26_all_defensive_teams():
    """Verify All-Defensive rosters for 2024-25 and 2025-26, None for 2026-27."""
    def_24 = get_all_defensive_team("2024-25")
    assert def_24 is not None
    assert len(def_24.first_team) == 5
    assert len(def_24.second_team) == 5
    first_24_names = [p.full_name for p in def_24.first_team]
    assert "Evan Mobley" in first_24_names
    assert "Victor Wembanyama" in first_24_names

    def_25 = get_all_defensive_team("2025-26")
    assert def_25 is not None
    assert len(def_25.first_team) == 5
    assert len(def_25.second_team) == 5
    first_25_names = [p.full_name for p in def_25.first_team]
    assert "Victor Wembanyama" in first_25_names
    assert "Chet Holmgren" in first_25_names

    # 2026-27
    assert get_all_defensive_team("2026-27") is None


def test_seasons_2024_25_and_2025_26_all_rookie_teams():
    """Verify All-Rookie rosters for 2024-25 and 2025-26, None for 2026-27."""
    rookie_24 = get_all_rookie_team("2024-25")
    assert rookie_24 is not None
    assert len(rookie_24.players) == 5
    assert any("Castle" in p.full_name for p in rookie_24.players)

    rookie_25 = get_all_rookie_team("2025-26")
    assert rookie_25 is not None
    assert len(rookie_25.players) == 5
    assert any("Sarr" in p.full_name for p in rookie_25.players)

    # 2026-27
    assert get_all_rookie_team("2026-27") is None


def test_seasons_2024_25_and_2025_26_all_star_game_records():
    """Verify All-Star Games for 2025 and 2026 are completed, while 2027 is upcoming."""
    asg_24 = get_all_star_history_record("2024-25")
    assert asg_24 is not None
    assert asg_24.year == 2025
    assert asg_24.status == ASG_PLAYED
    assert asg_24.mvp_name == "Stephen Curry"

    asg_25 = get_all_star_history_record("2025-26")
    assert asg_25 is not None
    assert asg_25.year == 2026
    assert asg_25.status == ASG_PLAYED
    assert asg_25.mvp_name == "Anthony Edwards"

    asg_26 = get_all_star_history_record("2026-27")
    assert asg_26 is not None
    assert asg_26.year == 2027
    assert asg_26.status == ASG_UPCOMING


def test_seasons_2024_25_and_2025_26_playoffs_brackets_full_15_series():
    """Verify full 15-series playoff brackets for 2024-25 and 2025-26."""
    series_24 = CURATED_PLAYOFFS_SERIES.get("2024-25")
    assert series_24 is not None
    assert len(series_24) == 15
    finals_24 = [s for s in series_24 if s.round_name == "Finals"][0]
    assert finals_24.winner == "OKC"
    assert finals_24.score == "4-3"

    series_25 = CURATED_PLAYOFFS_SERIES.get("2025-26")
    assert series_25 is not None
    assert len(series_25) == 15
    finals_25 = [s for s in series_25 if s.round_name == "Finals"][0]
    assert finals_25.winner == "OKC"
    assert finals_25.score == "4-3"

    summary_24 = build_playoffs_summary("2024-25", "Oklahoma City Thunder", "Indiana Pacers", "4-3")
    assert summary_24.champion == "Oklahoma City Thunder"
    assert len(summary_24.series) == 15

    summary_25 = build_playoffs_summary("2025-26", "Oklahoma City Thunder", "Boston Celtics", "4-3")
    assert summary_25.champion == "Oklahoma City Thunder"
    assert len(summary_25.series) == 15


def test_season_2026_27_active_in_progress_banner_and_button_isolation():
    """Verify 2026-27 displays preseason banner and hides playoffs/awards buttons."""
    # Banner check
    text_26 = format_season_card_text(
        season_id="2026-27",
        champion_name="TBD",
        runner_up_name="TBD",
        finals_score="TBD",
    )
    assert "🏀 Сезон NBA 2026-27 находится в процессе (предсезонка)" in text_26
    assert "Итоговые награды, чемпион и сетка плей-офф будут сформированы" in text_26

    # 2026-27 keyboard check
    kb_26 = get_season_card_kb("2026-27", "2020s")
    flat_26 = [btn.text for row in kb_26.inline_keyboard for btn in row]
    assert not any("All-NBA" in t for t in flat_26)
    assert not any("All-Defensive" in t for t in flat_26)
    assert not any("All-Rookie" in t for t in flat_26)
    assert not any("Сетка плей-офф" in t for t in flat_26)
    assert any("Таблица регулярки" in t for t in flat_26)
    assert any("All-Star Game" in t for t in flat_26)

    # 2024-25 and 2025-26 keyboards must have all buttons enabled
    kb_24 = get_season_card_kb("2024-25", "2020s", champ_team_id=1610612760, champ_name="Oklahoma City Thunder")
    flat_24 = [btn.text for row in kb_24.inline_keyboard for btn in row]
    assert any("All-NBA" in t for t in flat_24)
    assert any("All-Defensive" in t for t in flat_24)
    assert any("All-Rookie" in t for t in flat_24)
    assert any("Сетка плей-офф" in t for t in flat_24)

    kb_25 = get_season_card_kb("2025-26", "2020s", champ_team_id=1610612760, champ_name="Oklahoma City Thunder")
    flat_25 = [btn.text for row in kb_25.inline_keyboard for btn in row]
    assert any("All-NBA" in t for t in flat_25)
    assert any("All-Defensive" in t for t in flat_25)
    assert any("All-Rookie" in t for t in flat_25)
    assert any("Сетка плей-офф" in t for t in flat_25)
