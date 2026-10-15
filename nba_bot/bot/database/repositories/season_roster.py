"""Persist verified game appearances and dated roster snapshots separately."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Sequence

from sqlalchemy import bindparam, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from bot.database.models import (
    Player,
    SourceIssue,
    TeamRosterSnapshot,
    TeamSeasonAppearance,
)
from bot.database.write_operations import write_transaction
from bot.database.shared_repository_reads import share_repository_read
from bot.schemas.team import TeamRosterSnapshotDTO, TeamSeasonAppearanceDTO


def _sqlite_utc(value: datetime) -> datetime:
    """SQLite stores naive datetimes; this repository stores them in UTC."""
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _from_sqlite_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def participation_exclusions():
    """No legacy JSON exclusions: the primary DB is the only evidence source."""
    return {}


def trusted_participation() -> ColumnElement[bool]:
    """A disputed source period stays hidden using persistent primary evidence."""
    excluded = select(SourceIssue.id).where(
        SourceIssue.blocks_publication.is_(True), SourceIssue.status == 'disputed',
        SourceIssue.source == TeamSeasonAppearance.source,
        SourceIssue.evidence['kind'].as_string() == 'participation',
        SourceIssue.evidence['player_id'].as_integer() == TeamSeasonAppearance.player_id,
        SourceIssue.evidence['season'].as_string() == TeamSeasonAppearance.season,
        SourceIssue.evidence['source_version'].as_string() == TeamSeasonAppearance.source_version,
    ).correlate(TeamSeasonAppearance).exists()
    return ~excluded


_PLAYER_APPEARANCES = select(TeamSeasonAppearance).where(
    TeamSeasonAppearance.player_id.in_(bindparam("appearance_players", expanding=True)),
    TeamSeasonAppearance.season_type == bindparam("appearance_type"),
    trusted_participation(),
).order_by(TeamSeasonAppearance.season.desc(), TeamSeasonAppearance.team_tri)
_TEAM_APPEARANCES = select(TeamSeasonAppearance).where(
    TeamSeasonAppearance.team_id == bindparam("appearance_team"),
    TeamSeasonAppearance.season == bindparam("appearance_season"),
    TeamSeasonAppearance.season_type == bindparam("appearance_type"),
    trusted_participation(),
).order_by(TeamSeasonAppearance.player_name, TeamSeasonAppearance.player_id)
_PLAYER_TEAMS = select(TeamSeasonAppearance).where(
    TeamSeasonAppearance.player_id.in_(bindparam("appearance_players", expanding=True)),
    TeamSeasonAppearance.season == bindparam("appearance_season"),
    TeamSeasonAppearance.season_type == bindparam("appearance_type"),
    trusted_participation(),
).order_by(TeamSeasonAppearance.team_tri, TeamSeasonAppearance.team_id)
_LATEST_ROSTER = select(TeamRosterSnapshot).where(
    TeamRosterSnapshot.team_id == bindparam("roster_team"),
    TeamRosterSnapshot.season == bindparam("roster_season"),
    TeamRosterSnapshot.season_type == bindparam("roster_type"),
).order_by(TeamRosterSnapshot.as_of.desc(), TeamRosterSnapshot.id.desc()).limit(1)


class SeasonRosterRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _source_ids(self) -> dict[int, int]:
        from bot.database.archive_identity import unverified_source_ids
        from bot.database.session import get_database_file_path
        path = get_database_file_path()
        return await asyncio.to_thread(unverified_source_ids, str(path.resolve())) if path is not None and path.is_file() else {}

    async def _query_id(self, player_id: int) -> int:
        if player_id >= 0:
            return player_id
        from bot.database.archive_identity import resolve_archive_player_id
        from bot.database.archive_read_repository import _bref_player_id, _connect

        def confirmed_alias() -> int:
            connection = _connect()
            if connection is None:
                return player_id
            try:
                bref = _bref_player_id(connection, player_id)
                return resolve_archive_player_id(connection, bref) if bref else player_id
            except ValueError:
                return player_id
            finally:
                connection.close()

        canonical = await asyncio.to_thread(confirmed_alias)
        if canonical != player_id:
            return canonical
        ids = await self._source_ids()
        return next((nba for nba, source in ids.items() if source == player_id), player_id)

    async def _appearances(self, records) -> list[TeamSeasonAppearanceDTO]:
        ids = await self._source_ids()
        return [TeamSeasonAppearanceDTO.model_validate({
            **{key: getattr(row, key) for key in TeamSeasonAppearanceDTO.model_fields},
            "player_id": ids.get(row.player_id, row.player_id) if row.source == 'bref_v56' else row.player_id,
            "fetched_at": _from_sqlite_utc(row.fetched_at),
        }) for row in records]

    async def get_positions(self, player_ids: Sequence[int], team_id: int, season: str) -> dict[int, str]:
        """A dated season roster can attest position; generic bio is explicitly labelled."""
        if not player_ids:
            return {}
        records = (await self.session.execute(select(Player.id, Player.position).where(
            Player.id.in_(player_ids)))).all()
        unknown = (None, "", "N/A", "None", "—")
        positions = {pid: pos if pos not in unknown else "—" for pid, pos in records}
        saved = await self.get_latest_snapshot(team_id, season)
        if saved:
            for player in saved.players:
                if player.player_id in player_ids and player.position not in unknown:
                    positions[player.player_id] = player.position
        from bot.database.season_player_context import position_for
        for player_id in player_ids:
            observed = position_for(player_id, team_id, season)
            if observed:
                positions[player_id] = observed
        return positions

    async def get_jerseys(self, player_ids: Sequence[int], team_id: int, season: str) -> dict[int, str]:
        from bot.database.season_player_context import jerseys_for
        return await asyncio.to_thread(jerseys_for, player_ids, team_id, season)

    async def has_excluded_appearances(self, team_id: int, season: str,
                                       season_type: str = "Regular Season") -> bool:
        return bool(await self.session.scalar(select(TeamSeasonAppearance.id).where(
            TeamSeasonAppearance.team_id == team_id, TeamSeasonAppearance.season == season,
            TeamSeasonAppearance.season_type == season_type, ~trusted_participation()).limit(1)))

    @share_repository_read
    async def get_player_season_appearances(
        self, player_id: int, season_type: str = "Regular Season"
    ) -> list[TeamSeasonAppearanceDTO]:
        """Return the player's verified team rows for local season navigation."""
        query_id = await self._query_id(player_id)
        result = await self.session.execute(_PLAYER_APPEARANCES, {
            "appearance_players": list({player_id, query_id}), "appearance_type": season_type})
        return [row.model_copy(update={"player_id": player_id}) for row in await self._appearances(result.scalars())
                if row.player_id in {player_id, query_id}]

    @share_repository_read
    async def get_appearances(
        self, team_id: int, season: str, season_type: str = "Regular Season"
    ) -> list[TeamSeasonAppearanceDTO]:
        result = await self.session.execute(_TEAM_APPEARANCES, {
            "appearance_team": team_id, "appearance_season": season, "appearance_type": season_type})
        return await self._appearances(result.scalars())

    @share_repository_read
    async def get_player_teams(
        self, player_id: int, season: str, season_type: str = "Regular Season"
    ) -> list[TeamSeasonAppearanceDTO]:
        query_id = await self._query_id(player_id)
        result = await self.session.execute(_PLAYER_TEAMS, {
            "appearance_players": list({player_id, query_id}), "appearance_season": season,
            "appearance_type": season_type})
        return [row.model_copy(update={"player_id": player_id}) for row in await self._appearances(result.scalars())
                if row.player_id in {player_id, query_id}]

    async def get_multi_team_player_ids(
        self, player_ids: Sequence[int], season: str, season_type: str = "Regular Season"
    ) -> set[int]:
        if not player_ids:
            return set()
        ids = await self._source_ids()
        aliases = {await self._query_id(pid): pid for pid in player_ids}
        query_ids = list(set(player_ids) | set(aliases))
        result = await self.session.execute(
            select(TeamSeasonAppearance.player_id, TeamSeasonAppearance.team_id, TeamSeasonAppearance.source)
            .where(
                TeamSeasonAppearance.player_id.in_(query_ids),
                TeamSeasonAppearance.season == season,
                TeamSeasonAppearance.season_type == season_type,
                trusted_participation(),
            )
        )
        teams = {}
        for pid, team, source in result:
            resolved = ids.get(pid, pid) if source == 'bref_v56' else pid
            resolved = aliases.get(resolved, resolved)
            if resolved in player_ids:
                teams.setdefault(resolved, set()).add(team)
        return {pid for pid, clubs in teams.items() if len(clubs) >= 2}

    async def get_season_clubs(self, player_ids: Sequence[int], season: str) -> dict[int, list[str]]:
        ids = await self._source_ids()
        aliases = {await self._query_id(pid): pid for pid in player_ids}
        query_ids = list(set(player_ids) | set(aliases))
        records = (await self.session.execute(select(TeamSeasonAppearance.player_id,
            TeamSeasonAppearance.team_name, TeamSeasonAppearance.source).where(TeamSeasonAppearance.player_id.in_(query_ids),
            TeamSeasonAppearance.season == season,
            TeamSeasonAppearance.season_type == "Regular Season", trusted_participation()))).all()
        result = {}
        for pid, name, source in records:
            resolved = ids.get(pid, pid) if source == 'bref_v56' else pid
            resolved = aliases.get(resolved, resolved)
            if resolved in player_ids:
                result.setdefault(resolved, set()).add(name)
        return {pid: sorted(names) for pid, names in result.items()}

    async def get_latest_snapshot(
        self, team_id: int, season: str, season_type: str = "Regular Season"
    ) -> TeamRosterSnapshotDTO | None:
        result = await self.session.execute(_LATEST_ROSTER, {
            "roster_team": team_id, "roster_season": season, "roster_type": season_type})
        row = result.scalar_one_or_none()
        if row is None:
            return None
        return TeamRosterSnapshotDTO.model_validate({
            **{key: getattr(row, key) for key in TeamRosterSnapshotDTO.model_fields},
            "as_of": _from_sqlite_utc(row.as_of),
            "fetched_at": _from_sqlite_utc(row.fetched_at),
        })

    async def save_appearances(self, records: Sequence[TeamSeasonAppearanceDTO]) -> int:
        """Insert an audited batch atomically; repeated input is a no-op, conflicts fail."""
        if not records:
            return 0
        keys: set[tuple[str, str, int, int]] = set()
        for record in records:
            key = (record.season, record.season_type, record.team_id, record.player_id)
            if key in keys:
                raise ValueError(f"duplicate participation within batch: {key}")
            keys.add(key)
        added = 0

        async def operation(session: AsyncSession) -> None:
            nonlocal added
            for record in records:
                result = await session.execute(
                    select(TeamSeasonAppearance).where(
                        TeamSeasonAppearance.season == record.season,
                        TeamSeasonAppearance.season_type == record.season_type,
                        TeamSeasonAppearance.team_id == record.team_id,
                        TeamSeasonAppearance.player_id == record.player_id,
                    )
                )
                existing = result.scalar_one_or_none()
                values = record.model_dump()
                values["fetched_at"] = _sqlite_utc(record.fetched_at)
                if existing is not None:
                    comparable = tuple(key for key in values if key != "fetched_at")
                    if any(getattr(existing, key) != values[key] for key in comparable):
                        raise ValueError(f"conflicting source for participation: {record.season}/{record.team_id}/{record.player_id}")
                    continue
                session.add(TeamSeasonAppearance(**values))
                added += 1

        await write_transaction(self.session, operation)
        return added

    async def save_snapshot(self, snapshot: TeamRosterSnapshotDTO) -> bool:
        """Keep an existing observation on source failure and reject conflicting revisions."""
        added = False

        async def operation(session: AsyncSession) -> None:
            nonlocal added
            date_key = _sqlite_utc(snapshot.as_of)
            result = await session.execute(
                select(TeamRosterSnapshot).where(
                    TeamRosterSnapshot.team_id == snapshot.team_id,
                    TeamRosterSnapshot.season == snapshot.season,
                    TeamRosterSnapshot.as_of == date_key,
                    TeamRosterSnapshot.source == snapshot.source,
                )
            )
            existing = result.scalar_one_or_none()
            values = snapshot.model_dump(mode="json")
            values["as_of"] = date_key
            values["fetched_at"] = _sqlite_utc(snapshot.fetched_at)
            if existing is not None:
                if any(getattr(existing, key) != value for key, value in values.items() if key != "fetched_at"):
                    raise ValueError("conflicting roster snapshot at the same source/date")
                return
            session.add(TeamRosterSnapshot(**values))
            added = True

        await write_transaction(self.session, operation)
        return added
