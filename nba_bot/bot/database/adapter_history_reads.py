"""Read-only historical identity access for compatibility adapters."""

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)


def get_local_player_row(player_id: int) -> Optional[dict[str, Any]]:
    """Fetch local player data from SQLite database without network I/O."""
    try:
        import sqlite3
        from pathlib import Path

        from bot.database.session import engine

        db_path = Path(engine.url.database or ":memory:")
        if db_path.exists():
            with sqlite3.connect(
                db_path.resolve().as_uri() + "?mode=ro", uri=True
            ) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    "SELECT id, full_name, first_name, last_name, is_active, team_id, position, jersey, "
                    "height, weight, draft_info, college, pts_career, reb_career, ast_career, gp_career, "
                    "fg_pct, fg3_pct, ft_pct, career_payload "
                    "FROM players WHERE id = ?",
                    (player_id,),
                ).fetchone()
                if row:
                    from bot.database.career_integrity import clean_career_record

                    return clean_career_record(dict(row))
    except (OSError, sqlite3.Error, ValueError) as exc:
        logger.warning("Historical identity read failed: %s", type(exc).__name__)
    return None


def get_local_player_draft_info(player_id: int) -> Optional[str]:
    """Fetch draft info from historical_draft_picks table in SQLite."""
    try:
        import sqlite3
        from pathlib import Path

        from bot.database.session import engine

        db_path = Path(engine.url.database or ":memory:")
        if db_path.exists():
            with sqlite3.connect(
                db_path.resolve().as_uri() + "?mode=ro", uri=True
            ) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    "SELECT draft_year, round_num, overall_pick, organization "
                    "FROM historical_draft_picks WHERE player_id = ? ORDER BY draft_year ASC LIMIT 1",
                    (player_id,),
                ).fetchone()
                if row:
                    return f"{row['draft_year']} г., Раунд {row['round_num']}, Пик {row['overall_pick']}"
    except (OSError, sqlite3.Error, ValueError) as exc:
        logger.warning("Historical identity read failed: %s", type(exc).__name__)
    return None
