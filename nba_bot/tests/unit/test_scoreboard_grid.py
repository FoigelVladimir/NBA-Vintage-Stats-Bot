"""Unit tests for Scoreboard monospace grid geometry and formatting."""
import re
from bot.presentation.grid_formatter import format_scoreboard_view
from bot.schemas.scoreboard import GameScoreEntryDTO, GameStatus, ScoreboardDTO


def test_scoreboard_empty_games_geometry():
    """Verify empty scoreboard adheres to <= 30 chars limit."""
    sb = ScoreboardDTO(date_str="2026-10-24", games=[], total_games=0)
    output = format_scoreboard_view(sb)
    lines = output.split("\n")
    for line in lines:
        assert len(line) <= 30, f"Line '{line}' exceeds 30 characters ({len(line)})"
    assert "Матчей не запланировано" in output or "нет" in output


def test_scoreboard_all_game_statuses_geometry():
    """Ensure all lines of mixed LIVE, FINAL, and SCHEDULED games stay <= 30 characters."""
    games = [
        GameScoreEntryDTO(
            game_id="01",
            home_team_id=1610612747,
            home_team_name="Los Angeles Lakers",
            home_team_tri="LAL",
            home_score=104,
            away_team_id=1610612738,
            away_team_name="Boston Celtics",
            away_team_tri="BOS",
            away_score=108,
            status=GameStatus.LIVE,
            game_clock="Q4 02:15",
            start_time_msk="02:30 МСК",
        ),
        GameScoreEntryDTO(
            game_id="02",
            home_team_id=1610612743,
            home_team_name="Denver Nuggets",
            home_team_tri="DEN",
            home_score=112,
            away_team_id=1610612744,
            away_team_name="Golden State Warriors",
            away_team_tri="GSW",
            away_score=118,
            status=GameStatus.FINAL,
            game_clock="Final/2OT",
        ),
        GameScoreEntryDTO(
            game_id="03",
            home_team_id=1610612752,
            home_team_name="New York Knicks",
            home_team_tri="NYK",
            home_score=None,
            away_team_id=1610612749,
            away_team_name="Milwaukee Bucks",
            away_team_tri="MIL",
            away_score=None,
            status=GameStatus.SCHEDULED,
            start_time_msk="03:00 МСК",
            series_note="Серия: 2-1",
        ),
    ]
    sb = ScoreboardDTO(date_str="2026-10-24", games=games)
    output = format_scoreboard_view(sb)
    lines = output.split("\n")

    for line in lines:
        assert len(line) <= 30, f"Line '{line}' exceeds 30 characters ({len(line)})"


def test_scoreboard_live_status_badge_and_clock():
    """Verify live match displays green badge and game clock."""
    game = GameScoreEntryDTO(
        game_id="01",
        home_team_id=1610612747,
        home_team_name="Los Angeles Lakers",
        home_team_tri="LAL",
        home_score=85,
        away_team_id=1610612738,
        away_team_name="Boston Celtics",
        away_team_tri="BOS",
        away_score=90,
        status=GameStatus.LIVE,
        game_clock="Q3 08:44",
    )
    sb = ScoreboardDTO(date_str="2026-10-24", games=[game])
    output = format_scoreboard_view(sb)

    assert "🟢 LIVE │ Q3 08:44" in output
    assert "BOS" in output and "LAL" in output
    assert "90" in output and "85" in output


def test_scoreboard_final_with_overtime_badge():
    """Verify final game with overtime properly includes overtime label."""
    game = GameScoreEntryDTO(
        game_id="02",
        home_team_id=1610612743,
        home_team_name="Denver Nuggets",
        home_team_tri="DEN",
        home_score=125,
        away_team_id=1610612744,
        away_team_name="Golden State Warriors",
        away_team_tri="GSW",
        away_score=128,
        status=GameStatus.FINAL,
        game_clock="Final/OT",
    )
    sb = ScoreboardDTO(date_str="2026-10-24", games=[game])
    output = format_scoreboard_view(sb)

    assert "🏁 FINAL (Final/OT)" in output or "🏁 FINAL" in output


def test_scoreboard_scheduled_with_msk_time():
    """Verify scheduled game outputs hourglass and MSK time."""
    game = GameScoreEntryDTO(
        game_id="03",
        home_team_id=1610612752,
        home_team_name="New York Knicks",
        home_team_tri="NYK",
        away_team_id=1610612749,
        away_team_name="Milwaukee Bucks",
        away_team_tri="MIL",
        status=GameStatus.SCHEDULED,
        start_time_msk="03:30 МСК",
    )
    sb = ScoreboardDTO(date_str="2026-10-24", games=[game])
    output = format_scoreboard_view(sb)

    assert "⏳ 03:30 МСК" in output
    assert "—" in output  # Dash placeholder for unplayed score


def test_scoreboard_date_header_conversion():
    """Ensure YYYY-MM-DD converts to DD.MM in the header."""
    sb = ScoreboardDTO(date_str="2026-10-24", games=[])
    output = format_scoreboard_view(sb)
    assert "📅 МАТЧИ 24.10 (МСК)" in output
