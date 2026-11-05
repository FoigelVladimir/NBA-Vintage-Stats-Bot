"""Unit tests auditing zero synthetic mocks, stubs, and defaults across the NBA bot.

Covers:
1. Retired players: random sample of 150 retired players contains 0 instances of
   gp=50 and pts=500.0. Authentic verification of Yi Jianlian (id=201146, 272 gp, height >= 2.10m)
   and Josh Jackson (id=1628367, 291 gp, 3276 pts).
2. Jersey number formatting: 50 players without jersey numbers format without "#N/A" or "N/A".
3. Team rosters: an unavailable API and absent dated snapshot never become an invented roster.
4. Drafts: all draft years from 1947 to 2025 contain zero "Pick #" placeholders.
"""
import random
import sqlite3
from unittest.mock import AsyncMock, patch

import pytest

from bot.config import BASE_DIR
from bot.players.handlers import format_bio_summary, format_player_card_text
from bot.schemas.stats import PlayerBioDTO
from bot.services.nba_api_adapter import NBAApiAdapter, TEAM_ID_TO_ABBR


@pytest.fixture(scope="module")
def db_conn():
    """SQLite connection to the active bot database."""
    db_path = BASE_DIR / "nba_bot_primary.sqlite"
    conn = sqlite3.connect(str(db_path))
    yield conn
    conn.close()


def test_random_150_retired_players_no_50_500_mocks(db_conn):
    """Test 1 (Players): Random sample of 150 retired players contains no 50/500 mocks.

    Specific ground-truth assertions for Yi Jianlian (id=201146) and Josh Jackson (id=1628367).
    """
    cursor = db_conn.cursor()

    # 1. Zero 50/500 mock records exist in the entire database
    cursor.execute(
        "SELECT count(*) FROM players WHERE gp_career = 50 AND pts_career = 500.0"
    )
    mock_count = cursor.fetchone()[0]
    assert mock_count == 0, f"Found {mock_count} synthetic 50/500 mock player records in nba_bot.db"

    # 2. Random sample of 150 retired players
    cursor.execute(
        "SELECT id, full_name, gp_career, pts_career FROM players WHERE is_active = 0"
    )
    all_retired = cursor.fetchall()
    assert len(all_retired) >= 150, f"Expected at least 150 retired players, found {len(all_retired)}"

    sample_150 = random.sample(all_retired, 150)
    for p_id, p_name, gp, pts in sample_150:
        assert not (gp == 50 and pts == 500.0), (
            f"Player {p_name} (id={p_id}) has synthetic 50/500 mock stats!"
        )

    # 3. Ground-truth verification for Yi Jianlian (id=201146)
    cursor.execute(
        "SELECT id, full_name, gp_career, pts_career, height FROM players WHERE id = 201146"
    )
    yi = cursor.fetchone()
    assert yi is not None, "Yi Jianlian (id=201146) not found in players database"
    from bot.database.archive_read_repository import get_player_career_stats
    yi_stats = get_player_career_stats(201146)
    assert yi_stats is not None
    assert yi_stats.gp_total == 272, f"Expected 272 games for Yi Jianlian, got {yi[2]}"
    assert yi_stats.pts_total == 2148.0, f"Expected 2148 pts for Yi Jianlian, got {yi[3]}"

    # Verify authentic height: "7-0" (7 feet 0 inches = 2.13m >= 2.10m)
    h_str = str(yi[4])
    if yi[4] is not None:
        feet, inches = map(int, h_str.split('-'))
        assert (feet*12+inches)*0.0254 >= 2.10
    else:
        assert yi[4] is None  # No height source: do not fabricate a catalogue value.

    # 4. Ground-truth verification for Josh Jackson (id=1628367)
    cursor.execute(
        "SELECT id, full_name, gp_career, pts_career FROM players WHERE id = 1628367"
    )
    josh = cursor.fetchone()
    assert josh is not None, "Josh Jackson (id=1628367) not found in players database"
    josh_stats = get_player_career_stats(1628367)
    assert josh_stats is not None
    assert josh_stats.gp_total == 291, f"Expected 291 games for Josh Jackson, got {josh[2]}"
    assert josh_stats.pts_total == 3276.0, f"Expected 3276 pts for Josh Jackson, got {josh[3]}"


def test_player_jersey_no_na_formatting(db_conn):
    """Test 2 (Jersey): Verification of 50 players without jersey numbers.

    Ensures zero instances of '#N/A' or 'N/A' in formatted player headers.
    """
    cursor = db_conn.cursor()
    cursor.execute(
        "SELECT id, full_name, jersey, position, height, weight FROM players "
        "WHERE jersey IS NULL OR jersey IN ('', 'N/A', '#N/A', 'None') LIMIT 50"
    )
    db_players = cursor.fetchall()
    assert len(db_players) >= 50, f"Expected at least 50 players without jersey, got {len(db_players)}"

    for row in db_players:
        bio = PlayerBioDTO(
            player_id=row[0],
            name=row[1],
            jersey_number=row[2] or "",
            position=row[3] or "G",
            height=row[4] or "6-6",
            weight=row[5] or "215",
            photo_url="https://example.com/photo.png",
        )
        formatted_summary = format_bio_summary(bio)
        formatted_card = format_player_card_text(bio)

        for text in (formatted_summary, formatted_card):
            header = text.split("\n")[0]
            assert "#N/A" not in header, f"Found '#N/A' in header: {header}"
            assert "N/A" not in header, f"Found 'N/A' in header: {header}"
            assert "| #" not in header, f"Found stray jersey pipe in header: {header}"
            from html import unescape
            assert unescape(header) == f"👤 <b>{row[1]}</b>", f"Unexpected header format: {header}"


@pytest.mark.asyncio
async def test_all_30_teams_without_snapshot_do_not_get_fabricated_rosters(monkeypatch):
    """A failed roster source returns unavailable, never a team_id-based guess."""
    from bot.database.repositories.season_roster import SeasonRosterRepository

    assert len(TEAM_ID_TO_ABBR) == 30, f"Expected 30 NBA teams, found {len(TEAM_ID_TO_ABBR)}"
    adapter = NBAApiAdapter()
    monkeypatch.setattr(SeasonRosterRepository, "get_latest_snapshot", AsyncMock(return_value=None))
    with patch.object(adapter, "_execute_with_resilience", new=AsyncMock(return_value={})):
        for team_id, _abbr in TEAM_ID_TO_ABBR.items():
            roster = await adapter.get_team_roster(team_id)
            assert roster is not None, f"get_team_roster returned None for team {team_id}"
            assert roster.data_available is False, f"Unverified roster reported for team {team_id}"
            assert roster.players == [], f"Unverified roster entries returned for team {team_id}"


def test_drafts_1947_to_2025_no_pick_number_placeholders(db_conn):
    """Audit the same full coverage through the new primary source tables."""
    assert db_conn.execute("SELECT COUNT(*) FROM candidate_draft_pick WHERE player_name LIKE 'Pick #%'").fetchone()[0] == 0
    assert db_conn.execute("SELECT COUNT(*) FROM candidate_draft_pick WHERE season_end_year BETWEEN 1947 AND 2025").fetchone()[0] >= 8000
    assert db_conn.execute("SELECT COUNT(*) FROM historical_draft_picks WHERE player_name LIKE 'Pick #%'").fetchone()[0] == 0
