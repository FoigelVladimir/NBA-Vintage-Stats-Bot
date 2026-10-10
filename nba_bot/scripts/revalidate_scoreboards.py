"""Append revalidated observations; never flip historical accepted flags."""
import argparse
import asyncio
from datetime import timezone
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


async def revalidate(database, output):
    os.environ['DATABASE_URL']='sqlite+aiosqlite:///'+Path(database).resolve().as_posix()
    from sqlalchemy import select
    from bot.database.session import async_session_maker as async_session, engine, write_engine
    from bot.database.models import DataSnapshot
    from bot.database.repositories.sync import SyncRepository, snapshot_dto
    async with async_session() as session:
        records=(await session.scalars(select(DataSnapshot).where(
            DataSnapshot.kind=='get_scoreboard',DataSnapshot.accepted.is_(False),
            DataSnapshot.rejection_reason=='lost_known_fields').order_by(DataSnapshot.fetched_at,DataSnapshot.id))).all()
        results=[]
        for row in records:
            # Revalidation is idempotent even when the reconstructed row remains rejected.
            done=await session.scalar(select(DataSnapshot.id).where(
                DataSnapshot.payload['revalidated_from'].as_integer()==row.id))
            if done is not None:continue
            original=snapshot_dto(row)
            payload=dict(original.payload,revalidated_from=row.id)
            observation=original.model_copy(update={'payload':payload})
            identifier,accepted,reason=await SyncRepository(session).publish(observation)
            results.append({'original_id':row.id,'new_id':identifier,'accepted':accepted,'reason':reason,
                'data_key':row.data_key,'fetched_at':original.fetched_at.isoformat()})
    await engine.dispose()
    await write_engine.dispose()
    result={'processed':len(results),'accepted':sum(r['accepted'] for r in results),'observations':results}
    Path(output).write_text(json.dumps(result,indent=2),encoding='utf-8')
    return {k:v for k,v in result.items() if k!='observations'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--database',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();print(json.dumps(asyncio.run(revalidate(a.database,a.output))))
