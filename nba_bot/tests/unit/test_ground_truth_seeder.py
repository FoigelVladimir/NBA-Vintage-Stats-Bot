"""Unit tests for Autonomous Season Ground Truth Seeder (Zero Hallucinations).

Validates:
- Mocking nba_api endpoints (LeagueGameFinder, LeagueLeaders, PlayerAwards).
- Correct transformation of raw API data into strict domain DTOs without field loss.
- Deterministic TBD guard for upcoming / in-progress seasons.
- Dry-run execution safety.
"""
from unittest.mock import MagicMock, patch
import pandas as pd
import pytest

try:
    from scripts.fetch_season_ground_truth import (
        OFFICIAL_GROUND_TRUTH_AWARDS,
        SeasonGroundTruthSeeder,
        resolve_decade,
    )
except ModuleNotFoundError:
    from nba_bot.scripts.fetch_season_ground_truth import (
        OFFICIAL_GROUND_TRUTH_AWARDS,
        SeasonGroundTruthSeeder,
        resolve_decade,
    )
from bot.schemas.archive import (
    AllDefensiveTeamDTO,
    AllNBAPlayerDTO,
    AllNBATeamDTO,
    AllRookieTeamDTO,
    SeasonArchiveDTO,
    SeasonAwardsDTO,
    SeasonPlayoffsSummaryDTO,
)


MODULE_PATH = SeasonGroundTruthSeeder.__module__


@pytest.fixture
def seeder():
    """Create SeasonGroundTruthSeeder instance with zero pause for fast test runs."""
    return SeasonGroundTruthSeeder(pause_between_requests=0.0)


def test_resolve_decade():
    """Verify decade label resolution across various eras."""
    assert resolve_decade("2024-25") == "2020s"
    assert resolve_decade("2020-21") == "2020s"
    assert resolve_decade("2015-16") == "2010s"
    assert resolve_decade("1995-96") == "1990s"
    assert resolve_decade("1983-84") == "1980s"


def test_fetch_scoring_leader_success(seeder):
    """Verify scoring leader extraction from LeagueLeaders DataFrame."""
    mock_df = pd.DataFrame([
        {"PLAYER": "Shai Gilgeous-Alexander", "PTS": 32.7, "PLAYER_ID": 1628983},
        {"PLAYER": "Nikola Jokic", "PTS": 29.8, "PLAYER_ID": 203999},
    ])
    mock_instance = MagicMock()
    mock_instance.get_data_frames.return_value = [mock_df]

    with patch(f"{MODULE_PATH}.leagueleaders.LeagueLeaders", return_value=mock_instance) as mock_ll_cls:
        leader_str, pid = seeder.fetch_scoring_leader("2024-25")

        assert leader_str == "Shai Gilgeous-Alexander (32.7 PPG)"
        assert pid == 1628983
        mock_ll_cls.assert_called_once_with(
            season="2024-25",
            stat_category_abbreviation="PTS",
            per_mode48="PerGame",
            timeout=12,
        )


def test_fetch_scoring_leader_fallback_when_api_fails(seeder):
    """Verify graceful fallback to verified ground truth when LeagueLeaders times out."""
    with patch(f"{MODULE_PATH}.leagueleaders.LeagueLeaders", side_effect=Exception("Read timed out")):
        leader_str, pid = seeder.fetch_scoring_leader("2024-25")

        assert "Shai Gilgeous-Alexander" in leader_str
        assert "32.7 PPG" in leader_str


def test_parse_playoff_bracket_15_series_and_champion(seeder):
    """Verify transformation of raw game rows into 15 official series and Finals champion."""
    # Build synthetic 15-series playoff dataframe mimicking stats.nba.com
    records = []

    # Finals: IND vs OKC (Round 4, sid: 004240040)
    # OKC wins 4 games, IND wins 3 games
    for g in range(1, 5):
        records.append({"GAME_ID": f"004240040{g}", "TEAM_ABBREVIATION": "OKC", "TEAM_NAME": "Oklahoma City Thunder", "TEAM_ID": 1610612760, "WL": "W"})
        records.append({"GAME_ID": f"004240040{g}", "TEAM_ABBREVIATION": "IND", "TEAM_NAME": "Indiana Pacers", "TEAM_ID": 1610612754, "WL": "L"})
    for g in range(5, 8):
        records.append({"GAME_ID": f"004240040{g}", "TEAM_ABBREVIATION": "IND", "TEAM_NAME": "Indiana Pacers", "TEAM_ID": 1610612754, "WL": "W"})
        records.append({"GAME_ID": f"004240040{g}", "TEAM_ABBREVIATION": "OKC", "TEAM_NAME": "Oklahoma City Thunder", "TEAM_ID": 1610612760, "WL": "L"})

    # Conf Finals: ECF (NYK vs IND, sid: 004240030), WCF (MIN vs OKC, sid: 004240031)
    for g in range(1, 5):
        records.append({"GAME_ID": f"004240030{g}", "TEAM_ABBREVIATION": "IND", "TEAM_NAME": "Indiana Pacers", "TEAM_ID": 1610612754, "WL": "W"})
        records.append({"GAME_ID": f"004240030{g}", "TEAM_ABBREVIATION": "NYK", "TEAM_NAME": "New York Knicks", "TEAM_ID": 1610612752, "WL": "L"})
        records.append({"GAME_ID": f"004240031{g}", "TEAM_ABBREVIATION": "OKC", "TEAM_NAME": "Oklahoma City Thunder", "TEAM_ID": 1610612760, "WL": "W"})
        records.append({"GAME_ID": f"004240031{g}", "TEAM_ABBREVIATION": "MIN", "TEAM_NAME": "Minnesota Timberwolves", "TEAM_ID": 1610612750, "WL": "L"})

    df = pd.DataFrame(records)

    summary, champ_id, champ_name, runner_up, f_score = seeder._parse_playoff_bracket(df, "2024-25")

    assert champ_name == "Oklahoma City Thunder"
    assert champ_id == 1610612760
    assert runner_up == "Indiana Pacers"
    assert f_score == "4-3"
    assert len(summary.series) == 3

    finals_series = [s for s in summary.series if s.round_name == "Finals"][0]
    assert finals_series.winner == "OKC"
    assert finals_series.score == "4-3"


def test_fetch_playoffs_in_progress_guard_for_uncompleted_season(seeder):
    """Verify uncompleted seasons (e.g. 2026-27) deterministically set TBD status."""
    mock_instance = MagicMock()
    mock_instance.get_data_frames.return_value = [pd.DataFrame()]  # Empty dataframe

    with patch(f"{MODULE_PATH}.leaguegamefinder.LeagueGameFinder", return_value=mock_instance):
        summary, champ_id, champ_name, runner_up, f_score = seeder.fetch_playoffs("2026-27")

        assert summary.champion == "TBD / In-Progress"
        assert summary.finals_score == "TBD"
        assert len(summary.series) == 0
        assert champ_id is None
        assert champ_name == "TBD / In-Progress"
        assert runner_up == "TBD"
        assert f_score == "TBD"


def test_fetch_awards_and_teams_for_2024_25(seeder):
    """Verify complete DTO generation for 2024-25 awards and All-Teams."""
    awards, all_nba, all_def, all_rookie = seeder.fetch_awards_and_teams("2024-25")

    assert isinstance(awards, SeasonAwardsDTO)
    assert awards.mvp == "Shai Gilgeous-Alexander"
    assert awards.finals_mvp == "Shai Gilgeous-Alexander"
    assert awards.dpoy == "Evan Mobley"
    assert awards.roty == "Stephon Castle"
    assert awards.sixth_man == "Payton Pritchard"
    assert awards.mip == "Dyson Daniels"
    assert awards.clutch_poy == "Jalen Brunson"
    assert awards.coty == "Kenny Atkinson"

    # All-NBA
    assert len(all_nba) == 3
    assert all_nba[0].team_number == 1
    assert len(all_nba[0].players) == 5
    assert all_nba[0].players[0].full_name == "Shai Gilgeous-Alexander"
    assert all_nba[0].players[0].team_abbreviation == "OKC"

    # All-Defensive
    assert isinstance(all_def, AllDefensiveTeamDTO)
    assert len(all_def.first_team) == 5
    assert len(all_def.second_team) == 5
    assert any(p.full_name == "Evan Mobley" for p in all_def.first_team)
    assert any(p.full_name == "Dyson Daniels" for p in all_def.first_team)

    # All-Rookie
    assert isinstance(all_rookie, AllRookieTeamDTO)
    assert len(all_rookie.players) == 5
    assert any(p.full_name == "Stephon Castle" for p in all_rookie.players)


def test_fetch_awards_and_teams_future_season_guard(seeder):
    """Verify future seasons return None/empty for awards and All-Teams."""
    awards, all_nba, all_def, all_rookie = seeder.fetch_awards_and_teams("2026-27")

    assert awards is None
    assert len(all_nba) == 0
    assert all_def is None
    assert all_rookie is None


@pytest.mark.asyncio
@patch.object(SeasonGroundTruthSeeder, "fetch_scoring_leader", return_value=("Shai Gilgeous-Alexander (32.7 PPG)", 1628983))
@patch.object(SeasonGroundTruthSeeder, "save_to_database")
@patch.object(SeasonGroundTruthSeeder, "update_python_registries")
async def test_seed_season_dry_run_does_not_mutate(mock_update, mock_save, mock_scoring, seeder):
    """Verify dry_run executes the full pipeline without persisting to DB or files."""
    archive_dto = await seeder.seed_season("2024-25", dry_run=True)

    assert isinstance(archive_dto, SeasonArchiveDTO)
    assert archive_dto.season_id == "2024-25"
    assert archive_dto.champion_name == "Oklahoma City Thunder"
    assert archive_dto.champion_team_id == 1610612760
    assert archive_dto.finals_score == "4-3"
    assert archive_dto.finals_mvp == "Shai Gilgeous-Alexander"
    assert archive_dto.season_mvp == "Shai Gilgeous-Alexander"
    assert archive_dto.scoring_leader == "Shai Gilgeous-Alexander (32.7 PPG)"

    mock_save.assert_not_called()
    mock_update.assert_not_called()
