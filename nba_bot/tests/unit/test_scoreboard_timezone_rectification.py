"""Unit tests for Scoreboard timezone rectification (ET vs MSK) and date navigation determinism."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import pytest

from bot.presentation.grid_formatter import format_scoreboard_view
from bot.keyboards.scoreboard import ScoreboardNavCallback, get_scoreboard_kb
from bot.schemas.scoreboard import GameScoreEntryDTO, GameStatus, ScoreboardDTO
from bot.services.nba_api_adapter import parse_game_start_time


def test_et_evening_game_crosses_to_msk_next_day():
    """Verify that late evening ET games (e.g. 19:00 ET) convert to 02:00 MSK on the following day."""
    date_str = "2026-10-03"
    # 7:00 pm ET = 19:00 EDT (UTC-4 in October) -> 23:00 UTC -> 02:00 MSK on 2026-10-04
    dt_utc, msk_str = parse_game_start_time(date_str, "7:00 pm ET")
    assert dt_utc is not None
    assert msk_str == "02:00 МСК"

    msk_tz = timezone(timedelta(hours=3))
    dt_msk = dt_utc.astimezone(msk_tz)
    assert dt_msk.strftime("%Y-%m-%d") == "2026-10-04"
    assert dt_msk.strftime("%H:%M") == "02:00"


def test_scoreboard_overnight_header_shows_both_contexts_and_strictly_28_chars():
    """Verify header line displays 'НОЧЬ НА DD.MM' and strictly adheres to len == 28."""
    game = GameScoreEntryDTO(
        game_id="0022400001",
        home_team_id=1610612747,
        home_team_name="Los Angeles Lakers",
        home_team_tri="LAL",
        away_team_id=1610612738,
        away_team_name="Boston Celtics",
        away_team_tri="BOS",
        status=GameStatus.SCHEDULED,
        start_time_msk="02:00 МСК",
    )
    sb = ScoreboardDTO(date_str="2026-10-03", games=[game])
    output = format_scoreboard_view(sb)
    lines = output.split("\n")

    # Header box should be present: │ 📅 03.10 (НОЧЬ НА 04.10)  │
    matching_header = next((line for line in lines if "НОЧЬ НА" in line), None)
    assert matching_header is not None, f"Overnight header missing in output:\n{output}"
    assert "03.10" in matching_header
    assert "04.10" in matching_header
    assert len(matching_header) == 28, f"Header line '{matching_header}' length is {len(matching_header)}, expected 28"


def test_scoreboard_no_overnight_games_displays_standard_header():
    """Verify scoreboard without overnight games retains standard single-day header."""
    # Empty games or afternoon games before midnight MSK
    sb = ScoreboardDTO(date_str="2026-10-03", games=[])
    output = format_scoreboard_view(sb)
    assert "📅 МАТЧИ 03.10 (МСК)" in output
    assert "НОЧЬ НА" not in output


def test_inline_date_navigator_is_strictly_deterministic():
    """Verify [◀️ Вчера] and [Завтра ▶️] buttons operate with deterministic 1-day step."""
    sb = ScoreboardDTO(date_str="2026-10-03", games=[])
    kb = get_scoreboard_kb(sb)

    # First row has: [◀️ Вчера] [🔄 Обновить] [Завтра ▶️]
    nav_row = kb.inline_keyboard[0]
    assert len(nav_row) == 3

    yesterday_btn = nav_row[0]
    refresh_btn = nav_row[1]
    tomorrow_btn = nav_row[2]

    cb_yesterday = ScoreboardNavCallback.unpack(yesterday_btn.callback_data)
    cb_refresh = ScoreboardNavCallback.unpack(refresh_btn.callback_data)
    cb_tomorrow = ScoreboardNavCallback.unpack(tomorrow_btn.callback_data)

    assert cb_yesterday.action == "date"
    assert cb_yesterday.date_str == "2026-10-02"

    assert cb_refresh.action == "refresh"
    assert cb_refresh.date_str == "2026-10-03"

    assert cb_tomorrow.action == "date"
    assert cb_tomorrow.date_str == "2026-10-04"


def test_mixed_times_correctly_triggers_overnight_detection():
    """Verify that when a slate contains both afternoon and late night games, overnight flag is raised."""
    afternoon_game = GameScoreEntryDTO(
        game_id="01",
        home_team_id=1, home_team_name="H1", home_team_tri="H1",
        away_team_id=2, away_team_name="A1", away_team_tri="A1",
        status=GameStatus.SCHEDULED,
        start_time_msk="20:00 МСК",
    )
    night_game = GameScoreEntryDTO(
        game_id="02",
        home_team_id=3, home_team_name="H2", home_team_tri="H2",
        away_team_id=4, away_team_name="A2", away_team_tri="A2",
        status=GameStatus.SCHEDULED,
        start_time_msk="03:30 МСК",
    )
    sb = ScoreboardDTO(date_str="2026-10-24", games=[afternoon_game, night_game])
    output = format_scoreboard_view(sb)

    matching_header = next((l for l in output.split("\n") if "НОЧЬ НА" in l), None)
    assert matching_header is not None
    assert "24.10" in matching_header
    assert "25.10" in matching_header
    assert len(matching_header) == 28
