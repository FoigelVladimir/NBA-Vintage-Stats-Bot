"""Unit tests for polymorphic All-Star Game formats and evolution (Sprint 6.3)."""
import pytest
from pydantic import ValidationError

from bot.schemas.archive import (
    AllStarGameFormat,
    AllStarGameSummaryDTO,
    AllStarPlayerDTO,
    AllStarPlayerPerformanceDTO,
    resolve_all_star_format,
)


def test_all_star_game_format_enum_values():
    """Verify supported AllStarGameFormat enum members and values."""
    assert AllStarGameFormat.EAST_VS_WEST.value == "east_vs_west"
    assert AllStarGameFormat.CAPTAINS_DRAFT.value == "captains_draft"
    assert AllStarGameFormat.TOURNAMENT_4_TEAMS.value == "tournament_4_teams"


def test_resolve_classic_east_vs_west_format():
    """Verify classic era seasons (1951-2017) resolve to EAST_VS_WEST."""
    assert resolve_all_star_format("1995-96") == AllStarGameFormat.EAST_VS_WEST
    assert resolve_all_star_format("1987-88") == AllStarGameFormat.EAST_VS_WEST
    assert resolve_all_star_format("2002-03") == AllStarGameFormat.EAST_VS_WEST
    assert resolve_all_star_format("2015-16") == AllStarGameFormat.EAST_VS_WEST
    assert resolve_all_star_format("2016-17") == AllStarGameFormat.EAST_VS_WEST


def test_resolve_captains_draft_era():
    """Verify Captains Draft era (2018-2023) resolves to CAPTAINS_DRAFT."""
    assert resolve_all_star_format("2017-18") == AllStarGameFormat.CAPTAINS_DRAFT
    assert resolve_all_star_format("2018-19") == AllStarGameFormat.CAPTAINS_DRAFT
    assert resolve_all_star_format("2019-20") == AllStarGameFormat.CAPTAINS_DRAFT
    assert resolve_all_star_format("2020-21") == AllStarGameFormat.CAPTAINS_DRAFT
    assert resolve_all_star_format("2021-22") == AllStarGameFormat.CAPTAINS_DRAFT
    assert resolve_all_star_format("2022-23") == AllStarGameFormat.CAPTAINS_DRAFT


def test_resolve_2024_classic_return():
    """Verify 2024 All-Star Game (2023-24 season) returned to classic East vs West."""
    assert resolve_all_star_format("2023-24") == AllStarGameFormat.EAST_VS_WEST


def test_resolve_2025_four_team_tournament():
    """Verify 2025+ format (2024-25 season and beyond) adopts mini-tournament."""
    assert resolve_all_star_format("2024-25") == AllStarGameFormat.TOURNAMENT_4_TEAMS
    assert resolve_all_star_format("2025-26") == AllStarGameFormat.TOURNAMENT_4_TEAMS


def test_resolve_edge_cases_and_fallbacks():
    """Verify resolution with single-year strings or malformed inputs."""
    assert resolve_all_star_format("2020") == AllStarGameFormat.CAPTAINS_DRAFT
    assert resolve_all_star_format("1996") == AllStarGameFormat.EAST_VS_WEST
    assert resolve_all_star_format("2025") == AllStarGameFormat.TOURNAMENT_4_TEAMS
    assert resolve_all_star_format("invalid-string") == AllStarGameFormat.EAST_VS_WEST
    assert resolve_all_star_format("") == AllStarGameFormat.EAST_VS_WEST


def test_all_star_summary_dto_auto_resolution():
    """Verify AllStarGameSummaryDTO automatically resolves format_type if not explicitly passed."""
    summary_2020 = AllStarGameSummaryDTO(
        season_id="2019-20",
        team_1_name="Team LeBron",
        team_1_score=157,
        team_2_name="Team Giannis",
        team_2_score=155,
        mvp_name="Kawhi Leonard",
    )
    assert summary_2020.format_type == AllStarGameFormat.CAPTAINS_DRAFT

    summary_1996 = AllStarGameSummaryDTO(
        season_id="1995-96",
        team_1_name="Восток",
        team_1_score=129,
        team_2_name="Запад",
        team_2_score=118,
        mvp_name="Michael Jordan",
    )
    assert summary_1996.format_type == AllStarGameFormat.EAST_VS_WEST


def test_all_star_summary_dto_immutability():
    """Verify AllStarGameSummaryDTO is strictly frozen."""
    summary = AllStarGameSummaryDTO(
        season_id="2019-20",
        team_1_name="Team LeBron",
        team_1_score=157,
        team_2_name="Team Giannis",
        team_2_score=155,
        mvp_name="Kawhi Leonard",
        format_type=AllStarGameFormat.CAPTAINS_DRAFT,
    )
    with pytest.raises(ValidationError):
        summary.team_1_score = 160  # type: ignore[misc]

    with pytest.raises(ValidationError):
        summary.format_type = AllStarGameFormat.EAST_VS_WEST  # type: ignore[misc]


def test_all_star_summary_polymorphic_rosters_and_box_score():
    """Verify Captains Draft teams with custom roster groups and box score."""
    p1 = AllStarPlayerDTO(player_id=2544, full_name="LeBron James", team_name="LAL")
    p2 = AllStarPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", team_name="MIL")
    bs1 = AllStarPlayerPerformanceDTO(player_id=202695, full_name="Kawhi Leonard", team_name="Team LeBron", pts=30, reb=7, ast=4, fg3m=8)

    summary = AllStarGameSummaryDTO(
        season_id="2019-20",
        team_1_name="Team LeBron",
        team_1_score=157,
        team_2_name="Team Giannis",
        team_2_score=155,
        mvp_name="Kawhi Leonard",
        format_type=AllStarGameFormat.CAPTAINS_DRAFT,
        rosters={"Team LeBron": [p1], "Team Giannis": [p2]},
        box_score=[bs1],
    )

    assert "Team LeBron" in summary.rosters
    assert "Team Giannis" in summary.rosters
    assert len(summary.rosters["Team LeBron"]) == 1
    assert summary.rosters["Team LeBron"][0].full_name == "LeBron James"
    assert len(summary.box_score) == 1
    assert summary.box_score[0].pts == 30
    assert summary.box_score[0].fg3m == 8
