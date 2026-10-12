"""Reject incomplete daily responses when accepted final scoreboards prove missing games."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from bot.database.repositories.sync import SyncRepository
from bot.services.base_stats_provider import StatsServiceUnavailableError


async def validate_daily_games(batch, session_factory):
    from bot.schemas.operations import request_key
    from bot.schemas.scoreboard import GameStatus, ScoreboardDTO
    prefix = {"Regular Season": "002", "Playoffs": "004", "Pre Season": "001"}[batch.competition]
    games = defaultdict(list)
    confirmed = set()
    all_days_complete = True
    for row in batch.rows:
        games[row.entry.game_id].append(row)
    async with session_factory() as session:
        day = batch.date_from
        end = batch.date_to
        while day <= end:
            saved = await SyncRepository(session).latest(request_key("get_scoreboard", {"game_date": day.isoformat()}))
            all_days_complete = all_days_complete and bool(saved and saved.coverage_status == "complete")
            if saved:
                recent = saved.fetched_at >= datetime.now(timezone.utc) - timedelta(minutes=5)
                board = ScoreboardDTO.model_validate(saved.payload["value"])
                for game in board.games:
                    game_recent = recent
                    saved_box = await SyncRepository(session).latest(request_key("get_game_box_score", {"game_id": game.game_id}))
                    if saved_box and saved_box.game_status == "final" and saved_box.coverage_status == "complete":
                        box = saved_box.payload["value"]
                        if box["game_date"][:10] == day.isoformat() and (
                            box["home_team"]["team_id"], box["away_team"]["team_id"]) == (game.home_team_id, game.away_team_id):
                            game = game.model_copy(update={"status": GameStatus.FINAL, "home_score": box["home_team"]["total_score"],
                                "away_score": box["away_team"]["total_score"]})
                            game_recent = True

                    if not game.game_id.startswith(prefix):
                        continue
                    found = games.get(game.game_id, [])
                    if game.status.value != "final":
                        all_days_complete = False
                        if found and game_recent:
                            raise StatsServiceUnavailableError("Game logs include an unconfirmed final game")
                        continue
                    for team_id, score in ((game.home_team_id, game.home_score),
                                           (game.away_team_id, game.away_score)):
                        team = [row for row in found if row.team_id == team_id]
                        if not team or (game_recent and score is not None and (
                            any(row.entry.pts is None for row in team)
                            or sum(row.entry.pts for row in team) != score)):
                            raise StatsServiceUnavailableError("Daily game rows do not cover accepted final scores")
                    if {row.team_id for row in found} != {game.home_team_id, game.away_team_id}:
                        raise StatsServiceUnavailableError("Daily game teams mismatch")
                    if game_recent and game.home_score is not None and game.away_score is not None:
                        confirmed.add(game.game_id)
            day += timedelta(days=1)
    return all_days_complete and set(games).issubset(confirmed)
