"""Regression checks for next-patch publication and screen behavior."""

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from bot.handlers.team import callback_toggle_favorite
from bot.keyboards.team import TeamNavCallback
from bot.schemas.scoreboard import ScoreboardDTO
from bot.services.source_observation import TransportEvidence
from bot.services.source_publication import build_source_observation


@pytest.mark.asyncio
async def test_favorite_captures_team_before_write_expiration():
    class Team:
        expired = False

        @property
        def full_name(self):
            assert not self.expired
            return "Boston Celtics"

        @property
        def conference(self):
            assert not self.expired
            return "East"

    team = Team()

    async def write(*args):
        team.expired = True

    callback = SimpleNamespace(
        from_user=SimpleNamespace(id=1),
        answer=AsyncMock(),
        message=SimpleNamespace(edit_reply_markup=AsyncMock()),
    )
    repo = SimpleNamespace(get_by_id=AsyncMock(return_value=team))
    prefs = SimpleNamespace(set_favorite_team=AsyncMock(side_effect=write))
    await callback_toggle_favorite(
        callback, TeamNavCallback(team_id=1610612738, action="fav_set"), repo, prefs
    )
    assert callback.answer.await_count == 1
    assert "добавлена" in callback.answer.call_args.args[0]
    callback.message.edit_reply_markup.assert_awaited_once()


@pytest.mark.asyncio
async def test_favorite_write_failure_does_not_claim_success():
    callback = SimpleNamespace(
        from_user=SimpleNamespace(id=1), answer=AsyncMock(), message=None
    )
    repo = SimpleNamespace(
        get_by_id=AsyncMock(
            return_value=SimpleNamespace(full_name="Boston", conference="East")
        )
    )
    prefs = SimpleNamespace(set_favorite_team=AsyncMock(side_effect=RuntimeError))
    await callback_toggle_favorite(
        callback, TeamNavCallback(team_id=1610612738, action="fav_set"), repo, prefs
    )
    assert "Не удалось" in callback.answer.call_args.args[0]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "source,coverage",
    [("nba_stats:scoreboardv3", "complete"), ("unverified", "partial")],
)
async def test_schedule_membership_certificate_without_box_statistics(source, coverage):
    result = await build_source_observation(
        "get_scoreboard",
        {"game_date": "2026-10-11"},
        ScoreboardDTO(date_str="2026-10-11", games=[]),
        TransportEvidence(
            responses=[
                {"source": source, "fetched_at": datetime.now(timezone.utc).isoformat()}
            ]
        ),
        transport=SimpleNamespace(),
        session_factory=None,
        prefer_web=False,
        daily_complete=False,
        no_results_reference=None,
        league_observations={},
    )
    assert result.coverage_status == coverage


def test_season_sections_keep_percent_units_and_unknowns():
    from bot.presentation.season_sections import display_number, season_sections
    from bot.schemas.stats import (
        PlayerAdvancedStatsDTO,
        PlayerBioDTO,
        PlayerSeasonStatsDTO,
    )

    season = PlayerSeasonStatsDTO(
        season="2023-24", gp=10, pts_per_game=12.3, fg_pct=0.5
    )
    advanced = PlayerAdvancedStatsDTO(
        season="2023-24", archive_metrics={"ORB%": 2.2, "BPM": -0.0001}
    )
    pages = season_sections(
        PlayerBioDTO(player_id=42, name="Test", photo_url=""),
        season,
        advanced,
        [],
        "2023-24",
    )
    assert len(pages) == 5 and "50%" in pages[1] and "2.2%" in pages[2]
    assert "−0" not in "".join(pages) and "-0" not in "".join(pages)
    assert display_number(None) == "—"
    assert all(len(page) < 3500 for page in pages)


@pytest.mark.parametrize(
    "field,league,year,rows,present,expected",
    [
        ("stl", "NBA", 1957, 10, 0, "not_recorded"),
        ("stl", "NBA", 2025, 10, 0, "source_gap"),
        ("stl", "ABA", 1968, 10, 0, "needs_evidence"),
        ("x3p", "NBA", 1979, 10, 0, "not_recorded"),
        ("jersey_num", "NBA", 1957, 10, 0, "needs_evidence"),
        ("stl", "NBA", 1957, 10, 1, "partial_source"),
        ("pts", "NBA", 2025, 10, 10, "source_present"),
    ],
)
def test_coverage_distinguishes_presence_from_truth(
    field, league, year, rows, present, expected
):
    from bot.domain.field_coverage import field_applicability

    assert field_applicability(field, league, year, rows, present) == expected


def test_legacy_box_retains_zero_and_missing_optional_counts():
    from bot.services.nba_response_parsers import parse_v2_boxscore

    headers = [
        "TEAM_ID",
        "PLAYER_ID",
        "PLAYER_NAME",
        "MIN",
        "PTS",
        "TO",
        "OREB",
        "DREB",
        "PF",
        "FGM",
        "FGA",
    ]
    data = {
        "resultSets": [
            {
                "name": "TeamStats",
                "headers": ["TEAM_ID", "TEAM_NAME", "TEAM_ABBREVIATION", "PTS"],
                "rowSet": [
                    [1610612761, "Raptors", "TOR", 10],
                    [1610612748, "Heat", "MIA", 20],
                ],
            },
            {
                "name": "PlayerStats",
                "headers": headers,
                "rowSet": [[1610612748, 42, "Test", "10:00", 20, 0, 1, 2, None, 5, 10]],
            },
        ]
    }
    box = parse_v2_boxscore(data, "0012600001")
    player = box.home_team.all_players[0]
    assert (
        player.tov,
        player.oreb,
        player.dreb,
        player.pf,
        player.fgm,
        player.fga,
    ) == (0, 1, 2, None, 5, 10)


def test_historical_keyboard_keeps_negative_id_and_00():
    from bot.keyboards.team import get_team_roster_kb
    from bot.schemas.team import RosterPlayerDTO

    kb = get_team_roster_kb(
        1610612738,
        [
            RosterPlayerDTO(
                player_id=-68285777462839,
                full_name="Bill Gabor",
                jersey_number="00",
                position="G",
            )
        ],
        season="1950-51",
        action="season_players",
    )
    assert "#00" in kb.inline_keyboard[0][0].text
    assert all(
        len(button.callback_data.encode()) <= 64
        for row in kb.inline_keyboard
        for button in row
        if button.callback_data
    )


def test_team_estimates_do_not_inherit_player_era_boundaries():
    from bot.domain.field_coverage import field_applicability
    assert field_applicability("tov", "NBA", 1975, 10, 0, "bref_team_totals") == "needs_evidence"


def test_keyboard_modules_do_not_access_storage():
    import ast
    from pathlib import Path
    directory = Path(__file__).resolve().parents[2] / "bot" / "keyboards"
    for path in directory.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        assert not any(isinstance(node, ast.ImportFrom) and (node.module or "").startswith("bot.database") for node in ast.walk(tree)), path


def test_archive_card_callback_keeps_page_and_fits_negative_identity():
    from types import SimpleNamespace

    from bot.keyboards.archive import ArchiveRosterCallback, get_archive_roster_kb
    from bot.keyboards.player import PlayerNavCallback, get_player_card_kb
    players = [SimpleNamespace(player_id=-68285777462839, full_name="Bill Gabor", position="G")] * 9
    keyboard = get_archive_roster_kb(1610612738, "1950-51", players, page=2)
    data = PlayerNavCallback.unpack(keyboard.inline_keyboard[0][0].callback_data)
    assert len(data.pack().encode()) <= 64
    card = get_player_card_kb(data.player_id, is_active=False, back_to=data.back_to)
    back = next(button for row in card.inline_keyboard for button in row if "ростер сезона" in button.text)
    restored = ArchiveRosterCallback.unpack(back.callback_data)
    assert restored.page == 2 and restored.season_id == "1950-51"
