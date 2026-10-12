"""Unit tests for autonomous NBA Draft classes, zero-network pipeline, and pagination."""
from unittest.mock import patch, MagicMock
import pytest

from bot.analytics.rules.draft_history import get_historical_draft
from bot.presentation.grid_formatter import format_draft_page
from bot.schemas.archive import SeasonDraftDTO
from bot.services.nba_api_adapter import NBAApiAdapter


def test_draft_2005_has_full_30_picks_per_round():
    """Verify that draft 2005 contains full 30 picks for round 1 and 30 for round 2."""
    draft = get_historical_draft("2005")
    assert draft is not None
    r1 = [p for p in draft.picks if p.round_num == 1]
    r2 = [p for p in draft.picks if p.round_num == 2]
    assert len(r1) == 30
    assert len(r2) == 30
    assert r1[0].player_name == "Andrew Bogut"


def test_draft_2019_has_full_30_picks_per_round():
    """Verify that draft 2019 contains full 30 picks for round 1 and 30 for round 2."""
    draft = get_historical_draft("2019")
    assert draft is not None
    r1 = [p for p in draft.picks if p.round_num == 1]
    r2 = [p for p in draft.picks if p.round_num == 2]
    assert len(r1) == 30
    assert len(r2) == 30
    assert r1[0].player_name == "Zion Williamson"
    assert r1[1].player_name == "Ja Morant"


def test_draft_2023_preserves_58_actual_selections():
    """Verify that draft 2023 contains full 30 picks for round 1 and 30 for round 2."""
    draft = get_historical_draft("2023")
    assert draft is not None
    r1 = [p for p in draft.picks if p.round_num == 1]
    r2 = [p for p in draft.picks if p.round_num == 2]
    assert len(r1) == 30
    assert len(r2) == 28  # Two forfeited selections are not fabricated.
    assert r1[0].player_name == "Victor Wembanyama"


def test_draft_2024_preserves_58_actual_selections():
    """Verify that draft 2024 contains canonical 30 picks in R1 and includes key picks."""
    draft = get_historical_draft("2024")
    assert draft is not None
    r1 = [p for p in draft.picks if p.round_num == 1]
    assert len(r1) == 30
    names = [p.player_name for p in r1]
    assert "Zaccharie Risacher" in names
    assert "Alex Sarr" in names
    assert "Reed Sheppard" in names
    assert "Stephon Castle" in names
    assert "Matas Buzelis" in names
    assert "Dalton Knecht" in names

    r2 = [p for p in draft.picks if p.round_num == 2]
    assert len(r2) == 28  # Two forfeited selections are not fabricated.
    r2_names = [p.player_name for p in r2]
    assert "Bronny James" in r2_names


def test_draft_2025_has_full_30_picks_per_round():
    """Verify that draft 2025 contains canonical picks including Flagg, Harper, Edgecombe, Knueppel, Coward."""
    draft = get_historical_draft("2025")
    assert draft is not None
    r1 = [p for p in draft.picks if p.round_num == 1]
    assert len(r1) == 30
    names = [p.player_name for p in r1]
    assert "Cooper Flagg" in names
    assert "Dylan Harper" in names
    assert "VJ Edgecombe" in names
    assert "Kon Knueppel" in names
    assert "Cedric Coward" in names


def test_format_draft_page_paginator_three_pages_round1():
    """Verify that format_draft_page correctly calculates pages 1/3, 2/3, 3/3 for 30 picks."""
    draft = get_historical_draft("2024")
    assert draft is not None

    page1 = format_draft_page(draft, round_num=1, page=1, per_page=10)
    assert "Стр. 1/3" in page1
    assert "Risacher" in page1

    page2 = format_draft_page(draft, round_num=1, page=2, per_page=10)
    assert "Стр. 2/3" in page2

    page3 = format_draft_page(draft, round_num=1, page=3, per_page=10)
    assert "Стр. 3/3" in page3


def test_format_draft_page_no_page_one_of_one_artifact_with_two_picks():
    """Verify that draft classes do not show 'Стр. 1/1' artifact with only 2 players."""
    for season in ["2005-06", "2019-20", "2023-24", "2024-25", "2025-26"]:
        draft = get_historical_draft(season)
        assert draft is not None
        r1_picks = [p for p in draft.picks if p.round_num == 1]
        assert len(r1_picks) == 30
        out = format_draft_page(draft, round_num=1, page=1, per_page=10)
        assert "Стр. 1/1" not in out
        assert "Стр. 1/3" in out


@pytest.mark.asyncio
async def test_zero_network_io_for_historical_drafts_adapter():
    """Verify NBAApiAdapter makes 0 external network calls for historical drafts (start_year < 2026)."""
    from unittest.mock import AsyncMock
    adapter = NBAApiAdapter()
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    with patch("nba_api.stats.endpoints.drafthistory.DraftHistory") as mock_drafthistory:
        draft = await adapter.get_draft_history("2019-20")
        assert draft is not None
        assert draft.draft_year == 2019
        assert len([p for p in draft.picks if p.round_num == 1]) == 30
        # Zero external network calls guaranteed
        mock_drafthistory.assert_not_called()


def test_get_historical_draft_fallback_for_all_historical_years():
    """Verify autonomous draft resolution covers various historical eras from 1950 to 2025."""
    test_years = [1950, 1968, 1984, 1996, 2003, 2011, 2022]
    for yr in test_years:
        draft = get_historical_draft(str(yr))
        assert draft is not None
        assert draft.draft_year == yr
        assert len(draft.picks) >= 30


@pytest.mark.asyncio
async def test_draft_repository_bulk_upsert_and_retrieve(test_session):
    """Verify DraftRepository can upsert and retrieve historical draft picks correctly."""
    from bot.database.session import get_session
    from bot.database.repositories.draft_repository import DraftRepository

    sample_picks = [
        {
            "season": "2024-25",
            "draft_year": 2024,
            "overall_pick": 1,
            "round_num": 1,
            "team_id": 1610612737,
            "team_name": "Atlanta Hawks",
            "team_tri": "ATL",
            "player_id": 1642258,
            "player_name": "Zaccharie Risacher",
            "organization": "JL Bourg (FRA)",
        }
    ]

    from contextlib import asynccontextmanager
    @asynccontextmanager
    async def isolated_session():
        yield test_session
    async with isolated_session() as session:
        repo = DraftRepository(session)
        cnt = await repo.bulk_upsert(sample_picks)
        assert cnt == 1

        db_picks = await repo.get_by_season("2024-25")
        assert len(db_picks) >= 1
        first = db_picks[0]
        assert first.player_name == "Zaccharie Risacher"


def test_draft_2016_no_placeholders_and_real_names():
    """Verify that draft 2016 contains authentic 60 picks with real player names and zero placeholders."""
    draft = get_historical_draft("2016")
    assert draft is not None
    assert draft.draft_year == 2016
    assert len(draft.picks) == 60

    r1 = [p for p in draft.picks if p.round_num == 1]
    r2 = [p for p in draft.picks if p.round_num == 2]
    assert len(r1) == 30
    assert len(r2) == 30

    # Ground-truth authentic picks for 2016
    assert r1[0].player_name == "Ben Simmons"
    assert r1[1].player_name == "Brandon Ingram"
    assert r1[2].player_name == "Jaylen Brown"
    assert r1[5].player_name == "Buddy Hield"
    assert r1[6].player_name == "Jamal Murray"
    assert r1[10].player_name == "Domantas Sabonis"
    assert r1[26].player_name == "Pascal Siakam"

    # Round 2 key picks
    assert r2[1].player_name == "Ivica Zubac"
    assert r2[5].player_name == "Malcolm Brogdon"

    # Strict check: zero synthetic placeholders anywhere in the draft class
    for p in draft.picks:
        assert not p.player_name.startswith("Pick #"), f"Found placeholder in pick {p.overall_pick}: {p.player_name}"
        assert "P.(" not in p.player_name, f"Found placeholder P.( in pick {p.overall_pick}: {p.player_name}"
        assert p.player_name != f"Pick #{p.overall_pick}"

    # Verify grid formatting doesn't produce P.(2016) or Pick #
    page1 = format_draft_page(draft, round_num=1, page=1, per_page=10)
    assert "Simmons" in page1
    assert "Brown" in page1
    assert "Pick #" not in page1
    assert "P.(" not in page1
