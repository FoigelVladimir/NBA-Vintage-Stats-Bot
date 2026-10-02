"""Unit tests for Multi-Team Splits and TOT Trade Resolution in Career Stats."""
import pytest
from bot.schemas.stats import PlayerSeasonStatsDTO, TeamSeasonSplitDTO
from bot.services.nba_api_adapter import NBAApiAdapter


def test_resolve_career_totals_single_team_season():
    """Verify that a standard season with a single team produces non-traded record."""
    raw_rows = [
        {
            "SEASON_ID": "2023-24",
            "TEAM_ID": 1610612744,
            "TEAM_ABBREVIATION": "GSW",
            "PLAYER_AGE": 36,
            "GP": 74,
            "GS": 74,
            "MIN": 2421,
            "PTS": 1956,
            "REB": 330,
            "AST": 379,
            "STL": 54,
            "BLK": 25,
            "TOV": 206,
            "FG_PCT": 0.450,
            "FG3_PCT": 0.408,
            "FT_PCT": 0.923,
            "PLUS_MINUS": 222,
        }
    ]

    resolved = NBAApiAdapter._resolve_career_totals(raw_rows)
    assert len(resolved) == 1
    row = resolved[0]
    assert row["_is_traded"] is False
    assert row["_traded_teams"] == []
    assert row["_latest_team_id"] == 1610612744
    assert row["_splits"] == []
    assert row["_plus_minus_per_game"] == round(222 / 74, 1)

    dto = NBAApiAdapter._build_season_stats_dto(row)
    assert dto.season == "2023-24"
    assert dto.team_abbreviation == "GSW"
    assert dto.is_traded is False
    assert dto.traded_teams == []
    assert dto.latest_team_id == 1610612744
    assert dto.splits == []
    assert dto.plus_minus_per_game == 3.0


def test_resolve_career_totals_two_team_trade():
    """Verify that a player traded once in a season has TOT master row and 2 splits."""
    # Player traded from BKN to PHX in 2022-23 (e.g. Kevin Durant)
    raw_rows = [
        {
            "SEASON_ID": "2022-23",
            "TEAM_ID": 1610612751,
            "TEAM_ABBREVIATION": "BKN",
            "GP": 39,
            "PTS": 1158,
            "REB": 260,
            "AST": 207,
            "PLUS_MINUS": 160,
            "FG_PCT": 0.559,
            "FG3_PCT": 0.376,
            "FT_PCT": 0.934,
        },
        {
            "SEASON_ID": "2022-23",
            "TEAM_ID": 1610612756,
            "TEAM_ABBREVIATION": "PHX",
            "GP": 8,
            "PTS": 208,
            "REB": 51,
            "AST": 28,
            "PLUS_MINUS": 56,
            "FG_PCT": 0.570,
            "FG3_PCT": 0.537,
            "FT_PCT": 0.833,
        },
        {
            "SEASON_ID": "2022-23",
            "TEAM_ID": 0,
            "TEAM_ABBREVIATION": "TOT",
            "GP": 47,
            "PTS": 1366,
            "REB": 311,
            "AST": 235,
            "PLUS_MINUS": 216,
            "FG_PCT": 0.560,
            "FG3_PCT": 0.404,
            "FT_PCT": 0.919,
        },
    ]

    resolved = NBAApiAdapter._resolve_career_totals(raw_rows)
    assert len(resolved) == 1
    tot = resolved[0]
    assert tot["_is_traded"] is True
    assert tot["_traded_teams"] == ["BKN", "PHX"]
    assert tot["_latest_team_id"] == 1610612756
    assert len(tot["_splits"]) == 2

    # Verify individual team splits
    split_bkn = tot["_splits"][0]
    assert isinstance(split_bkn, TeamSeasonSplitDTO)
    assert split_bkn.team_abbreviation == "BKN"
    assert split_bkn.games_played == 39
    assert split_bkn.pts == round(1158 / 39, 1)
    assert split_bkn.reb == round(260 / 39, 1)
    assert split_bkn.plus_minus == round(160 / 39, 1)

    split_phx = tot["_splits"][1]
    assert isinstance(split_phx, TeamSeasonSplitDTO)
    assert split_phx.team_abbreviation == "PHX"
    assert split_phx.games_played == 8
    assert split_phx.pts == round(208 / 8, 1)
    assert split_phx.plus_minus == round(56 / 8, 1)

    # Build DTO
    dto = NBAApiAdapter._build_season_stats_dto(tot)
    assert dto.team_abbreviation == "TOT"
    assert dto.is_traded is True
    assert dto.traded_teams == ["BKN", "PHX"]
    assert dto.latest_team_id == 1610612756
    assert len(dto.splits) == 2
    assert dto.gp == 47
    assert dto.pts_per_game == round(1366 / 47, 1)
    assert dto.plus_minus_per_game == round(216 / 47, 1)


def test_resolve_career_totals_multi_season_with_trades():
    """Verify multiple seasons grouping where one season is traded and another is not."""
    raw_rows = [
        # 2021-22 non-traded
        {
            "SEASON_ID": "2021-22",
            "TEAM_ID": 1610612751,
            "TEAM_ABBREVIATION": "BKN",
            "GP": 55,
            "PTS": 1643,
            "REB": 407,
            "AST": 351,
            "PLUS_MINUS": 220,
            "FG_PCT": 0.518,
            "FG3_PCT": 0.383,
            "FT_PCT": 0.910,
        },
        # 2022-23 traded
        {
            "SEASON_ID": "2022-23",
            "TEAM_ID": 1610612751,
            "TEAM_ABBREVIATION": "BKN",
            "GP": 39,
            "PTS": 1158,
            "PLUS_MINUS": 160,
        },
        {
            "SEASON_ID": "2022-23",
            "TEAM_ID": 1610612756,
            "TEAM_ABBREVIATION": "PHX",
            "GP": 8,
            "PTS": 208,
            "PLUS_MINUS": 56,
        },
        {
            "SEASON_ID": "2022-23",
            "TEAM_ID": 0,
            "TEAM_ABBREVIATION": "TOT",
            "GP": 47,
            "PTS": 1366,
            "PLUS_MINUS": 216,
        },
    ]

    resolved = NBAApiAdapter._resolve_career_totals(raw_rows)
    assert len(resolved) == 2
    assert resolved[0]["SEASON_ID"] == "2021-22"
    assert resolved[0]["_is_traded"] is False
    assert resolved[1]["SEASON_ID"] == "2022-23"
    assert resolved[1]["_is_traded"] is True
    assert resolved[1]["_latest_team_id"] == 1610612756
