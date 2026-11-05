"""Regression checks for timezone truth and explicit application boundaries."""

import ast
import asyncio
import inspect
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from bot.domain.game_time import moscow_start, parse_eastern_start
from bot.domain.operation_registry import build_operation_registry
from bot.live.handlers import format_game_detail, render_live_view
from bot.presentation.grid_formatter import format_scoreboard_view, visual_len
from bot.schemas.scoreboard import GameScoreEntryDTO, GameStatus, ScoreboardDTO
from bot.services.handler_services import HandlerServices
from bot.live.screen_updates import LiveView


def game(start=None, **changes):
    values = dict(
        game_id="0012600042",
        home_team_id=1,
        away_team_id=2,
        home_team_name="Home",
        away_team_name="Away",
        home_team_tri="HOM",
        away_team_tri="AWY",
        status=GameStatus.SCHEDULED,
        start_time_utc=start,
    )
    return GameScoreEntryDTO(**(values | changes))


@pytest.mark.parametrize(
    "day,text,expected",
    [
        ("2026-10-12", "7:00 pm ET", "2026-10-12T23:00:00+00:00"),
        ("2026-01-12", "7:00 pm ET", "2026-01-13T00:00:00+00:00"),
        ("2026-10-12", "12:00 am ET", "2026-10-12T04:00:00+00:00"),
        ("2026-10-12", "12:00 pm ET", "2026-10-12T16:00:00+00:00"),
    ],
)
def test_eastern_start_respects_dst_and_noon(day, text, expected):
    assert parse_eastern_start(day, text).isoformat() == expected


@pytest.mark.parametrize(
    "text", ["TBD", "Final", "Q1 7:00", "00:00 pm ET", "25:00 pm ET"]
)
def test_unknown_start_is_not_midnight(text):
    assert parse_eastern_start("2026-10-12", text) is None


def test_schedule_and_detail_use_same_actual_moscow_start():
    item = game(
        datetime(2026, 10, 12, 23, tzinfo=timezone.utc), start_time_msk="00:00 МСК"
    )
    board = ScoreboardDTO(date_str="2026-10-12", games=[item])
    assert "13.10 02:00 МСК" in format_scoreboard_view(board)
    assert "13.10 02:00 МСК" in format_game_detail(item, board.date_str)
    assert "00:00 МСК" not in format_scoreboard_view(board)
    assert "LIVE" not in format_scoreboard_view(board)
    assert all(
        visual_len(line) <= 30 for line in format_scoreboard_view(board).splitlines()
    )


def test_absent_and_naive_start_do_not_claim_timezone():
    assert moscow_start(None) == "Время уточняется"
    assert moscow_start(None, "00:00 МСК") == "Время уточняется"
    assert moscow_start(None, "00 p.m. МСК") == "Время уточняется"
    assert moscow_start(datetime(2026, 10, 12, 23)) == "Время уточняется"
    board = ScoreboardDTO(date_str="2026-10-12", games=[game()])
    assert "Время уточняется" in format_scoreboard_view(board)
    assert "Начало:</b> Время уточняется" in format_game_detail(
        board.games[0], board.date_str
    )


@pytest.mark.parametrize(
    "entries,required",
    [
        ([("a", 1), ("a", 2)], {"a"}),
        ([("a", 1)], {"a", "b"}),
        ([("a", 1), ("b", 2)], {"a"}),
    ],
)
def test_registry_rejects_duplicate_missing_and_extra_operations(entries, required):
    with pytest.raises(ValueError):
        build_operation_registry(entries, required=required)


@pytest.mark.asyncio
async def test_two_live_renderers_use_their_explicit_dependencies():
    class Reads:
        def __init__(self, hour):
            self.hour = hour

        async def get_scoreboard(self, date):
            await asyncio.sleep(0)
            item = game(datetime(2026, 10, 12, self.hour, tzinfo=timezone.utc))
            return ScoreboardDTO(date_str=date, games=[item])

    original = inspect.unwrap(render_live_view)
    first = HandlerServices(Reads(20), SimpleNamespace(), SimpleNamespace())
    second = HandlerServices(Reads(23), SimpleNamespace(), SimpleNamespace())
    outputs = await asyncio.gather(
        original(LiveView("scoreboard", "2026-10-12"), services=first),
        original(LiveView("scoreboard", "2026-10-12"), services=second),
    )
    assert "12.10 23:00 МСК" in outputs[0].text
    assert "13.10 02:00 МСК" in outputs[1].text


@pytest.mark.parametrize(
    ("section", "callback"),
    [
        ("archive", "ArchiveNavCallback"),
        ("comparison", "CompareNavCallback"),
        ("glossary", "GlossaryNavCallback"),
        ("live", "ScoreboardNavCallback"),
        ("players", "PlayerNavCallback"),
        ("teams", "TeamNavCallback"),
    ],
)
def test_section_keyboards_import_directly_in_fresh_process(section, callback):
    code = (
        f"from bot.{section}.keyboards import {callback} as direct\n"
        f"from bot.keyboards import {callback} as exported\n"
        "assert direct is exported\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 0, result.stderr


def test_architecture_import_and_handler_boundaries():
    root = Path(__file__).resolve().parents[2] / "bot"
    for folder, forbidden in (
        (
            "domain",
            (
                "bot.database",
                "bot.services",
                "aiogram",
                "sqlalchemy",
                "requests",
                "aiohttp",
            ),
        ),
        ("database", (
            "bot.services", "bot.handlers", "bot.archive.handlers",
            "bot.players.handlers", "bot.teams.handlers", "bot.live.handlers",
            "bot.comparison.handlers", "bot.glossary.handlers",
        )),
    ):
        for path in (root / folder).rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    assert not node.module.startswith(forbidden), (path, node.module)
                elif isinstance(node, ast.Import):
                    assert all(
                        not alias.name.startswith(forbidden) for alias in node.names
                    ), path
    handler_paths = sorted((root / "handlers").glob("*.py"))
    handler_paths.extend(sorted(root.glob("*/handlers.py")))
    for path in handler_paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert node.module not in (
                    "sqlalchemy",
                    "bot.services.nba_api_adapter",
                    "bot.database.session",
                ), path
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in (
                    "LocalStatsProvider",
                    "NBAApiAdapter",
                    "create_async_engine",
                    "get_session",
                ), path


def test_pure_v2_parser_preserves_confirmed_starter_position():
    from bot.live.response_parsers import parse_v2_boxscore

    raw = {
        "resultSets": [
            {
                "name": "TeamStats",
                "headers": ["TEAM_ID", "TEAM_NAME", "TEAM_ABBREVIATION", "PTS"],
                "rowSet": [[1, "Away", "AWY", 2], [2, "Home", "HOM", 0]],
            },
            {
                "name": "PlayerStats",
                "headers": [
                    "TEAM_ID",
                    "PLAYER_ID",
                    "PLAYER_NAME",
                    "START_POSITION",
                    "COMMENT",
                    "MIN",
                    "PTS",
                    "REB",
                    "AST",
                    "STL",
                    "BLK",
                ],
                "rowSet": [
                    [1, 10, "Bench", "", "", "1:00", 0, 0, 0, 0, 0],
                    [1, 11, "Starter", "G", "", "2:00", 2, 0, 0, 0, 0],
                ],
            },
        ]
    }
    result = parse_v2_boxscore(raw, "0012600042")
    assert [p.player_id for p in result.away_team.starters] == [11]
    assert [p.player_id for p in result.away_team.bench] == [10]


@pytest.mark.parametrize("module", ["services/nba_response_parsers.py", "live/response_parsers.py"])
def test_response_parsers_have_no_storage_or_network_dependencies(module):
    path = Path(__file__).resolve().parents[2] / "bot" / module
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            assert not node.module.startswith(("bot.database", "requests", "aiohttp"))
        if isinstance(node, ast.Attribute):
            assert node.attr not in ("get_scoreboard", "connect", "execute", "request")


@pytest.mark.parametrize("present", [False, True])
def test_playoff_grid_fits_28_columns(present):
    import re
    from bot.schemas.archive import SeasonPlayoffsSummaryDTO, PlayoffsSeriesEntryDTO
    from bot.presentation.grid_formatter import format_playoffs_summary_view

    series = (
        [
            PlayoffsSeriesEntryDTO(
                round_name="NBA Finals",
                team_1="BOS",
                team_2="DAL",
                score="4-1",
                winner="BOS",
            )
        ]
        if present
        else []
    )
    value = SeasonPlayoffsSummaryDTO(
        season="2023-24", champion="BOS", finals_score="4-1", series=series
    )
    text = format_playoffs_summary_view(value)
    for grid in re.findall(r"<pre>(.*?)</pre>", text, re.DOTALL):
        assert all(visual_len(line) <= 28 for line in grid.splitlines())
