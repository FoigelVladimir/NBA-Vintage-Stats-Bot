"""Decide each game independently; an upstream disagreement is not a DB error."""

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Literal

from bot.schemas.batch_validation import (
    BatchDayReference,
    BatchGameDecision,
    BatchGameReference,
    BatchValidationReport,
    SnapshotReference,
)
from bot.schemas.player_game_batch import GAME_PREFIXES, PlayerGameBatch, PlayerGameRow
from bot.schemas.scoreboard import _parse_boxscore_minutes_to_seconds

DecisionStatus = Literal["confirmed", "conflict", "incomplete", "unconfirmed"]


def _problem(
    rows: list[PlayerGameRow], reference: BatchGameReference
) -> tuple[DecisionStatus, str]:
    game = reference.game
    if game.status != "final":
        return "unconfirmed", "final_not_confirmed"
    if not rows:
        return "incomplete", "missing_game"
    if {game.home_team_id, game.away_team_id} != {row.team_id for row in rows}:
        return "conflict", "team_identity_mismatch"
    if any(row.entry.game_date != reference.day.isoformat() for row in rows):
        return "conflict", "game_date_mismatch"
    fields = ("pts", "reb", "ast", "stl", "blk")
    for row in rows:
        if any(getattr(row.entry, field) != row.statistics[field] for field in fields):
            return "conflict", "row_statistics_mismatch"
        if row.entry.min != round(float(row.statistics["seconds"] or 0) / 60):
            return "conflict", "row_minutes_mismatch"
    observed_players = {row.player_id: row for row in rows}
    for previous in reference.previous_players:
        current = observed_players.get(previous.player_id)
        if current is None:
            return "conflict", "lost_known_participant"
        if any(
            getattr(previous.entry, field) is not None
            and getattr(current.entry, field) is None
            for field in (*fields, "min", "fg_pct")
        ):
            return "incomplete", "lost_known_player_fields"
    if not reference.score_confirmed:
        return "unconfirmed", "final_score_not_confirmed"
    if game.home_score is not None and game.home_score == game.away_score:
        return "conflict", "tied_final_score"
    for team_id, score in (
        (game.home_team_id, game.home_score),
        (game.away_team_id, game.away_score),
    ):
        points = [row.entry.pts for row in rows if row.team_id == team_id]
        if score is None or any(value is None for value in points):
            return "incomplete", "unknown_points"
        if sum(value for value in points if value is not None) != score:
            return "conflict", "final_points_mismatch"
        opponent_score = (
            game.away_score if team_id == game.home_team_id else game.home_score
        )
        if opponent_score is not None and any(
            row.entry.wl in ("W", "L")
            and row.entry.wl != ("W" if score > opponent_score else "L")
            for row in rows
            if row.team_id == team_id
        ):
            return "conflict", "result_mismatch"
        if reference.final_box is None:
            overtime = game.home_ot if team_id == game.home_team_id else game.away_ot
            expected_seconds = 5 * (48 + 5 * len(overtime)) * 60
            seconds = sum(
                float(row.statistics["seconds"] or 0)
                for row in rows
                if row.team_id == team_id
            )
            if abs(seconds - expected_seconds) > 2:
                return "incomplete", "incomplete_team_minutes"
    if reference.final_box is not None:
        for team in (reference.final_box.home_team, reference.final_box.away_team):
            played = {
                player.player_id: player
                for player in team.all_players
                if not player.is_dnp
                and _parse_boxscore_minutes_to_seconds(player.minutes) > 0
            }
            observed = {
                row.player_id: row for row in rows if row.team_id == team.team_id
            }
            if set(observed) != set(played):
                return "conflict", "participant_set_mismatch"
            for player_id, row in observed.items():
                player = played[player_id]
                for field, actual in row.statistics.items():
                    if field == "seconds":
                        if (
                            actual is not None
                            and abs(
                                actual
                                - _parse_boxscore_minutes_to_seconds(player.minutes)
                            )
                            > 1
                        ):
                            return "conflict", "player_minutes_mismatch"
                    elif (
                        actual is not None
                        and (expected := getattr(player, field)) is not None
                    ):
                        if actual != expected:
                            return "conflict", "player_statistics_mismatch"
    return "confirmed", "final_rows_matched"


def evaluate_batch(
    batch: PlayerGameBatch, days: tuple[BatchDayReference, ...], *, checked_at: datetime
) -> BatchValidationReport:
    """No SQL, transport, clock reads or mutations; retain decisions for all games."""
    grouped: dict[str, list[PlayerGameRow]] = defaultdict(list)
    for row in batch.rows:
        grouped[row.entry.game_id or ""].append(row)
    references: dict[int, SnapshotReference] = {}
    games: dict[str, BatchGameReference] = {}
    ambiguous: set[str] = set()
    prefix = GAME_PREFIXES[batch.competition]
    for day in days:
        if day.reference is not None:
            references[day.reference.snapshot_id] = day.reference
        for item in day.games:
            if not item.game.game_id.startswith(prefix):
                continue
            for evidence in item.references:
                references[evidence.snapshot_id] = evidence
            old = games.get(item.game.game_id)
            if old is not None and old != item:
                ambiguous.add(item.game.game_id)
            games[item.game.game_id] = item
    decisions = []
    for game_id in sorted(set(grouped) | set(games)):
        reference = games.get(game_id)
        status: DecisionStatus
        if reference is None:
            status, reason = "unconfirmed", "missing_game_reference"
        elif game_id in ambiguous:
            status, reason = "conflict", "ambiguous_game_reference"
        else:
            status, reason = _problem(grouped.get(game_id, []), reference)
        decisions.append(
            BatchGameDecision(
                game_id=game_id,
                status=status,
                reason=reason,
                resolved_by_final=bool(
                    reference
                    and reference.final_box is not None
                    and game_id not in ambiguous
                ),
            )
        )
    by_day = {day.day: day for day in days}
    missing = []
    current = batch.date_from
    while current <= batch.date_to:
        if current not in by_day or not by_day[current].complete:
            missing.append(current)
        current += timedelta(days=1)
    return BatchValidationReport(
        checked_at=checked_at,
        complete=not missing
        and all(
            item.status == "confirmed" or item.resolved_by_final for item in decisions
        ),
        unconfirmed_days=tuple(missing),
        decisions=tuple(decisions),
        references=tuple(references[key] for key in sorted(references)),
    )
