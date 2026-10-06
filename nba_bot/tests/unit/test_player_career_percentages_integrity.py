"""Unit tests validating career shooting percentages integrity for retired NBA players.

Ensures that no retired player with points scored displays broken zero percentages
(FG 0.0% | 3PT 0.0% | FT 0.0%) and verifies canonical percentage formatting across
DTO assembly and presentation layers.
"""
import pytest
import sqlite3
from typing import Any

from bot.config import BASE_DIR
from bot.handlers.player import format_player_card_text
from bot.presentation.grid_formatter import format_pct_val
from bot.schemas.stats import PlayerBioDTO, PlayerCareerStatsDTO


def get_50_retired_players_sample() -> list[tuple[int, str]]:
    """Retrieve deterministic sample of 50 retired NBA players across various eras and positions."""
    # Mandatory key test candidates
    mandatory_pids = [
        (201146, "Yi Jianlian"),
        (1628367, "Josh Jackson"),
        (406, "Shaquille O'Neal"),
        (951, "Ray Allen"),
    ]
    mandatory_ids = {p[0] for p in mandatory_pids}

    db_path = BASE_DIR / "nba_bot.db"
    assert db_path.exists(), f"Database not found at {db_path}"

    with sqlite3.connect(str(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, full_name FROM players "
            "WHERE gp_career > 0 AND is_active = 0 AND pts_career > 0 "
            "ORDER BY id ASC"
        ).fetchall()

    sample = list(mandatory_pids)
    for r in rows:
        pid = int(r["id"])
        if pid not in mandatory_ids:
            sample.append((pid, str(r["full_name"])))
        if len(sample) >= 50:
            break

    return sample[:50]


RETIRED_PLAYERS_SAMPLE = get_50_retired_players_sample()


@pytest.fixture(scope="module")
def local_provider_for_sample():
    from sqlalchemy import create_engine
    from bot.database.base import Base
    from bot.database.models import DataSnapshot, SyncJob, SourceIssue
    from bot.services.local_stats_provider import LocalStatsProvider
    database = create_engine("sqlite:///" + (BASE_DIR / "nba_bot.db").as_posix())
    try:
        for table in (DataSnapshot.__table__, SyncJob.__table__, SourceIssue.__table__):
            table.create(database, checkfirst=True)
    finally:
        database.dispose()
    return LocalStatsProvider()


@pytest.mark.asyncio
@pytest.mark.parametrize("player_id,name", RETIRED_PLAYERS_SAMPLE)
async def test_local_provider_to_dto_to_card_for_retired_sample(local_provider_for_sample, player_id, name, monkeypatch):
    from bot.services.nba_api_adapter import NBAApiAdapter
    def no_transport(*args, **kwargs):
        raise AssertionError("retired screen must use local data")
    monkeypatch.setattr(NBAApiAdapter, "__init__", no_transport)
    bio = await local_provider_for_sample.get_player_bio(player_id)
    career = await local_provider_for_sample.get_career_stats(player_id)
    assert not bio.is_active and career.gp_total > 0 and career.pts_total > 0
    assert career.fg_pct is not None and career.fg_pct > .20
    assert career.ft_pct is not None and career.ft_pct > .20
    card = format_player_card_text(bio, career_stats=career)
    assert f"FG <b>{format_pct_val(career.fg_pct).strip()}</b>" in card
    assert "FG <b>0.0%</b>" not in card


def test_retired_scoring_sample_has_fifty_available_records() -> None:
    """Report incomplete data as a test failure, without aborting suite collection."""
    assert len(RETIRED_PLAYERS_SAMPLE) >= 50, (
        f"Expected at least 50 retired players with verified career stats, found {len(RETIRED_PLAYERS_SAMPLE)}"
    )


def test_retired_player_career_percentages_integrity() -> None:
    """Validate the local career shown during an API outage without using the network."""
    problems = []
    with sqlite3.connect(str(BASE_DIR / "nba_bot.db")) as conn:
        conn.row_factory = sqlite3.Row
        for player_id, full_name in RETIRED_PLAYERS_SAMPLE:
            row = conn.execute(
                "SELECT gp_career, pts_career, reb_career, ast_career, fg_pct, fg3_pct, ft_pct "
                "FROM players WHERE id=? AND full_name=?", (player_id, full_name)
            ).fetchone()
            if row is None or row["fg_pct"] is None or row["ft_pct"] is None:
                problems.append(f"{full_name} ({player_id}): missing local FG/FT")
                continue
            bio = PlayerBioDTO(player_id=player_id, name=full_name,
                               photo_url=f"https://cdn.nba.com/headshots/nba/latest/1040x760/{player_id}.png")
            career = PlayerCareerStatsDTO(
                gp_total=row["gp_career"] or 0, pts_total=row["pts_career"] or 0,
                reb_total=row["reb_career"] or 0, ast_total=row["ast_career"] or 0,
                fg_pct=row["fg_pct"], fg3_pct=row["fg3_pct"], ft_pct=row["ft_pct"],
            )
            assert career.gp_total > 0 and career.pts_total > 0
            assert not (career.fg_pct == 0 and career.fg3_pct == 0 and career.ft_pct == 0)
            assert career.fg_pct > 0.20 and career.ft_pct > 0.20
            if player_id == 201146:
                assert career.fg_pct >= 0.38 and career.ft_pct >= 0.70
            card_text = format_player_card_text(bio, career_stats=career)
            expected_fg_str = format_pct_val(career.fg_pct).strip()
            assert f"FG <b>{expected_fg_str}</b>" in card_text
            assert "FG <b>0.0%</b>" not in card_text

    assert not problems, "Incomplete local careers: " + "; ".join(problems)


def test_shooting_percentage_zero_and_attempt_semantics() -> None:
    """Verify that format_pct_val outputs '—' when attempts are 0 or None, and '0.0%' only if attempts > 0."""
    # None input -> '—'
    assert format_pct_val(None) == "—"
    assert format_pct_val(None, attempts=0) == "—"
    assert format_pct_val(None, attempts=5) == "—"

    # 0.0 without attempts and allow_zero_without_attempts=False -> '—'
    assert format_pct_val(0.0, allow_zero_without_attempts=False) == "—"

    # 0.0 with 0 attempts -> '—'
    assert format_pct_val(0.0, attempts=0) == "—"
    assert format_pct_val(0.0, attempts=0, allow_zero_without_attempts=False) == "—"

    # 0.0 with attempts > 0 (missed all shots) -> ' 0.0%'
    assert format_pct_val(0.0, attempts=5).strip() == "0.0%"

    # Normal positive percentages
    assert format_pct_val(0.404).strip() == "40.4%"
    assert format_pct_val(0.333).strip() == "33.3%"
    assert format_pct_val(0.780).strip() == "78.0%"
