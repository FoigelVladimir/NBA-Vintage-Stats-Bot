"""Detect lagging official standings without inventing results from partial history."""

from collections import Counter
from datetime import datetime, timedelta, timezone

from bot.database.repositories.sync import SyncRepository
from bot.schemas.sync import StoredSnapshot
from bot.schemas.team import LeagueStandingsDTO

STANDINGS_REFRESH_SECONDS = 7200


async def standings_need_refresh(
    repo: SyncRepository, snapshot: StoredSnapshot, season: str,
    *, now: datetime | None = None,
) -> bool:
    now = now or datetime.now(timezone.utc)
    if now - snapshot.fetched_at >= timedelta(seconds=STANDINGS_REFRESH_SECONDS):
        return True
    board = LeagueStandingsDTO.model_validate(snapshot.payload["value"])
    wins: Counter[int] = Counter()
    losses: Counter[int] = Counter()
    for home, away, home_score, away_score, fetched in await repo.regular_final_records(season):
        if any(v is None for v in (home, away, home_score, away_score)):
            continue
        if home == away or home_score == away_score or min(home_score, away_score) < 0:
            continue
        if fetched.replace(tzinfo=timezone.utc) > snapshot.fetched_at:
            return True
        winner, loser = (home, away) if home_score > away_score else (away, home)
        wins[winner] += 1
        losses[loser] += 1
    # Retention can remove old games: these are lower bounds, never a replacement
    # league table, and no missing local game is treated as a loss or zero.
    return any(
        (team.wins or 0) < wins[team.team_id]
        or (team.losses or 0) < losses[team.team_id]
        for team in board.east + board.west
    )
