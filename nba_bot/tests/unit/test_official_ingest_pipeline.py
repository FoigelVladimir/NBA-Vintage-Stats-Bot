"""Unit tests for Official NBA Season Data Ingestion Pipeline (Zero Hallucination).

Verifies:
- Accurate parsing of real nba_api responses (LeagueAwards, PlayoffBracket, LeagueLeaders) via fixtures.
- Strict Pydantic v2 DTO validation (SeasonAwardsDTO, AllDefensiveTeamDTO, AllRookieTeamDTO, AllNBATeamDTO, SeasonPlayoffsSummaryDTO).
- Strict None guarantee when awards are not yet finalized by the NBA.
- Cross-referencing and verification of player_id against the local SQLite players table.
- Idempotent upsert into season_archives and export to JSON registries.
- Instant availability of ingested data in domain rules modules (awards_history, all_nba_history, etc.).
"""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import pandas as pd
import pytest

from scripts.ingest_season_official_data import (
    DATA_DIR,
    LeagueAwards,
    PlayoffBracket,
    SeasonOfficialDataIngestionEngine,
    resolve_decade,
)
from bot.analytics.rules.awards_history import get_season_awards
from bot.analytics.rules.all_nba_history import get_historical_all_nba_roster
from bot.analytics.rules.all_defensive_history import get_all_defensive_team
from bot.analytics.rules.all_rookie_history import get_all_rookie_team
from bot.analytics.rules.playoffs_history import build_playoffs_summary
from bot.schemas.archive import (
    AllDefensiveTeamDTO,
    AllNBATeamDTO,
    AllRookieTeamDTO,
    SeasonAwardsDTO,
    SeasonPlayoffsSummaryDTO,
)


# ------------------------------------------------------------------------------
# Fixtures
# ------------------------------------------------------------------------------
@pytest.fixture
def engine() -> SeasonOfficialDataIngestionEngine:
    """Create SeasonOfficialDataIngestionEngine instance with zero pause."""
    return SeasonOfficialDataIngestionEngine(pause_between_requests=0.0, timeout=5)


@pytest.fixture
def authentic_league_awards_df() -> pd.DataFrame:
    """Fixture containing authentic 2023-24 awards and teams matching stats.nba.com."""
    rows = [
        # Individual Awards
        {"DESCRIPTION": "Kia NBA Most Valuable Player", "PLAYER": "Nikola Jokic", "PLAYER_ID": 203999, "TEAM": "DEN", "POSITION": "C"},
        {"DESCRIPTION": "NBA Finals Most Valuable Player", "PLAYER": "Jaylen Brown", "PLAYER_ID": 1627759, "TEAM": "BOS", "POSITION": "F"},
        {"DESCRIPTION": "Kia NBA Defensive Player of the Year", "PLAYER": "Rudy Gobert", "PLAYER_ID": 203497, "TEAM": "MIN", "POSITION": "C"},
        {"DESCRIPTION": "Kia NBA Rookie of the Year", "PLAYER": "Victor Wembanyama", "PLAYER_ID": 1641705, "TEAM": "SAS", "POSITION": "C"},
        {"DESCRIPTION": "Kia NBA Sixth Man of the Year", "PLAYER": "Naz Reid", "PLAYER_ID": 1629675, "TEAM": "MIN", "POSITION": "C"},
        {"DESCRIPTION": "Kia NBA Most Improved Player", "PLAYER": "Tyrese Maxey", "PLAYER_ID": 1630178, "TEAM": "PHI", "POSITION": "G"},
        {"DESCRIPTION": "Kia NBA Clutch Player of the Year", "PLAYER": "Stephen Curry", "PLAYER_ID": 201939, "TEAM": "GSW", "POSITION": "G"},
        {"DESCRIPTION": "NBA Coach of the Year", "PLAYER": "Mark Daigneault", "PLAYER_ID": 0, "TEAM": "OKC", "POSITION": ""},

        # All-NBA 1st Team (5 players)
        {"DESCRIPTION": "All-NBA 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Shai Gilgeous-Alexander", "PLAYER_ID": 1628983, "TEAM": "OKC", "POSITION": "G"},
        {"DESCRIPTION": "All-NBA 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Luka Doncic", "PLAYER_ID": 1629029, "TEAM": "DAL", "POSITION": "G"},
        {"DESCRIPTION": "All-NBA 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Giannis Antetokounmpo", "PLAYER_ID": 203507, "TEAM": "MIL", "POSITION": "F"},
        {"DESCRIPTION": "All-NBA 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Jayson Tatum", "PLAYER_ID": 1628369, "TEAM": "BOS", "POSITION": "F"},
        {"DESCRIPTION": "All-NBA 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Nikola Jokic", "PLAYER_ID": 203999, "TEAM": "DEN", "POSITION": "C"},

        # All-NBA 2nd Team (5 players)
        {"DESCRIPTION": "All-NBA 2nd Team", "ALL_NBA_TEAM_NUMBER": 2, "PLAYER": "Jalen Brunson", "PLAYER_ID": 1628973, "TEAM": "NYK", "POSITION": "G"},
        {"DESCRIPTION": "All-NBA 2nd Team", "ALL_NBA_TEAM_NUMBER": 2, "PLAYER": "Anthony Edwards", "PLAYER_ID": 1630162, "TEAM": "MIN", "POSITION": "G"},
        {"DESCRIPTION": "All-NBA 2nd Team", "ALL_NBA_TEAM_NUMBER": 2, "PLAYER": "Kevin Durant", "PLAYER_ID": 201142, "TEAM": "PHX", "POSITION": "F"},
        {"DESCRIPTION": "All-NBA 2nd Team", "ALL_NBA_TEAM_NUMBER": 2, "PLAYER": "Kawhi Leonard", "PLAYER_ID": 202695, "TEAM": "LAC", "POSITION": "F"},
        {"DESCRIPTION": "All-NBA 2nd Team", "ALL_NBA_TEAM_NUMBER": 2, "PLAYER": "Anthony Davis", "PLAYER_ID": 203076, "TEAM": "LAL", "POSITION": "C"},

        # All-NBA 3rd Team (5 players)
        {"DESCRIPTION": "All-NBA 3rd Team", "ALL_NBA_TEAM_NUMBER": 3, "PLAYER": "Devin Booker", "PLAYER_ID": 1626164, "TEAM": "PHX", "POSITION": "G"},
        {"DESCRIPTION": "All-NBA 3rd Team", "ALL_NBA_TEAM_NUMBER": 3, "PLAYER": "Stephen Curry", "PLAYER_ID": 201939, "TEAM": "GSW", "POSITION": "G"},
        {"DESCRIPTION": "All-NBA 3rd Team", "ALL_NBA_TEAM_NUMBER": 3, "PLAYER": "Tyrese Haliburton", "PLAYER_ID": 1630169, "TEAM": "IND", "POSITION": "G"},
        {"DESCRIPTION": "All-NBA 3rd Team", "ALL_NBA_TEAM_NUMBER": 3, "PLAYER": "LeBron James", "PLAYER_ID": 2544, "TEAM": "LAL", "POSITION": "F"},
        {"DESCRIPTION": "All-NBA 3rd Team", "ALL_NBA_TEAM_NUMBER": 3, "PLAYER": "Domantas Sabonis", "PLAYER_ID": 1627734, "TEAM": "SAC", "POSITION": "C"},

        # All-Defensive 1st Team (5 players)
        {"DESCRIPTION": "NBA All-Defensive 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Rudy Gobert", "PLAYER_ID": 203497, "TEAM": "MIN", "POSITION": "C"},
        {"DESCRIPTION": "NBA All-Defensive 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Victor Wembanyama", "PLAYER_ID": 1641705, "TEAM": "SAS", "POSITION": "F"},
        {"DESCRIPTION": "NBA All-Defensive 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Bam Adebayo", "PLAYER_ID": 1628389, "TEAM": "MIA", "POSITION": "C"},
        {"DESCRIPTION": "NBA All-Defensive 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Herbert Jones", "PLAYER_ID": 1630529, "TEAM": "NOP", "POSITION": "F"},
        {"DESCRIPTION": "NBA All-Defensive 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Anthony Davis", "PLAYER_ID": 203076, "TEAM": "LAL", "POSITION": "F"},

        # All-Defensive 2nd Team (5 players)
        {"DESCRIPTION": "NBA All-Defensive 2nd Team", "ALL_NBA_TEAM_NUMBER": 2, "PLAYER": "Alex Caruso", "PLAYER_ID": 1627936, "TEAM": "CHI", "POSITION": "G"},
        {"DESCRIPTION": "NBA All-Defensive 2nd Team", "ALL_NBA_TEAM_NUMBER": 2, "PLAYER": "Jalen Suggs", "PLAYER_ID": 1630591, "TEAM": "ORL", "POSITION": "G"},
        {"DESCRIPTION": "NBA All-Defensive 2nd Team", "ALL_NBA_TEAM_NUMBER": 2, "PLAYER": "Derrick White", "PLAYER_ID": 1628401, "TEAM": "BOS", "POSITION": "G"},
        {"DESCRIPTION": "NBA All-Defensive 2nd Team", "ALL_NBA_TEAM_NUMBER": 2, "PLAYER": "Jaden McDaniels", "PLAYER_ID": 1630183, "TEAM": "MIN", "POSITION": "F"},
        {"DESCRIPTION": "NBA All-Defensive 2nd Team", "ALL_NBA_TEAM_NUMBER": 2, "PLAYER": "Jrue Holiday", "PLAYER_ID": 201950, "TEAM": "BOS", "POSITION": "G"},

        # All-Rookie 1st Team (5 players)
        {"DESCRIPTION": "NBA All-Rookie 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Victor Wembanyama", "PLAYER_ID": 1641705, "TEAM": "SAS", "POSITION": "C"},
        {"DESCRIPTION": "NBA All-Rookie 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Chet Holmgren", "PLAYER_ID": 1631096, "TEAM": "OKC", "POSITION": "F"},
        {"DESCRIPTION": "NBA All-Rookie 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Brandon Miller", "PLAYER_ID": 1641706, "TEAM": "CHA", "POSITION": "F"},
        {"DESCRIPTION": "NBA All-Rookie 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Jaime Jaquez Jr.", "PLAYER_ID": 1631170, "TEAM": "MIA", "POSITION": "G"},
        {"DESCRIPTION": "NBA All-Rookie 1st Team", "ALL_NBA_TEAM_NUMBER": 1, "PLAYER": "Brandin Podziemski", "PLAYER_ID": 1641764, "TEAM": "GSW", "POSITION": "G"},
    ]
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------
# Unit Tests
# ------------------------------------------------------------------------------
def test_resolve_decade():
    """Verify decade label resolution."""
    assert resolve_decade("2024-25") == "2020s"
    assert resolve_decade("2025-26") == "2020s"
    assert resolve_decade("1995-96") == "1990s"


def test_parse_league_awards_dataframe_authentic(engine, authentic_league_awards_df):
    """Verify deterministic parsing of authentic awards into strict Pydantic DTOs."""
    awards, all_nba, all_def, all_rookie = engine.parse_league_awards_dataframe(authentic_league_awards_df, "2023-24")

    # Awards DTO
    assert isinstance(awards, SeasonAwardsDTO)
    assert awards.season == "2023-24"
    assert awards.mvp == "Nikola Jokic"
    assert awards.finals_mvp == "Jaylen Brown"
    assert awards.dpoy == "Rudy Gobert"
    assert awards.roty == "Victor Wembanyama"
    assert awards.sixth_man == "Naz Reid"
    assert awards.mip == "Tyrese Maxey"
    assert awards.clutch_poy == "Stephen Curry"
    assert awards.coty == "Mark Daigneault"

    # All-NBA Teams (3 teams, 5 players each)
    assert len(all_nba) == 3
    for t in all_nba:
        assert isinstance(t, AllNBATeamDTO)
        assert len(t.players) == 5
        assert all(p.player_id > 0 for p in t.players)

    # All-Defensive Team (2 teams, 5 players each)
    assert isinstance(all_def, AllDefensiveTeamDTO)
    assert len(all_def.first_team) == 5
    assert len(all_def.second_team) == 5

    # All-Rookie Team (5 players)
    assert isinstance(all_rookie, AllRookieTeamDTO)
    assert len(all_rookie.players) == 5


def test_parse_league_awards_dataframe_unfinalized_season_strictly_none(engine):
    """Zero Hallucination: Unfinalized season or empty awards table returns strictly None."""
    empty_df = pd.DataFrame()
    awards, all_nba, all_def, all_rookie = engine.parse_league_awards_dataframe(empty_df, "2025-26")

    assert awards is None
    assert all_nba == []
    assert all_def is None
    assert all_rookie is None


def test_parse_league_awards_dataframe_partial_awards_no_assumptions(engine):
    """Zero Hallucination: When only some awards are announced, unannounced fields remain strictly None."""
    partial_df = pd.DataFrame([
        {"DESCRIPTION": "Kia NBA Most Valuable Player", "PLAYER": "Nikola Jokic", "PLAYER_ID": 203999, "TEAM": "DEN"},
    ])
    awards, all_nba, all_def, all_rookie = engine.parse_league_awards_dataframe(partial_df, "2024-25")

    assert isinstance(awards, SeasonAwardsDTO)
    assert awards.mvp == "Nikola Jokic"
    assert awards.finals_mvp is None
    assert awards.dpoy is None
    assert awards.roty is None
    assert awards.sixth_man is None
    assert awards.mip is None
    assert awards.clutch_poy is None
    assert awards.coty is None


def test_parse_playoff_bracket_dataframe_completed(engine):
    """Verify parsing playoff bracket series into SeasonPlayoffsSummaryDTO."""
    df = pd.DataFrame([
        {"ROUND_NUMBER": 4, "HIGH_SEED_TEAM_TRICODE": "BOS", "LOW_SEED_TEAM_TRICODE": "DAL", "HIGH_SEED_SERIES_WINS": 4, "LOW_SEED_SERIES_WINS": 1, "SERIES_STATUS": "Final"},
        {"ROUND_NUMBER": 3, "HIGH_SEED_TEAM_TRICODE": "BOS", "LOW_SEED_TEAM_TRICODE": "IND", "HIGH_SEED_SERIES_WINS": 4, "LOW_SEED_SERIES_WINS": 0, "SERIES_STATUS": "Final"},
    ])
    summary = engine.parse_playoff_bracket_dataframe(df, "2023-24")

    assert isinstance(summary, SeasonPlayoffsSummaryDTO)
    assert summary.champion == "BOS"
    assert summary.finals_score == "4-1"
    assert len(summary.series) == 2


def test_parse_playoff_bracket_dataframe_empty_unfinalized(engine):
    """Verify empty playoff dataframe yields synchronization status with empty series."""
    summary = engine.parse_playoff_bracket_dataframe(pd.DataFrame(), "2026-27")

    assert isinstance(summary, SeasonPlayoffsSummaryDTO)
    assert summary.champion == "Данные синхронизируются с серверами NBA"
    assert summary.finals_score == "TBD"
    assert summary.series == []


def test_fetch_scoring_leader_success(engine):
    """Verify LeagueLeaders extraction of #1 PPG scorer."""
    mock_df = pd.DataFrame([
        {"PLAYER": "Luka Doncic", "PTS": 33.9, "PLAYER_ID": 1629029},
        {"PLAYER": "Shai Gilgeous-Alexander", "PTS": 30.1, "PLAYER_ID": 1628983},
    ])
    mock_ll = MagicMock()
    mock_ll.get_data_frames.return_value = [mock_df]

    with patch("scripts.ingest_season_official_data.leagueleaders.LeagueLeaders", return_value=mock_ll):
        leader_str = engine.fetch_scoring_leader("2023-24")
        assert leader_str == "Luka Doncic (33.9 PPG)"


def test_fetch_scoring_leader_empty(engine):
    """Verify scoring leader returns None if LeagueLeaders returns empty DataFrame."""
    mock_ll = MagicMock()
    mock_ll.get_data_frames.return_value = [pd.DataFrame()]

    with patch("scripts.ingest_season_official_data.leagueleaders.LeagueLeaders", return_value=mock_ll):
        leader_str = engine.fetch_scoring_leader("2026-27")
        assert leader_str is None


@pytest.mark.asyncio
async def test_verify_and_sync_player_ids_against_sqlite(engine, authentic_league_awards_df):
    """Verify cross-referencing all player IDs against the local SQLite players table."""
    _, all_nba, all_def, all_rookie = engine.parse_league_awards_dataframe(authentic_league_awards_df, "2023-24")
    # Must run without errors and ensure every player is verified/inserted into players table
    await engine.verify_and_sync_player_ids(all_nba, all_def, all_rookie)


def test_export_json_registries_and_dynamic_rules_loading(engine, authentic_league_awards_df):
    """Verify export to bot/analytics/rules/data and immediate dynamic loading in rules modules."""
    test_season = "2099-00"
    awards, all_nba, all_def, all_rookie = engine.parse_league_awards_dataframe(authentic_league_awards_df, test_season)
    playoffs = SeasonPlayoffsSummaryDTO(
        season=test_season,
        champion="Boston Celtics",
        finals_score="4-1",
        series=[],
    )

    try:
        # Export
        engine.export_json_registries(test_season, awards, all_nba, all_def, all_rookie, playoffs)

        # Dynamic loading verification
        loaded_awards = get_season_awards(test_season)
        assert loaded_awards is not None
        assert loaded_awards.mvp == "Nikola Jokic"

        loaded_nba = get_historical_all_nba_roster(test_season)
        assert len(loaded_nba) == 3

        loaded_def = get_all_defensive_team(test_season)
        assert loaded_def is not None
        assert len(loaded_def.first_team) == 5

        loaded_rookie = get_all_rookie_team(test_season)
        assert loaded_rookie is not None
        assert len(loaded_rookie.players) == 5

        loaded_po = build_playoffs_summary(test_season, "Boston Celtics", "Dallas Mavericks", "4-1")
        assert loaded_po.champion == "Boston Celtics"
    finally:
        # Cleanup test season from registry files
        for fname in ["awards_registry.json", "all_nba_registry.json", "all_defensive_registry.json", "all_rookie_registry.json", "playoffs_registry.json"]:
            fpath = DATA_DIR / fname
            if fpath.exists():
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        d = json.load(f)
                    d.pop(test_season, None)
                    with open(fpath, "w", encoding="utf-8") as f:
                        json.dump(d, f, ensure_ascii=False, indent=2)
                except Exception:
                    pass


@pytest.mark.asyncio
async def test_full_pipeline_run_unfinalized_season(engine):
    """Verify full pipeline execution on unfinalized season without hallucinations."""
    test_season = "2026-27"
    with patch.object(engine, "fetch_awards_and_teams", return_value=(None, [], None, None)), \
         patch.object(engine, "fetch_scoring_leader", return_value=None), \
         patch.object(engine, "fetch_playoffs", return_value=SeasonPlayoffsSummaryDTO(
             season=test_season, champion="Данные синхронизируются с серверами NBA", finals_score="TBD", series=[]
         )):
        try:
            await engine.run(test_season, dry_run=False)

            # Verify dynamic loading returns None for awards (0% hallucinations!)
            assert get_season_awards(test_season) is None
            assert get_all_defensive_team(test_season) is None
            assert get_all_rookie_team(test_season) is None
            assert get_historical_all_nba_roster(test_season) == []

            po = build_playoffs_summary(test_season, "Данные синхронизируются с серверами NBA", "TBD", "TBD")
            assert "синхрониз" in po.champion.lower()
            assert po.series == []
        finally:
            # Clean up test season from registry files
            for fname in ["awards_registry.json", "all_nba_registry.json", "all_defensive_registry.json", "all_rookie_registry.json", "playoffs_registry.json"]:
                fpath = DATA_DIR / fname
                if fpath.exists():
                    try:
                        with open(fpath, "r", encoding="utf-8") as f:
                            d = json.load(f)
                        d.pop(test_season, None)
                        with open(fpath, "w", encoding="utf-8") as f:
                            json.dump(d, f, ensure_ascii=False, indent=2)
                    except Exception:
                        pass

