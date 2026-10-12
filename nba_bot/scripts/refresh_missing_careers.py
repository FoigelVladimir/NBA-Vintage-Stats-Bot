"""Addressed official career refresh, with no polling or durable job mutations.

Stop on three consecutive source failures. A machine journal records attempted
IDs, response fingerprints and snapshot IDs; exception details/proxies are omitted.
"""
import argparse
import asyncio
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bot.schemas.operations import request_key


def missing_players(database):
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        return [pid for pid, in db.execute("SELECT id FROM players WHERE is_active=1 ORDER BY id")
                if not db.execute("SELECT 1 FROM data_snapshots WHERE data_key=? AND accepted=1 LIMIT 1",
                                  (request_key("get_career_stats", {"player_id": pid}),)).fetchone()]


async def rollback_refresh(journal):
    """Remove only this refresh's snapshots after comparing retained evidence."""
    from bot.database.write_operations import write_transaction
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    state = json.loads(journal.read_text(encoding="utf-8"))
    database = Path(state["database"]).resolve(strict=True)
    engine = create_async_engine("sqlite+aiosqlite:///" + database.as_posix())
    try:
        async with async_sessionmaker(engine)() as session:
            async def mutate(write_session):
                await write_session.execute(text("BEGIN IMMEDIATE"))
                for item in reversed(state["results"]):
                    sid = item.get("snapshot_id")
                    if not sid:
                        continue
                    row = (await write_session.execute(text("SELECT * FROM data_snapshots WHERE id=:id"), {"id": sid})).mappings().first()
                    if row is None:
                        continue
                    body = json.loads(row["payload"])
                    if row["kind"] != "get_career_stats" or row["data_key"] != item["data_key"] or body.get("responses") != item["responses"]:
                        raise ValueError("snapshot changed; refusing rollback")
                    expected = datetime.fromisoformat(item["fetched_at"]).astimezone(timezone.utc).replace(tzinfo=None)
                    if datetime.fromisoformat(row["fetched_at"]) != expected:
                        raise ValueError("snapshot observation time changed")
                    tables = (await write_session.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))).scalars().all()
                    for table in tables:
                        quoted = '"' + table.replace('"', '""') + '"'
                        columns = (await write_session.execute(text("PRAGMA table_info("+quoted+")"))).all()
                        if any(col[1] == "snapshot_id" for col in columns):
                            references = (await write_session.execute(text("SELECT count(*) FROM "+quoted+" WHERE snapshot_id=:id"), {"id": sid})).scalar_one()
                            if references:
                                raise ValueError("snapshot still referenced: " + table)
                    await write_session.execute(text("DELETE FROM data_snapshots WHERE id=:id"), {"id": sid})
            await write_transaction(session, mutate)
    finally:
        await engine.dispose()


async def refresh(database, journal):
    from bot.services.active_career_source import fetch_active_career
    from bot.services.nba_api_adapter import NBAApiAdapter
    from bot.services.request_budget import RefreshBudget, refresh_budget
    from bot.services.snapshot_publication import SnapshotPublicationService
    from bot.services.source_observation import TransportEvidence, transport_evidence
    from bot.services.source_publication import build_source_observation
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    database = database.resolve(strict=True)
    pending = missing_players(database)
    state = dict(database=str(database), started_at=datetime.now(timezone.utc).isoformat(),
                 requested=pending, results=[], unattempted=pending.copy(), stopped_reason=None)
    if journal.exists():
        raise ValueError("refusing to overwrite refresh journal")
    journal.parent.mkdir(parents=True, exist_ok=True)

    def save():
        journal.write_text(json.dumps(state, indent=2), encoding="utf-8")

    save()
    transport = NBAApiAdapter(prefer_local_history=False)
    transport.circuit_breaker.failure_threshold = 3
    engine = create_async_engine("sqlite+aiosqlite:///" + database.as_posix(), connect_args={"timeout": 5})
    factory = async_sessionmaker(engine, expire_on_commit=False)
    failures = 0
    try:
        for pid in pending:
            evidence = TransportEvidence()
            token = transport_evidence.set(evidence)
            # One career request, plus one biography request only if needed.
            budget = refresh_budget.set(RefreshBudget(remaining=2, priority=10))
            result = dict(player_id=pid)
            try:
                value = await fetch_active_career(transport, pid)
                observation = await build_source_observation("get_career_stats", {"player_id": pid}, value, evidence,
                    transport=transport, session_factory=factory, prefer_web=False, daily_complete=False,
                    no_results_reference=None, league_observations={})
                result["responses"] = evidence.responses
                # Persist an observation intent before committing, so an interrupted
                # publication can be recovered by data_key and response hashes.
                result["data_key"] = observation.data_key
                result["fetched_at"] = observation.fetched_at.isoformat()
                result["status"] = "publication_pending"
                state["results"].append(result)
                state["unattempted"].remove(pid)
                save()
                async with factory() as session:
                    sid, accepted, reason = await SnapshotPublicationService(session).publish(observation)
                result.update(snapshot_id=sid, status="accepted" if accepted else "rejected", reason=reason)
                failures = 0
            except Exception as exc:
                # Stable classification only: avoid URLs with credentials in exception text.
                result.update(status="failed", error_type=type(exc).__name__)
                if result not in state["results"]:
                    state["results"].append(result)
                    state["unattempted"].remove(pid)
                failures += 1
            finally:
                result["responses"] = evidence.responses
                refresh_budget.reset(budget)
                transport_evidence.reset(token)
                save()
            print(json.dumps(result), flush=True)
            if failures >= 3 or not transport.circuit_breaker.can_execute():
                state["stopped_reason"] = "source_unavailable_circuit_breaker"
                save()
                break
    finally:
        await transport.close()
        await engine.dispose()
    state["finished_at"] = datetime.now(timezone.utc).isoformat()
    state["remaining_missing"] = missing_players(database)
    save()
    print(json.dumps({"requested": len(pending), "remaining": len(state["remaining_missing"]),
                      "unattempted": len(state["unattempted"]), "stopped_reason": state["stopped_reason"]}))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--database", type=Path, required=True)
    p.add_argument("--journal", type=Path, required=True)
    p.add_argument("--rollback", action="store_true")
    a = p.parse_args()
    asyncio.run(rollback_refresh(a.journal) if a.rollback else refresh(a.database, a.journal))
