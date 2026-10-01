"""Unit tests for Scoreboard, GameScoreEntry, and UserPreference schemas and DTOs."""
from datetime import datetime, timezone
import pytest
from pydantic import ValidationError

from bot.schemas.scoreboard import GameScoreEntryDTO, GameStatus, ScoreboardDTO
from bot.schemas.user_preference import UserPreferenceDTO
from bot.services.nba_api_adapter import parse_game_start_time


def test_game_status_enum_values():
    """Validate all supported enum values for GameStatus."""
    assert GameStatus.SCHEDULED == "scheduled"
    assert GameStatus.LIVE == "live"
    assert GameStatus.FINAL == "final"


def test_game_score_entry_immutability():
    """Verify GameScoreEntryDTO is frozen and cannot be mutated."""
    entry = GameScoreEntryDTO(
        game_id="0022400001",
        home_team_id=1610612738,
        home_team_name="Boston Celtics",
        home_team_tri="BOS",
        home_score=110,
        away_team_id=1610612747,
        away_team_name="Los Angeles Lakers",
        away_team_tri="LAL",
        away_score=105,
        status=GameStatus.FINAL,
        game_clock="Final",
    )
    with pytest.raises(ValidationError):
        entry.home_score = 112  # type: ignore


def test_game_score_entry_optional_fields():
    """Ensure optional fields handle None gracefully."""
    scheduled = GameScoreEntryDTO(
        game_id="0022400002",
        home_team_id=1610612744,
        home_team_name="Golden State Warriors",
        home_team_tri="GSW",
        away_team_id=1610612743,
        away_team_name="Denver Nuggets",
        away_team_tri="DEN",
        status=GameStatus.SCHEDULED,
        start_time_msk="04:30 МСК",
    )
    assert scheduled.home_score is None
    assert scheduled.away_score is None
    assert scheduled.game_clock is None
    assert scheduled.start_time_msk == "04:30 МСК"
    assert scheduled.status == GameStatus.SCHEDULED


def test_scoreboard_dto_total_games_auto_population():
    """Validate that total_games is auto-populated if omitted or zero."""
    entry = GameScoreEntryDTO(
        game_id="0022400003",
        home_team_id=1610612738,
        home_team_name="Boston Celtics",
        home_team_tri="BOS",
        away_team_id=1610612747,
        away_team_name="Los Angeles Lakers",
        away_team_tri="LAL",
        status=GameStatus.LIVE,
        game_clock="Q2 05:40",
    )
    sb = ScoreboardDTO(date_str="2026-10-24", games=[entry])
    assert sb.total_games == 1
    assert len(sb.games) == 1
    assert sb.games[0].game_id == "0022400003"


def test_scoreboard_dto_immutability():
    """Ensure ScoreboardDTO is frozen."""
    sb = ScoreboardDTO(date_str="2026-10-24", games=[], total_games=0)
    with pytest.raises(ValidationError):
        sb.date_str = "2026-10-25"  # type: ignore


def test_user_preference_dto_defaults_and_immutability():
    """Validate UserPreferenceDTO default timezone and immutability."""
    pref = UserPreferenceDTO(user_id=123456789)
    assert pref.user_id == 123456789
    assert pref.favorite_team_id is None
    assert pref.tz_offset_hours == 3
    assert pref.updated_at is None

    with pytest.raises(ValidationError):
        pref.tz_offset_hours = 4  # type: ignore


def test_parse_game_start_time_valid_et():
    """Verify parse_game_start_time properly converts ET PM/AM times to UTC and MSK."""
    dt_utc, msk_str = parse_game_start_time("2026-10-24", "7:30 pm ET")
    assert dt_utc is not None
    assert msk_str is not None
    assert "МСК" in msk_str

    dt_utc2, msk_str2 = parse_game_start_time("2026-10-24", "1:00 pm ET")
    assert dt_utc2 is not None
    assert msk_str2 is not None

    dt_utc3, msk_str3 = parse_game_start_time("2026-10-24", "11:00 am ET")
    assert dt_utc3 is not None
    assert msk_str3 is not None


def test_parse_game_start_time_non_time_status():
    """Verify non-time status strings return None."""
    assert parse_game_start_time("2026-10-24", "Final") == (None, None)
    assert parse_game_start_time("2026-10-24", "Final/OT") == (None, None)
    assert parse_game_start_time("2026-10-24", "Q3 04:12") == (None, None)
    assert parse_game_start_time("2026-10-24", "Halftime") == (None, None)
    assert parse_game_start_time("2026-10-24", "") == (None, None)
