"""Reject incomplete daily responses when accepted final scoreboards prove missing games."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from bot.database.repositories.sync import SyncRepository
from bot.services.base_stats_provider import StatsServiceUnavailableError


async def validate_daily_games(batch, session_factory):
    from bot.services.local_stats_provider import request_key
    from bot.schemas.scoreboard import ScoreboardDTO
    prefix = {"Regular Season": "002", "Playoffs": "004", "Pre Season": "001"}[batch.competition]
    games = defaultdict(list)
    confirmed = set()
    for row in batch.rows:
        games[row.entry.game_id].append(row)
    async with session_factory() as session:
        day = batch.date_from
        end = batch.date_to
        while day <= end:
            saved = await SyncRepository(session).latest(request_key("get_scoreboard", {"game_date": day.isoformat()}))
            if saved:
                recent = saved.fetched_at >= datetime.now(timezone.utc) - timedelta(minutes=5)
                board = ScoreboardDTO.model_validate(saved.payload["value"])
                for game in board.games:
                    if not game.game_id.startswith(prefix):
                        continue
                    found = games.get(game.game_id, [])
                    if game.status.value != "final":
                        if found and recent:
                            raise StatsServiceUnavailableError("Game logs include an unconfirmed final game")
                        continue
                    for team_id, score in ((game.home_team_id, game.home_score),
                                           (game.away_team_id, game.away_score)):
                        team = [row for row in found if row.team_id == team_id]
                        if not team or (recent and score is not None and (
                            any(row.entry.pts is None for row in team)
                            or sum(row.entry.pts for row in team) != score)):
                            raise StatsServiceUnavailableError("Daily game rows do not cover accepted final scores")
                    if {row.team_id for row in found} != {game.home_team_id, game.away_team_id}:
                        raise StatsServiceUnavailableError("Daily game teams mismatch")
                    if recent and game.home_score is not None and game.away_score is not None:
                        confirmed.add(game.game_id)
            day += timedelta(days=1)
    return bool(games) and set(games).issubset(confirmed)
