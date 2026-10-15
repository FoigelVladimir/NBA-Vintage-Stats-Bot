from copy import deepcopy
from datetime import datetime, timedelta, timezone

import pytest
from bot.domain.final_roster_correction import final_roster_corrections
from bot.domain.publication import observed_fields, rejection_reason
from bot.schemas.sync import SnapshotInput, StoredSnapshot


def correction_pair(game_id="0012600054"):
    now = datetime.now(timezone.utc)

    def team(team_id, base):
        return dict(
            team_id=team_id,
            total_score=100,
            ot=[],
            all_players=[
                dict(
                    player_id=base + i,
                    player_name=f"Player {base + i}",
                    minutes="48:00",
                    pts=20,
                    is_dnp=False,
                )
                for i in range(5)
            ],
        )

    body = dict(
        game_id=game_id,
        game_date="2026-10-14",
        status="final",
        home_team=team(1610612759, 100),
        away_team=team(1610612756, 200),
    )

    def observation(value, at, stored=False):
        fields = dict(
            data_key=f"box:{game_id}",
            kind="get_game_box_score",
            source="nba:upstream",
            source_family="nba",
            source_version="stats-web-v3",
            coverage_status="complete",
            verification_status="source_matched",
            game_status=value["status"],
            fetched_at=at,
            payload={
                "value": value,
                "responses": [
                    {
                        "source": "nba_web_boxscore",
                        "http_status": 200,
                        "sha256": "a" * 64,
                    }
                ],
            },
            known_fields=observed_fields(value),
        )
        if stored:
            return StoredSnapshot(**fields, snapshot_id=1, content_sha256="b" * 64)
        return SnapshotInput(**fields)

    live = deepcopy(body)
    live["status"] = "live"
    live["away_team"]["all_players"].append(
        dict(
            player_id=999,
            player_name="Removed",
            minutes="03:32",
            pts=0,
            stl=1,
            is_dnp=False,
        )
    )
    return (
        observation(live, now - timedelta(minutes=2), True),
        observation(deepcopy(body), now - timedelta(minutes=1), True),
        observation(body, now),
    )


@pytest.mark.parametrize("game_id", ["0012600054", "0022600123", "0042600001"])
def test_repeated_official_correction_is_game_independent(game_id):
    old, confirmation, new = correction_pair(game_id)
    assert rejection_reason(new, old) == "lost_known_fields"
    assert rejection_reason(new, old, final_confirmation=confirmation) is None
    correction = final_roster_corrections(new, old, confirmation)
    assert correction[0]["previous_row"]["stl"] == 1
    assert correction[0]["player_id"] == 999
    assert len(new.payload["value"]["away_team"]["all_players"]) == 5


@pytest.mark.parametrize(
    "bad",
    [
        "no_confirmation",
        "too_soon",
        "different_final",
        "truncated",
        "scorer",
        "plausible_live",
        "disputed",
        "wrong_source",
        "wrong_team",
        "duplicate",
        "unknown_minutes",
        "lost_other_field",
        "forged_payload",
    ],
)
def test_correction_does_not_bypass_missing_sporting_facts(bad):
    old, confirmation, new = correction_pair()
    payload = deepcopy(new.payload)
    if bad == "no_confirmation":
        confirmation = None
    elif bad == "too_soon":
        confirmation = confirmation.model_copy(
            update={"fetched_at": new.fetched_at - timedelta(seconds=59)}
        )
    elif bad == "different_final":
        confirmation = confirmation.model_copy(update={"payload": {"value": {}}})
    elif bad in ("scorer", "plausible_live"):
        prior = deepcopy(old.payload)
        if bad == "scorer":
            prior["value"]["away_team"]["all_players"][-1]["pts"] = 2
        else:
            prior["value"]["away_team"]["all_players"][0]["minutes"] = "40:00"
        old = old.model_copy(update={"payload": prior})
    elif bad == "disputed":
        new = new.model_copy(update={"verification_status": "disputed"})
    elif bad == "wrong_source":
        payload["responses"] = []
    elif bad == "wrong_team":
        payload["value"]["away_team"]["team_id"] = 1610612747
    elif bad == "duplicate":
        payload["value"]["away_team"]["all_players"].append(
            payload["value"]["away_team"]["all_players"][0]
        )
    elif bad == "unknown_minutes":
        payload["value"]["away_team"]["all_players"][0]["minutes"] = "unknown"
    elif bad == "lost_other_field":
        del payload["value"]["home_team"]["all_players"][0]["pts"]
    elif bad == "forged_payload":
        confirmation = None
        payload["final_roster_correction"] = {
            "removed_rows": [{"player_id": 999, "side": "away_team"}]
        }
    elif bad == "truncated":
        payload["value"]["home_team"]["all_players"].pop()
    new = new.model_copy(
        update={"payload": payload, "known_fields": observed_fields(payload["value"])}
    )
    assert rejection_reason(new, old, final_confirmation=confirmation) is not None


@pytest.mark.asyncio
async def test_repository_keeps_correction_evidence_and_rolls_back_atomically(
    test_session,
):
    from bot.database.models import DataSnapshot
    from bot.database.repositories.sync import SyncRepository
    from sqlalchemy import select

    old, confirmation, new = correction_pair()
    repo = SyncRepository(test_session)

    async def no_projection(*args):
        pass

    prior_id, accepted, _ = await repo.publish(old, projector=no_projection)
    assert accepted
    confirm_id, accepted, reason = await repo.publish(
        confirmation, projector=no_projection
    )
    assert not accepted and reason == "lost_known_fields"

    async def broken_projection(*args):
        raise RuntimeError("projection fails")

    with pytest.raises(RuntimeError, match="projection fails"):
        await repo.publish(new, projector=broken_projection)
    assert (await repo.latest(old.data_key)).snapshot_id == prior_id
    snapshot_id, accepted, reason = await repo.publish(new, projector=no_projection)
    assert accepted and reason is None
    saved = await repo.latest(old.data_key)
    proof = saved.payload["final_roster_correction"]
    assert saved.snapshot_id == snapshot_id
    assert proof["previous_snapshot_id"] == prior_id
    assert proof["confirmation_snapshot_id"] == confirm_id
    assert proof["removed_rows"][0]["previous_row"]["minutes"] == "03:32"
    # Later normal confirmations must not let retention erase the correction trail.
    for minute in range(1, 5):
        await repo.publish(
            new.model_copy(
                update={"fetched_at": new.fetched_at + timedelta(minutes=minute)}
            ),
            projector=no_projection,
        )
    await repo.cleanup(at=new.fetched_at + timedelta(days=60))
    assert (
        await test_session.scalar(
            select(DataSnapshot.id).where(DataSnapshot.id == snapshot_id)
        )
        == snapshot_id
    )
    assert (
        await test_session.scalar(
            select(DataSnapshot.id).where(DataSnapshot.id == confirm_id)
        )
        == confirm_id
    )


@pytest.mark.asyncio
async def test_final_correction_with_short_reader_and_single_writer(
    tmp_path, monkeypatch
):
    from bot.database import session as application_database
    from bot.database.base import Base
    from bot.database.read_session import ShortReadSession
    from bot.database.repositories.sync import SyncRepository
    from bot.database.writer import AsyncDatabaseWriter
    from sqlalchemy.ext.asyncio import (
        AsyncSession,
        async_sessionmaker,
        create_async_engine,
    )

    url = "sqlite+aiosqlite:///" + (tmp_path / "final-correction.sqlite").as_posix()
    reader_engine = create_async_engine(url, pool_size=1, max_overflow=0)
    writer_engine = create_async_engine(url, pool_size=1, max_overflow=0)
    readers = async_sessionmaker(
        reader_engine, class_=ShortReadSession, info={"use_database_writer": True}
    )
    writers = async_sessionmaker(
        writer_engine, class_=AsyncSession, expire_on_commit=False
    )
    writer = AsyncDatabaseWriter(writers)
    monkeypatch.setattr(application_database, "db_writer", writer)

    async def no_projection(*args):
        pass

    try:
        async with writer_engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        writer.start()
        old, confirmation, new = correction_pair()
        async with readers() as session:
            repo = SyncRepository(session)
            assert (await repo.publish(old, projector=no_projection))[1]
            assert (await repo.publish(confirmation, projector=no_projection))[
                2
            ] == "lost_known_fields"
            assert (await repo.publish(new, projector=no_projection))[1]
            saved = await repo.latest(new.data_key)
            assert saved.game_status == "final"
            assert (
                saved.payload["final_roster_correction"]["removed_rows"][0]["player_id"]
                == 999
            )
            assert reader_engine.pool.checkedout() == 0
        assert writer.completed_jobs == 3
    finally:
        await writer.stop()
        await reader_engine.dispose()
        await writer_engine.dispose()
