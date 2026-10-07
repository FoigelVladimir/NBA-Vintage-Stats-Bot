"""Aggregate section counts only. No IDs, query text, callback payloads or tokens."""
import asyncio
from collections import Counter
from datetime import datetime, timezone
import logging
from sqlalchemy import text

counts = Counter()


def note(section, failed=False):
    section = section if section in {'archive','player','compare','team','scoreboard','glossary','common'} else 'other'
    counts[(datetime.now(timezone.utc).date().isoformat(), section, 'error' if failed else 'request')] += 1


async def flush():
    if not counts:
        return
    from bot.database.session import get_session
    from bot.database.write_operations import write_transaction
    batch = dict(counts)
    counts.clear()
    async def write(session):
        await session.execute(text('CREATE TABLE IF NOT EXISTS pilot_usage_daily (day TEXT NOT NULL, section TEXT NOT NULL, outcome TEXT NOT NULL, count INTEGER NOT NULL, PRIMARY KEY(day,section,outcome))'))
        for (day,section,outcome), value in batch.items():
            await session.execute(text('INSERT INTO pilot_usage_daily VALUES(:day,:section,:outcome,:value) ON CONFLICT(day,section,outcome) DO UPDATE SET count=count+excluded.count'),
                                  dict(day=day,section=section,outcome=outcome,value=value))
    try:
        async with get_session() as session:
            await write_transaction(session, write)
    except Exception:
        counts.update(batch)
        raise
