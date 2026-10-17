"""Merge only the selected competition; explicit seasons never silently fall back."""
import asyncio
from datetime import datetime, timedelta, timezone

from bot.database.models import Player
from bot.database.repositories.player import FORCED_RETIRED_PLAYER_IDS
from bot.database.repositories.player_game_logs import PlayerGameLogRepository
from bot.database.repositories.sync import SyncRepository
from bot.schemas.stats import GameLogEntryDTO
from bot.services.screen_data_status import note_read


def _archive_entries(player_id, selected, season, competition, limit, known_ids):
    """Read one logical archive window in one worker, without executor round trips."""
    from bot.database.primary_history import game_log
    from bot.database.archive_read_repository import get_player_season_summaries

    periods = [selected]
    if season is None:
        summaries = get_player_season_summaries(player_id)
        periods += [row.season_id for row in summaries or [] if row.season_id != selected]
    entries, seen = [], set(known_ids)
    for period in periods:
        rows = game_log(player_id, period, competition, limit)
        entries.extend(rows)
        seen.update(row.game_id for row in rows)
        if len(seen) >= limit:
            break
    return entries


async def read_recent_player_games(provider, player_id, limit, season, competition):
    from bot.schemas.operations import current_season, request_key
    if competition not in ("Regular Season", "Playoffs", "Pre Season"):
        raise ValueError("unsupported competition")
    limit = max(0, min(limit, 100))
    if not limit:
        return []
    selected = season or current_season()
    async with provider.session_factory() as session:
        player = await session.get(Player, player_id)
        retired = player_id in FORCED_RETIRED_PLAYER_IDS or (player is not None and player.is_active is False)
        records = await PlayerGameLogRepository(session).recent(player_id, competition, season=season)
        # Legacy individual endpoint observations remain readable, but refresh is league-wide.
        saved = await SyncRepository(session).latest(request_key("get_game_log", {
            "player_id": player_id, "limit": 100, "season": selected, "season_type": competition}))
        candidates = [(row.fetched_at.replace(tzinfo=timezone.utc), GameLogEntryDTO.model_validate(row.entry))
                      for row in records]
        if saved:
            for row in saved.payload["value"]:
                entry = GameLogEntryDTO.model_validate(row)
                for pattern in ("%Y-%m-%d", "%b %d, %Y", "%B %d, %Y"):
                    try:
                        parsed = datetime.strptime(entry.game_date[:10] if pattern == "%Y-%m-%d" else entry.game_date, pattern)
                        entry = entry.model_copy(update={"game_date": parsed.date().isoformat()})
                        break
                    except ValueError:
                        continue
                if entry.season_type == competition and (season is None or entry.season_id == season):
                    candidates.append((saved.fetched_at, entry))
        if not retired and selected == current_season():
            from zoneinfo import ZoneInfo
            today = datetime.now(ZoneInfo("America/New_York")).date()
            start = max(today - timedelta(days=2), today.replace(month=7, day=1)
                        if today.month >= 7 else today.replace(year=today.year - 1, month=7, day=1))
            args = {"season": selected, "competition": competition,
                    "date_from": start.isoformat(), "date_to": today.isoformat()}
            repo = SyncRepository(session)
            batch = await repo.latest(request_key("get_player_game_batch", args))
            stale = batch is None or batch.fresh_until is None or batch.fresh_until <= datetime.now(timezone.utc)
            state, retry_at, queued = None, None, False
            if stale:
                job_id = await provider.refresh_router.enqueue(repo, "get_player_game_batch", args,
                    priority=40, retry_failed=True, respect_retry_at=True)
                from bot.database.models import SyncJob
                job = await session.get(SyncJob, job_id)
                retry_at = job.next_attempt_at.replace(tzinfo=timezone.utc)
                state = "backoff" if job.state in ("pending", "failed") and retry_at > datetime.now(timezone.utc) else job.state
                queued = state in ("pending", "running")
                if provider.notify:
                    provider.notify()
            # A league batch timestamp is not the timestamp of an older archive fallback.
            note_read(stale=stale, queued=queued, refresh_state=state, next_retry_at=retry_at)
        else:
            note_read()
    if competition != 'Pre Season':
        entries = await asyncio.to_thread(_archive_entries, player_id, selected,
            season, competition, limit, tuple(entry.game_id for _, entry in candidates))
        candidates.extend((datetime.min.replace(tzinfo=timezone.utc), entry) for entry in entries)
    by_game = {}
    for stamp, entry in candidates:
        if (entry.season_type != competition or not entry.game_id
                or (season is not None and entry.season_id != season)):
            continue
        old = by_game.get(entry.game_id)
        if old is None or stamp > old[0]:
            by_game[entry.game_id] = (stamp, entry)
    result = sorted((item[1] for item in by_game.values()),
                    key=lambda entry: (entry.game_date, entry.game_id), reverse=True)[:limit]
    timestamps = [by_game[entry.game_id][0] for entry in result
                  if by_game[entry.game_id][0].year > 1]
    if timestamps:
        from types import SimpleNamespace
        note_read(SimpleNamespace(fetched_at=min(timestamps)))
    return result
