"""Unit tests for Zero-Hallucination Seasons 2024-25 and 2025-26 Architecture.

Verifies complete purge of synthetic LLM facts (no Cooper Flagg ROTY, no synthetic
OKC 4-3 BOS/IND, no unconfirmed awards) and ensures sync status / TBD guards are active
until official nba_api protocols are ingested.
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


def test_seasons_2024_25_and_2025_26_sync_status_in_seed_data():
    """Verify 2024-25 and 2025-26 display official sync status with 0% synthetic facts."""
    seasons_by_id = {s["season_id"]: s for s in HISTORICAL_SEASONS}

    # 2024-25
    assert "2024-25" in seasons_by_id
    s_24 = seasons_by_id["2024-25"]
    assert "синхронизируются" in s_24["champion_name"].lower()
    assert s_24["finals_score"] == "TBD"
    assert s_24["champion_team_id"] is None

    # 2025-26
    assert "2025-26" in seasons_by_id
    s_25 = seasons_by_id["2025-26"]
    assert "синхронизируются" in s_25["champion_name"].lower()
    assert s_25["finals_score"] == "TBD"
    assert s_25["champion_team_id"] is None

    # 2026-27
    assert "2026-27" in seasons_by_id
    s_26 = seasons_by_id["2026-27"]
    assert s_26["champion_name"] == "TBD / In-Progress"
    assert s_26["runner_up_name"] == "TBD"
    assert s_26["finals_score"] == "TBD"
    assert s_26["champion_team_id"] is None


def test_seasons_2024_25_and_2025_26_awards_strictly_none():
    """Verify awards are strictly None for unfinalized seasons (zero hallucination)."""
    assert get_season_awards("2024-25") is None
    assert get_season_awards("2025-26") is None
    assert get_season_awards("2026-27") is None


def test_seasons_2024_25_and_2025_26_all_nba_teams_empty():
    """Verify All-NBA rosters are empty until ingested from official protocols."""
    teams_24 = get_historical_all_nba_roster("2024-25")
    assert len(teams_24) == 0

    teams_25 = get_historical_all_nba_roster("2025-26")
    assert len(teams_25) == 0

    assert len(get_historical_all_nba_roster("2026-27")) == 0


def test_seasons_2024_25_and_2025_26_all_defensive_teams_none():
    """Verify All-Defensive rosters are None for unfinalized seasons."""
    assert get_all_defensive_team("2024-25") is None
    assert get_all_defensive_team("2025-26") is None
    assert get_all_defensive_team("2026-27") is None


def test_seasons_2024_25_and_2025_26_all_rookie_teams_none():
    """Verify All-Rookie rosters are None for unfinalized seasons (no Cooper Flagg etc.)."""
    assert get_all_rookie_team("2024-25") is None
    assert get_all_rookie_team("2025-26") is None
    assert get_all_rookie_team("2026-27") is None


def test_seasons_2024_25_and_2025_26_all_star_game_records():
    """Verify All-Star Games for 2025 and 2026."""
    asg_24 = get_all_star_history_record("2024-25")
    assert asg_24 is not None
    assert asg_24.year == 2025

    asg_25 = get_all_star_history_record("2025-26")
    assert asg_25 is not None
    assert asg_25.year == 2026

    asg_26 = get_all_star_history_record("2026-27")
    assert asg_26 is not None
    assert asg_26.year == 2027
    assert asg_26.status == ASG_UPCOMING


def test_seasons_2024_25_and_2025_26_playoffs_brackets_unfinalized():
    """Verify no synthetic playoff series exist for 2024-25 or 2025-26 (no OKC 4-3 BOS)."""
    series_24 = CURATED_PLAYOFFS_SERIES.get("2024-25")
    assert not series_24

    series_25 = CURATED_PLAYOFFS_SERIES.get("2025-26")
    assert not series_25

    summary_24 = build_playoffs_summary("2024-25", "TBD", "TBD", "TBD")
    assert len(summary_24.series) == 0

    summary_25 = build_playoffs_summary("2025-26", "TBD", "TBD", "TBD")
    assert len(summary_25.series) == 0


def test_season_2024_25_and_2025_26_sync_card_text():
    """Verify card text displays official synchronization status message."""
    text_24 = format_season_card_text(
        season_id="2024-25",
        champion_name="Данные синхронизируются с серверами NBA",
        runner_up_name="TBD",
        finals_score="TBD",
    )
    assert "Данные синхронизируются с серверами NBA" in text_24
    assert "Официальные протоколы наград, чемпион и сетка плей-офф будут сформированы" in text_24

    text_25 = format_season_card_text(
        season_id="2025-26",
        champion_name="Данные синхронизируются с серверами NBA",
        runner_up_name="TBD",
        finals_score="TBD",
    )
    assert "Данные синхронизируются с серверами NBA" in text_25
    assert "Официальные протоколы наград, чемпион и сетка плей-офф будут сформированы" in text_25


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
