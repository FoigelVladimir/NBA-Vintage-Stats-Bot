"""Current team classifications from an accepted, dated upstream snapshot."""
import json

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.write_operations import write_transaction
from bot.schemas.sync import SnapshotInput


async def publish_standings_metadata(session, observation):
    from bot.schemas.operations import current_season
    body=observation.payload.get('value',{})
    if body.get('season') != current_season():
        return
    updates = {'conference': [], 'division': []}
    evidence = []
    hashes = json.dumps(observation.payload.get('responses', []))
    fetched_at = observation.fetched_at.isoformat()
    for row in body.get('east', []) + body.get('west', []):
        if row.get('conference') not in ('East', 'West'):
            continue
        for field, value in [('conference', row['conference']), ('division', row.get('division'))]:
            if not value:
                continue
            updates[field].append({'id': row['team_id'], 'value': value})
            evidence.append({'id': row['team_id'], 'field': field, 'value': value,
                             'source': observation.source, 'hashes': hashes, 'date': fetched_at})
    async def mutation(write_session):
        await write_session.execute(text('CREATE TABLE IF NOT EXISTS current_team_metadata_evidence '
            '(team_id INTEGER,field TEXT,value TEXT,source TEXT,source_hashes TEXT,fetched_at TEXT,PRIMARY KEY(team_id,field))'))
        # One executemany per column plus one for evidence. Keep the whole
        # accepted batch atomic without a writer/driver round trip per field.
        for field, parameters in updates.items():
            if parameters:
                await write_session.execute(text(f'UPDATE teams SET {field}=:value WHERE id=:id'), parameters)
        if evidence:
            await write_session.execute(text(
                'INSERT OR REPLACE INTO current_team_metadata_evidence '
                'VALUES(:id,:field,:value,:source,:hashes,:date)'), evidence)
    await write_transaction(session,mutation)


async def apply_team_metadata(write_session: AsyncSession, observation: SnapshotInput) -> None:
    """Join metadata and its accepted source snapshot in the same writer transaction."""
    if observation.kind != "get_team_metadata":
        return
    body = observation.payload["value"]
    await write_session.execute(text(
        'CREATE TABLE IF NOT EXISTS current_team_metadata_evidence '
        '(team_id INTEGER,field TEXT,value TEXT,source TEXT,source_hashes TEXT,fetched_at TEXT,'
        'PRIMARY KEY(team_id,field))'))
    for field in ("conference", "division"):
        await write_session.execute(text(f"UPDATE teams SET {field}=:value WHERE id=:id"),
                                    {"id": body["team_id"], "value": body[field]})
        await write_session.execute(text(
            'INSERT OR REPLACE INTO current_team_metadata_evidence '
            'VALUES(:id,:field,:value,:source,:hashes,:date)'),
            {"id": body["team_id"], "field": field, "value": body[field],
             "source": observation.source, "hashes": json.dumps(observation.payload.get("responses", [])),
             "date": observation.fetched_at.isoformat()})
