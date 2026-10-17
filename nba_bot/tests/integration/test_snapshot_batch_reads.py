"""Batched observation selection keeps the same publication/quarantine rules."""
import pytest
from datetime import timedelta
from sqlalchemy import event

from bot.database.repositories.sync import SyncRepository
from test_durable_sync_storage import NOW, observation, storage
from test_stats_only_publication import box


@pytest.mark.asyncio
async def test_batch_matches_latest_order_and_uses_one_query(storage):
    keys = [f"boxscore:{i:010}" for i in range(15)]
    async with storage() as session:
        repo = SyncRepository(session)
        for key in keys:
            _, accepted, _ = await repo.publish(observation(data_key=key))
            assert accepted
            _, accepted, _ = await repo.publish(observation(
                data_key=key, source="second-reference", fetched_at=NOW + timedelta(seconds=1)))
            assert accepted
            _, accepted, reason = await repo.publish(observation(
                data_key=key, source="rejected-tie", fetched_at=NOW + timedelta(seconds=1)))
            assert not accepted and reason == "older_observation"
        await repo.quarantine(issue_key="one-key", source="second-reference",
                              data_key=keys[0], source_sha256="b" * 64, evidence={"scope": "one"})
        statements = []
        engine = session.bind.sync_engine

        def executed(conn, cursor, statement, parameters, context, many):
            statements.append(statement)

        event.listen(engine, "before_cursor_execute", executed)
        try:
            batch = await repo.latest_many([*keys, keys[0], "not-present"])
            assert len(statements) == 1
        finally:
            event.remove(engine, "before_cursor_execute", executed)
        assert set(batch) == set(keys)
        assert batch[keys[0]].source == "test-reference"
        assert all(batch[key].source == "second-reference" for key in keys[1:])
        for key in keys:
            assert batch[key] == await repo.latest(key)
        # A new quarantine must take effect immediately; no completed-row cache.
        await repo.quarantine(issue_key="global", source="second-reference",
                              data_key=None, source_sha256="c" * 64, evidence={"scope": "all"})
        again = await repo.latest_many(keys)
        assert all(row.source == "test-reference" for row in again.values())
        assert await repo.latest_many([]) == {}


@pytest.mark.asyncio
async def test_batch_bounds_parameters_and_does_not_share_mutable_payloads(storage):
    async with storage() as session:
        repo = SyncRepository(session)
        key = "boxscore:0025000046"
        await repo.publish(observation())
        keys = [f"missing'{i}" for i in range(256)] + [key, key]
        statements = []
        engine = session.bind.sync_engine

        def executed(conn, cursor, statement, parameters, context, many):
            statements.append(statement)

        event.listen(engine, "before_cursor_execute", executed)
        try:
            batch = await repo.latest_many(keys)
            assert len(statements) == 2
        finally:
            event.remove(engine, "before_cursor_execute", executed)
        assert set(batch) == {key}
        batch[key].payload["points"] = -1
        again = await repo.latest_many([key])
        assert again[key].payload["points"] == 47


@pytest.mark.asyncio
async def test_score_projection_keeps_source_evidence_and_latest_source_rules(storage):
    from bot.schemas.scoreboard import BoxScorePlayerItemDTO
    value = box().model_copy(update={"status": "live", "game_date": "2026-10-06"})
    home = value.home_team.model_copy(update={
        "total_score": 17, "periods": [17], "all_players": [
            BoxScorePlayerItemDTO(player_id=42, player_name="Player", minutes="5:00", pts=17)]})
    value = value.model_copy(update={"home_team": home})
    payload = {"value": value.model_dump(mode="json")}
    key = "score-projection"
    async with storage() as session:
        repo = SyncRepository(session)
        await repo.publish(observation(data_key=key, kind="get_game_box_score",
            source_version="stats-web-v3", payload=payload, known_fields=frozenset()))
        original = await repo.latest(key)
        statements = []
        engine = session.bind.sync_engine

        def executed(conn, cursor, statement, parameters, context, many):
            statements.append(statement)

        event.listen(engine, "before_cursor_execute", executed)
        try:
            projected = await repo.scoreboard_overlays([key, key, "missing"])
            assert await repo.scoreboard_overlays([]) == {}
            assert len(statements) == 1
            assert "known_fields" not in statements[0]
        finally:
            event.remove(engine, "before_cursor_execute", executed)
        score = projected[key]
        assert score.source_sha256 == original.content_sha256
        assert score.snapshot_id == original.snapshot_id and score.fetched_at == original.fetched_at
        assert score.score.home_team.total_score == 17 and score.score.home_team.periods == (17,)
        assert not hasattr(score.score.home_team, "all_players")
        assert (await repo.latest(key)).payload == original.payload
        assert original.payload["value"]["home_team"]["all_players"][0]["pts"] == 17
        # Do not select an older web score when the latest accepted source is different.
        await repo.publish(observation(data_key=key, kind="get_game_box_score",
            source="new-source", source_version="stats-v2", payload=payload,
            fetched_at=NOW + timedelta(seconds=1), known_fields=frozenset()))
        assert await repo.scoreboard_overlays([key]) == {}
        await repo.quarantine(issue_key="new-source", source="new-source",
                              data_key=key, source_sha256="d" * 64, evidence={"scope": key})
        assert (await repo.scoreboard_overlays([key]))[key].snapshot_id == original.snapshot_id
