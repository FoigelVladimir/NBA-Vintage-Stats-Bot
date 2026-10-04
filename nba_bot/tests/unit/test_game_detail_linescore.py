"""Unit tests for monospace game detail linescore grid (quarter-by-quarter scoring table).

Verifies strict line width constraints (<= 29 chars), OT handling, live dashes,
scheduled game omission, and full format_game_detail integration.
"""
import re
import pytest

from bot.handlers.scoreboard import format_game_detail
from bot.presentation.grid_formatter import format_game_linescore_table
from bot.schemas.scoreboard import GameScoreEntryDTO, GameStatus


def _extract_pre_lines(text: str) -> list[str]:
    """Extract individual text lines from inside <pre>...</pre> block."""
    m = re.search(r"<pre>(.*?)</pre>", text, re.DOTALL)
    if not m:
        return []
    return [line for line in m.group(1).split("\n") if line]


def test_linescore_final_game_4_quarters():
    """Verify linescore grid for finished 4-quarter game (129:105)."""
    game = GameScoreEntryDTO(
        game_id="0022500001",
        away_team_id=1610612761,
        away_team_name="Toronto Raptors",
        away_team_tri="TOR",
        away_score=105,
        home_team_id=1610612748,
        home_team_name="Miami Heat",
        home_team_tri="MIA",
        home_score=129,
        status=GameStatus.FINAL,
        away_periods=[23, 32, 25, 25],
        home_periods=[41, 35, 19, 34],
    )

    table = format_game_linescore_table(game)
    assert table != "", "Table should not be empty for finished game"
    assert "<pre>" in table and "</pre>" in table

    lines = _extract_pre_lines(table)
    assert len(lines) == 4  # Header, separator, away row, home row

    # Assert header and columns
    assert "КОМ" in lines[0]
    assert "1" in lines[0] and "2" in lines[0] and "3" in lines[0] and "4" in lines[0]
    tokens = lines[0].split()
    assert "TOT" in tokens
    assert "OT" not in tokens

    # Assert teams and scores
    assert "TOR" in lines[2]
    assert "105" in lines[2]
    assert "MIA" in lines[3]
    assert "129" in lines[3]

    # Strict assertion: every line <= 29 chars
    for line in lines:
        assert len(line) <= 29, f"Line '{line}' exceeds 29 characters (length: {len(line)})"


def test_linescore_game_with_overtime():
    """Verify linescore grid for game with overtime (BOS 122 : 120 MIA OT)."""
    game = GameScoreEntryDTO(
        game_id="0022500002",
        away_team_id=1610612738,
        away_team_name="Boston Celtics",
        away_team_tri="BOS",
        away_score=122,
        home_team_id=1610612748,
        home_team_name="Miami Heat",
        home_team_tri="MIA",
        home_score=120,
        status=GameStatus.FINAL,
        game_clock="Final/OT",
        away_periods=[28, 25, 30, 27],
        away_ot=[12],
        home_periods=[26, 29, 24, 31],
        home_ot=[10],
    )

    table = format_game_linescore_table(game)
    assert table != ""
    lines = _extract_pre_lines(table)
    assert len(lines) == 4

    # Header must include OT
    assert "OT" in lines[0]
    assert "TOT" in lines[0]

    # Check scores in rows
    assert "BOS" in lines[2]
    assert "12" in lines[2]
    assert "122" in lines[2]

    assert "MIA" in lines[3]
    assert "10" in lines[3]
    assert "120" in lines[3]

    # Strict assertion: every line <= 29 chars
    for line in lines:
        assert len(line) <= 29, f"Line '{line}' exceeds 29 characters (length: {len(line)})"


def test_linescore_scheduled_game_returns_empty():
    """Verify scheduled game without scores returns empty string and detail card omits <pre>."""
    game = GameScoreEntryDTO(
        game_id="0022500003",
        away_team_id=1610612747,
        away_team_name="Los Angeles Lakers",
        away_team_tri="LAL",
        away_score=None,
        home_team_id=1610612744,
        home_team_name="Golden State Warriors",
        home_team_tri="GSW",
        home_score=None,
        status=GameStatus.SCHEDULED,
        start_time_msk="03:00 МСК",
        away_periods=[],
        home_periods=[],
    )

    table = format_game_linescore_table(game)
    assert table == "", "Scheduled game without scores must return empty string"

    detail_text = format_game_detail(game, "2026-10-04")
    assert "<pre>" not in detail_text
    assert "<b>Начало:</b> 03:00 МСК" in detail_text


def test_linescore_live_game_with_unplayed_quarters():
    """Verify live game displays dashes for quarters that haven't been played yet."""
    game = GameScoreEntryDTO(
        game_id="0022500004",
        away_team_id=1610612747,
        away_team_name="Los Angeles Lakers",
        away_team_tri="LAL",
        away_score=52,
        home_team_id=1610612744,
        home_team_name="Golden State Warriors",
        home_team_tri="GSW",
        home_score=61,
        status=GameStatus.LIVE,
        game_clock="Q2 03:15",
        away_periods=[28, 24],
        home_periods=[31, 30],
    )

    table = format_game_linescore_table(game)
    assert table != ""
    lines = _extract_pre_lines(table)
    assert len(lines) == 4

    # Quarters 3 and 4 should have dash '—'
    assert "—" in lines[2]
    assert "—" in lines[3]

    # Strict assertion: every line <= 29 chars
    for line in lines:
        assert len(line) <= 29, f"Line '{line}' exceeds 29 characters (length: {len(line)})"


def test_linescore_hard_assert_high_scoring_match_within_29_chars():
    """Verify even an extreme high-scoring triple OT game stays <= 29 chars."""
    game = GameScoreEntryDTO(
        game_id="0022500005",
        away_team_id=1610612743,
        away_team_name="Denver Nuggets",
        away_team_tri="DEN",
        away_score=184,
        home_team_id=1610612765,
        home_team_name="Detroit Pistons",
        home_team_tri="DET",
        home_score=186,
        status=GameStatus.FINAL,
        away_periods=[38, 36, 34, 37],
        away_ot=[39],  # Sum of OTs
        home_periods=[39, 35, 33, 38],
        home_ot=[41],
    )

    table = format_game_linescore_table(game)
    lines = _extract_pre_lines(table)
    for line in lines:
        assert len(line) <= 29, f"High scoring line '{line}' length {len(line)} > 29"


def test_format_game_detail_linescore_placement():
    """Verify format_game_detail places linescore table directly below the score line."""
    game = GameScoreEntryDTO(
        game_id="0022500006",
        away_team_id=1610612761,
        away_team_name="Toronto Raptors",
        away_team_tri="TOR",
        away_score=105,
        home_team_id=1610612748,
        home_team_name="Miami Heat",
        home_team_tri="MIA",
        home_score=129,
        status=GameStatus.FINAL,
        away_periods=[23, 32, 25, 25],
        home_periods=[41, 35, 19, 34],
        arena="Kaseya Center",
        series_note="MIA leads 1-0",
    )

    detail_text = format_game_detail(game, "2026-10-04")

    # Score line should appear
    assert "<b>Счет:</b> TOR 105 — 129 MIA" in detail_text

    # Linescore <pre> table should be present
    assert "<pre>" in detail_text
    assert "КОМ   1   2   3   4  TOT" in detail_text
    assert "</pre>" in detail_text

    # Arena and series note should be preserved
    assert "<b>Арена:</b> Kaseya Center" in detail_text
    assert "<b>Серия:</b> MIA leads 1-0" in detail_text

    # Order verification: Score -> Linescore -> Arena -> Series
    idx_score = detail_text.index("<b>Счет:</b>")
    idx_table = detail_text.index("<pre>")
    idx_arena = detail_text.index("<b>Арена:</b>")
    idx_series = detail_text.index("<b>Серия:</b>")
    assert idx_score < idx_table < idx_arena < idx_series


@pytest.mark.asyncio
async def test_adapter_scoreboard_extracts_periods_from_linescore():
    """Verify NBAApiAdapter.get_scoreboard extracts PTS_QTR1..4 and PTS_OT1 from LineScore."""
    from unittest.mock import AsyncMock
    from bot.services.nba_api_adapter import NBAApiAdapter

    adapter = NBAApiAdapter()
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    raw_data = {
        "resultSets": [
            {
                "name": "GameHeader",
                "headers": [
                    "GAME_DATE_EST", "GAME_SEQUENCE", "GAME_ID", "GAME_STATUS_ID",
                    "GAME_STATUS_TEXT", "GAMECODE", "HOME_TEAM_ID", "VISITOR_TEAM_ID",
                    "SEASON", "LIVE_PERIOD", "LIVE_PC_TIME", "ARENA_NAME", "WH_STATUS",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600001", 3, "Final/OT", "20261004/MIAORL",
                        1610612748, 1610612753, "2026", 5, "", "Kaseya Center", 1,
                    ],
                ],
            },
            {
                "name": "LineScore",
                "headers": [
                    "GAME_DATE_EST", "GAME_SEQUENCE", "GAME_ID", "TEAM_ID",
                    "TEAM_ABBREVIATION", "TEAM_CITY_NAME", "TEAM_NAME", "TEAM_WINS_LOSSES",
                    "PTS_QTR1", "PTS_QTR2", "PTS_QTR3", "PTS_QTR4",
                    "PTS_OT1", "PTS_OT2", "PTS_OT3", "PTS_OT4", "PTS_OT5",
                    "PTS_OT6", "PTS_OT7", "PTS_OT8", "PTS_OT9", "PTS_OT10", "PTS",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600001", 1610612748,
                        "MIA", "Miami", "Heat", "1-0",
                        26, 29, 24, 31,
                        10, None, None, None, None,
                        None, None, None, None, None, 120,
                    ],
                    [
                        "2026-10-04", 1, "0012600001", 1610612753,
                        "ORL", "Orlando", "Magic", "0-1",
                        28, 25, 30, 27,
                        12, None, None, None, None,
                        None, None, None, None, None, 122,
                    ],
                ],
            },
            {
                "name": "SeriesStandings",
                "headers": ["GAME_ID", "SERIES_LEADER"],
                "rowSet": [],
            },
        ]
    }

    adapter._execute_with_resilience = AsyncMock(return_value=raw_data)
    adapter._fetch_cdn_live_scoreboard = AsyncMock(return_value={})

    sb = await adapter.get_scoreboard("2026-10-04")
    assert len(sb.games) == 1
    g = sb.games[0]

    assert g.home_periods == [26, 29, 24, 31]
    assert g.home_ot == [10]
    assert g.home_score == 120

    assert g.away_periods == [28, 25, 30, 27]
    assert g.away_ot == [12]
    assert g.away_score == 122


@pytest.mark.asyncio
async def test_adapter_cdn_boxscore_extracts_periods():
    """Verify _parse_cdn_or_v3_boxscore_data extracts periods and ot into TeamBoxScoreDTO."""
    from bot.services.nba_api_adapter import NBAApiAdapter

    adapter = NBAApiAdapter()
    cdn_data = {
        "gameId": "0022500001",
        "gameStatus": 3,
        "gameStatusText": "Final",
        "homeTeam": {
            "teamId": 1610612748,
            "teamName": "Heat",
            "teamCity": "Miami",
            "teamTricode": "MIA",
            "score": 129,
            "periods": [
                {"period": 1, "periodType": "REGULAR", "score": 41},
                {"period": 2, "periodType": "REGULAR", "score": 35},
                {"period": 3, "periodType": "REGULAR", "score": 19},
                {"period": 4, "periodType": "REGULAR", "score": 34},
            ],
            "players": [
                {
                    "personId": 202710,
                    "name": "Jimmy Butler",
                    "position": "F",
                    "played": "1",
                    "statistics": {"points": 30, "minutes": "PT34M12.00S"},
                }
            ],
        },
        "awayTeam": {
            "teamId": 1610612761,
            "teamName": "Raptors",
            "teamCity": "Toronto",
            "teamTricode": "TOR",
            "score": 105,
            "periods": [
                {"period": 1, "periodType": "REGULAR", "score": 23},
                {"period": 2, "periodType": "REGULAR", "score": 32},
                {"period": 3, "periodType": "REGULAR", "score": 25},
                {"period": 4, "periodType": "REGULAR", "score": 25},
            ],
            "players": [
                {
                    "personId": 1627783,
                    "name": "Pascal Siakam",
                    "position": "F",
                    "played": "1",
                    "statistics": {"points": 24, "minutes": "PT32M10.00S"},
                }
            ],
        },
    }

    box = await adapter._parse_cdn_or_v3_boxscore_data(cdn_data, "0022500001")
    assert box is not None
    assert box.home_team.periods == [41, 35, 19, 34]
    assert box.home_team.ot == []
    assert box.away_team.periods == [23, 32, 25, 25]
    assert box.away_team.ot == []

