"""Unit tests for team schemas and DTO immutability."""
import pytest
from pydantic import ValidationError

from bot.schemas.team import (
    LeagueStandingsDTO,
    RosterPlayerDTO,
    TeamAdvancedStatsDTO,
    TeamRosterDTO,
    TeamSchema,
    TeamStandingEntryDTO,
)


def test_roster_player_dto_immutability():
    """Verify that RosterPlayerDTO is strictly frozen and immutable."""
    player = RosterPlayerDTO(
        player_id=1628369,
        full_name="Jayson Tatum",
        jersey_number="0",
        position="F-G",
        height="2.03 м (6'8\")",
        weight="95 кг (210 lbs)",
        experience="7",
    )
    assert player.player_id == 1628369
    assert player.full_name == "Jayson Tatum"

    with pytest.raises(ValidationError):
        player.position = "C"


def test_team_roster_dto_immutability():
    """Verify that TeamRosterDTO is strictly frozen."""
    p1 = RosterPlayerDTO(player_id=1, full_name="Player 1")
    p2 = RosterPlayerDTO(player_id=2, full_name="Player 2")
    roster = TeamRosterDTO(
        team_id=1610612738,
        team_name="Boston Celtics",
        season="2024-25",
        players=[p1, p2],
    )
    assert len(roster.players) == 2
    assert roster.team_name == "Boston Celtics"

    with pytest.raises(ValidationError):
        roster.season = "2023-24"


def test_team_standing_entry_dto():
    """Verify TeamStandingEntryDTO validation and field properties."""
    entry = TeamStandingEntryDTO(
        team_id=1610612738,
        team_name="Boston Celtics",
        abbreviation="BOS",
        conference="East",
        rank=1,
        wins=52,
        losses=14,
        win_pct=0.788,
        games_back="-",
        streak="W5",
        l10="8-2",
    )
    assert entry.rank == 1
    assert entry.win_pct == 0.788
    assert entry.streak == "W5"
    assert entry.games_back == "-"

    with pytest.raises(ValidationError):
        entry.wins = 53


def test_league_standings_dto():
    """Verify LeagueStandingsDTO separating East and West conferences."""
    e1 = TeamStandingEntryDTO(
        team_id=1, team_name="Celtics", abbreviation="BOS", conference="East",
        rank=1, wins=50, losses=15, win_pct=0.769, games_back="-", streak="W3", l10="7-3"
    )
    w1 = TeamStandingEntryDTO(
        team_id=2, team_name="Thunder", abbreviation="OKC", conference="West",
        rank=1, wins=49, losses=16, win_pct=0.754, games_back="-", streak="W2", l10="8-2"
    )
    standings = LeagueStandingsDTO(east=[e1], west=[w1], season="2024-25")

    assert len(standings.east) == 1
    assert len(standings.west) == 1
    assert standings.east[0].abbreviation == "BOS"
    assert standings.west[0].abbreviation == "OKC"


def test_team_advanced_stats_dto():
    """Verify TeamAdvancedStatsDTO fields, ranks, and immutability."""
    stats = TeamAdvancedStatsDTO(
        team_id=1610612738,
        team_name="Boston Celtics",
        pace=99.8,
        ortg=122.4,
        drtg=110.8,
        net_rating=11.6,
        pace_rank=18,
        ortg_rank=1,
        drtg_rank=3,
        pts_per_game=120.6,
        opp_pts_per_game=109.2,
    )
    assert stats.pace == 99.8
    assert stats.ortg_rank == 1
    assert stats.net_rating == 11.6
    assert stats.pts_per_game == 120.6

    with pytest.raises(ValidationError):
        stats.net_rating = 12.0


def test_team_schema_from_attributes():
    """Verify TeamSchema compatibility with SQLAlchemy ORM attributes."""
    class FakeORMTeam:
        id = 1610612747
        full_name = "Los Angeles Lakers"
        abbreviation = "LAL"
        conference = "West"
        division = "Pacific"

    schema = TeamSchema.model_validate(FakeORMTeam())
    assert schema.id == 1610612747
    assert schema.abbreviation == "LAL"
    assert schema.division == "Pacific"
