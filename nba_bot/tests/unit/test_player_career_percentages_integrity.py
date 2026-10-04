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
from bot.services.nba_api_adapter import NBAApiAdapter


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

    assert len(sample) >= 50, f"Expected at least 50 retired players with career stats, found {len(sample)}"
    return sample[:50]


RETIRED_PLAYERS_SAMPLE = get_50_retired_players_sample()


@pytest.mark.asyncio
@pytest.mark.parametrize("player_id, full_name", RETIRED_PLAYERS_SAMPLE)
async def test_retired_player_career_percentages_integrity(player_id: int, full_name: str) -> None:
    """Validate that retired players do not exhibit broken zero shooting lines."""
    adapter = NBAApiAdapter()
    bio = await adapter.get_player_bio(player_id)
    career = await adapter.get_career_stats(player_id)

    assert career.gp_total > 0, f"{full_name} (id={player_id}) has 0 career games"
    assert career.pts_total > 0, f"{full_name} (id={player_id}) has 0 career points"

    # Core check: A scoring player cannot have all 3 shooting percentages simultaneously at 0.0%
    is_all_zero = (career.fg_pct == 0.0 and career.fg3_pct == 0.0 and career.ft_pct == 0.0)
    assert not is_all_zero, (
        f"Critical bug: {full_name} (id={player_id}) has all shooting percentages at 0.0: "
        f"FG={career.fg_pct}, 3PT={career.fg3_pct}, FT={career.ft_pct}"
    )

    # Valid field goal percentage must be present for any scoring player
    assert career.fg_pct is not None, f"{full_name} (id={player_id}) has NULL fg_pct"
    assert career.fg_pct > 0.20, f"{full_name} (id={player_id}) has unrealistic fg_pct={career.fg_pct}"

    # Free throw percentage must be present
    assert career.ft_pct is not None, f"{full_name} (id={player_id}) has NULL ft_pct"
    assert career.ft_pct > 0.20, f"{full_name} (id={player_id}) has unrealistic ft_pct={career.ft_pct}"

    # Specific threshold checks for Yi Jianlian
    if player_id == 201146:
        assert career.fg_pct >= 0.38, f"Yi Jianlian fg_pct={career.fg_pct} expected >= 0.38"
        assert career.ft_pct >= 0.70, f"Yi Jianlian ft_pct={career.ft_pct} expected >= 0.70"

    # Presentation card formatting check
    card_text = format_player_card_text(bio, career_stats=career)
    assert "• Броски: FG" in card_text, f"Missing shooting line in card for {full_name}"

    # Verify that FG is formatted properly (e.g. '40.4%', not '0.0%')
    expected_fg_str = format_pct_val(career.fg_pct).strip()
    assert f"FG <b>{expected_fg_str}</b>" in card_text, (
        f"Card text does not contain expected FG percentage for {full_name}: {card_text}"
    )
    assert "FG <b>0.0%</b>" not in card_text, f"Card text contains broken FG 0.0% for {full_name}"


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
