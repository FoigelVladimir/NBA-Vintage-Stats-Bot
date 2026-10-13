"""Local sporting facts bound LIVE requests, including jobs surviving a restart."""

from datetime import datetime, timezone
from typing import Any

from bot.database.repositories.sync import SyncRepository
from bot.schemas.operations import request_key
from bot.services.live_policy import FINAL_CONFIRMATION_WINDOW, tipoff_window_open


async def live_request_allowed(
    repository: SyncRepository,
    operation: str,
    arguments: dict[str, Any],
    *,
    now: datetime | None = None,
) -> bool:
    """Recheck just before transport; a delayed retry is not an active match."""
    operation = operation.removesuffix("_fallback")
    current = now or datetime.now(timezone.utc)
    if operation == "get_game_box_score":
        marker = await repository.latest("final-origin:" + arguments["game_id"])
        if marker is not None:
            first = datetime.fromisoformat(marker.payload["first_final"])
            return current <= first + FINAL_CONFIRMATION_WINDOW
        saved = await repository.latest(request_key(operation, arguments))
        if saved is not None and saved.game_status == "final":
            return current <= saved.fetched_at + FINAL_CONFIRMATION_WINDOW
        board = await repository.scoreboard_for_game(arguments["game_id"])
        if board is not None:
            game = next(
                row
                for row in board.payload["value"]["games"]
                if row["game_id"] == arguments["game_id"]
            )
            if game["status"] == "final":
                return current <= board.fetched_at + FINAL_CONFIRMATION_WINDOW
            if saved is not None and saved.game_status == "live":
                return True  # The game page can advance before the schedule does.
            if game["status"] == "scheduled":
                raw = game.get("start_time_utc")
                start = datetime.fromisoformat(raw) if raw else None
                if start is not None and start.tzinfo is None:
                    start = start.replace(tzinfo=timezone.utc)
                return tipoff_window_open(start, current)
    elif operation == "get_scoreboard":
        marker = await repository.latest("final-board:" + arguments["game_date"])
        if marker is not None:
            if "first_final" in marker.payload:
                first = datetime.fromisoformat(marker.payload["first_final"])
                return current <= first + FINAL_CONFIRMATION_WINDOW
            if marker.payload.get("count", 0) >= 3:
                return False  # Completed marker from the preceding scheduler version.
        board = await repository.latest(request_key(operation, arguments))
        if board is not None:
            games = board.payload["value"].get("games", [])
            first = board.fetched_at
            all_final = bool(games)
            for game in games:
                if game["status"] == "final":
                    continue
                saved = await repository.latest(
                    request_key("get_game_box_score", {"game_id": game["game_id"]})
                )
                if saved is None or saved.game_status != "final":
                    all_final = False
                    break
                first = max(first, saved.fetched_at)
            if all_final:
                return current <= first + FINAL_CONFIRMATION_WINDOW
    return True


async def final_recovery_allowed(
    repository: SyncRepository,
    arguments: dict[str, Any],
    *,
    now: datetime | None = None,
) -> bool:
    """Sparse repair of a proven recent FINAL lacking a complete protocol."""
    from datetime import timedelta

    current = now or datetime.now(timezone.utc)
    saved = await repository.latest(request_key("get_game_box_score", arguments))
    if saved and saved.game_status == "final" and saved.coverage_status == "complete":
        return False
    board = await repository.scoreboard_for_game(arguments["game_id"])
    if board is None:
        return False
    day = board.payload["value"]["date_str"]
    if (
        not (current.date() - timedelta(days=3)).isoformat()
        <= day
        <= current.date().isoformat()
    ):
        return False
    return any(
        g["game_id"] == arguments["game_id"] and g["status"] == "final"
        for g in board.payload["value"]["games"]
    )
