"""Mixed-source game isolation, atomic publication and bounded calendar recovery."""

from datetime import date, datetime, timedelta, timezone

import pytest
from bot.database.models import DataSnapshot, PlayerGameLogRecord, SyncJob
from bot.database.repositories.sync import SyncRepository
from bot.domain.batch_validation import evaluate_batch
from bot.schemas.batch_validation import BatchDayReference, BatchGameReference
from bot.schemas.operations import request_key
from bot.schemas.player_game_batch import (
    GAME_STAT_FIELDS,
    PlayerGameBatch,
    PlayerGameRow,
)
from bot.schemas.scoreboard import (
    BoxScorePlayerItemDTO,
    GameBoxScoreDTO,
    GameScoreEntryDTO,
    GameStatus,
    ScoreboardDTO,
    TeamBoxScoreDTO,
)
from bot.schemas.stats import GameLogEntryDTO
from bot.schemas.sync import RetentionPolicy, SnapshotInput
from bot.services.local_stats_provider import LocalStatsProvider
from bot.services.player_batch_validation import validate_daily_games
from bot.services.postgame_refresh import PostGameRefreshScheduler
from bot.services.snapshot_publication import SnapshotPublicationService
from sqlalchemy import func, select
from test_durable_sync_storage import storage as _storage

storage = _storage

DAY = date(2026, 10, 10)
HOME, AWAY = 1610612748, 1610612750


def game(index=2, home=124, away=125, *, day=DAY, status="final"):
    year = day.year if day.month >= 7 else day.year - 1
    return GameScoreEntryDTO(
        game_id=f"001{year % 100:02d}{index:05d}",
        home_team_id=HOME,
        home_team_name="Home",
        home_team_tri="HOM",
        home_score=home,
        away_team_id=AWAY,
        away_team_name="Away",
        away_team_tri="AWY",
        away_score=away,
        status=status,
    )


def batch_for(*games, day=DAY):
    year = day.year if day.month >= 7 else day.year - 1
    season = f"{year}-{(year + 1) % 100:02d}"
    rows = []
    for item in games:
        for team_id, score in ((HOME, item.home_score), (AWAY, item.away_score)):
            for index in range(5):
                pid = (
                    int(item.game_id[-5:]) * 100
                    + (10 if team_id == HOME else 20)
                    + index
                )
                points = score if index == 0 else 0
                stats = dict.fromkeys(GAME_STAT_FIELDS, None)
                stats.update(pts=points, reb=0, ast=0, stl=0, blk=0, seconds=2880)
                entry = GameLogEntryDTO(
                    game_id=item.game_id,
                    game_date=day.isoformat(),
                    season_id=season,
                    season_type="Pre Season",
                    min=48,
                    pts=points,
                    reb=0,
                    ast=0,
                    stl=0,
                    blk=0,
                    matchup="HOM vs. AWY",
                )
                rows.append(
                    PlayerGameRow(
                        player_id=pid,
                        team_id=team_id,
                        season=season,
                        competition="Pre Season",
                        entry=entry,
                        statistics=stats,
                    )
                )
    return PlayerGameBatch(
        season=season, competition="Pre Season", date_from=day, date_to=day, rows=rows
    )


def batch_observation(batch, *, offset=0, coverage="partial", **payload):
    return SnapshotInput(
        kind="get_player_game_batch",
        data_key=request_key(
            "get_player_game_batch", batch.model_dump(mode="json", exclude={"rows"})
        ),
        payload={"value": batch.model_dump(mode="json"), **payload},
        source="test",
        source_family="nba",
        source_version="1",
        fetched_at=datetime.now(timezone.utc) + timedelta(seconds=offset),
        coverage_status=coverage,
        known_fields={"value"},
    )


async def save_board(session, *games, day=DAY, offset=0):
    board = ScoreboardDTO(date_str=day.isoformat(), games=list(games))
    return await SyncRepository(session).publish(
        SnapshotInput(
            kind="get_scoreboard",
            data_key=request_key("get_scoreboard", {"game_date": day.isoformat()}),
            payload={"value": board.model_dump(mode="json")},
            source="test",
            source_family="nba",
            source_version="1",
            fetched_at=datetime.now(timezone.utc) + timedelta(seconds=offset),
            coverage_status="complete",
        )
    )


async def save_box(session, item, *, day=DAY):
    batch = batch_for(item, day=day)
    teams = []
    for team_id, home in ((HOME, True), (AWAY, False)):
        players = [
            BoxScorePlayerItemDTO(
                player_id=row.player_id,
                player_name=str(row.player_id),
                minutes="48:00",
                pts=row.entry.pts,
                reb=0,
                ast=0,
                stl=0,
                blk=0,
            )
            for row in batch.rows
            if row.team_id == team_id
        ]
        teams.append(
            TeamBoxScoreDTO(
                game_id=item.game_id,
                team_id=team_id,
                team_name="Team",
                team_tri="HOM" if home else "AWY",
                is_home=home,
                total_score=item.home_score if home else item.away_score,
                all_players=players,
            )
        )
    box = GameBoxScoreDTO(
        game_id=item.game_id,
        game_date=day.isoformat(),
        status="final",
        home_team=teams[0],
        away_team=teams[1],
    )
    return await SyncRepository(session).publish(
        SnapshotInput(
            kind="get_game_box_score",
            data_key=request_key("get_game_box_score", {"game_id": item.game_id}),
            payload={"value": box.model_dump(mode="json")},
            source="test",
            source_family="nba",
            source_version="1",
            fetched_at=datetime.now(timezone.utc),
            coverage_status="complete",
            game_status="final",
        )
    )


def evaluate(batch, *games, complete=True, recent=True):
    return evaluate_batch(
        batch,
        (
            BatchDayReference(
                day=batch.date_to,
                complete=complete,
                games=tuple(
                    BatchGameReference(
                        day=batch.date_to, game=item, score_confirmed=recent
                    )
                    for item in games
                ),
            ),
        ),
        checked_at=datetime.now(timezone.utc),
    )


@pytest.mark.parametrize(
    "case,reason",
    [
        ("score", "final_points_mismatch"),
        ("team", "team_identity_mismatch"),
        ("missing", "missing_game"),
        ("unknown", "unknown_points"),
        ("identity", "row_statistics_mismatch"),
        ("minutes", "row_minutes_mismatch"),
    ],
)
def test_game_errors_do_not_discard_other_games(case, reason):
    bad, good = game(), game(3, 100, 99)
    batch = batch_for(bad, good)
    rows = list(batch.rows)
    if case == "missing":
        rows = rows[10:]
    else:
        row = rows[0]
        data = row.model_dump()
        if case == "score":
            data["entry"]["pts"] = data["statistics"]["pts"] = 105
        elif case == "team":
            data["team_id"] = 1610612747
        elif case == "unknown":
            data["entry"]["pts"] = data["statistics"]["pts"] = None
        elif case == "identity":
            data["statistics"]["reb"] = 1
        else:
            data["entry"]["min"] = 47
        rows[0] = PlayerGameRow.model_validate(data)
    report = evaluate(batch.model_copy(update={"rows": rows}), bad, good)
    assert not report.complete
    assert report.decisions[0].reason == reason
    assert report.admitted_game_ids == {good.game_id}


def test_unknown_reference_nonfinal_and_empty_day_are_distinct():
    item = game()
    batch = batch_for(item)
    assert evaluate(batch).decisions[0].reason == "missing_game_reference"
    assert (
        evaluate(batch, item, recent=False).decisions[0].reason
        == "final_score_not_confirmed"
    )
    assert (
        evaluate(batch, item.model_copy(update={"status": GameStatus.LIVE}))
        .decisions[0]
        .reason
        == "final_not_confirmed"
    )
    empty = batch.model_copy(update={"rows": []})
    assert evaluate(empty).complete
    assert not evaluate(empty, complete=False).complete


def test_first_import_detects_missing_zero_point_player_without_previous_rows():
    item = game()
    raw = batch_for(item)
    # No prior Game Log exists and the score still matches after this removal.
    rows = list(raw.rows)
    assert rows.pop(1).entry.pts == 0
    report = evaluate(raw.model_copy(update={"rows": rows}), item)
    assert not report.complete and not report.admitted_game_ids
    assert report.decisions[0].reason == "incomplete_team_minutes"


def test_overtime_minutes_require_matching_reference_and_both_teams():
    item = game().model_copy(update={"home_ot": [10], "away_ot": [11]})
    raw = batch_for(item)
    data = raw.model_dump()
    for row in data["rows"]:
        row["statistics"]["seconds"] = 53 * 60
        row["entry"]["min"] = 53
    overtime = PlayerGameBatch.model_validate(data)
    assert evaluate(overtime, item).complete
    assert not evaluate(overtime, game()).complete
    data["rows"][0]["statistics"]["seconds"] -= 10
    assert not evaluate(PlayerGameBatch.model_validate(data), item).complete


@pytest.mark.asyncio
async def test_mixed_batch_keeps_conflicting_game_and_updates_only_verified_rows(
    storage,
):
    bad, good = game(), game(3, 100, 99)
    old = batch_for(bad, game(3, 90, 89))
    new = batch_for(game(home=105, away=111), good)
    async with storage() as session:
        await SyncRepository(session).publish(
            batch_observation(old, offset=-2, coverage="complete")
        )
        await save_board(session, bad, good)
        sid, accepted, reason = await SnapshotPublicationService(session).publish(
            batch_observation(new)
        )
        assert accepted, reason
        saved = await SyncRepository(session).latest(batch_observation(new).data_key)
        assert saved.snapshot_id == sid and saved.coverage_status == "partial"
        assert saved.payload["value"] == new.model_dump(mode="json")
        rows = list(await session.scalars(select(PlayerGameLogRecord)))
        assert len(rows) == 20
        assert (
            sum(row.entry["pts"] for row in rows if row.game_id == bad.game_id) == 249
        )
        assert (
            sum(row.entry["pts"] for row in rows if row.game_id == good.game_id) == 199
        )
        assert len({row.snapshot_id for row in rows}) == 2
        assert (
            saved.payload["batch_validation"]["decisions"][0]["reason"]
            == "final_points_mismatch"
        )
        assert (
            await SnapshotPublicationService(session).publish(
                batch_observation(new, offset=1)
            )
        )[1]
        assert (
            await session.scalar(select(func.count()).select_from(PlayerGameLogRecord))
            == 20
        )


@pytest.mark.asyncio
async def test_authoritative_final_resolves_window_without_accepting_conflicting_rows(
    storage,
):
    item = game()
    raw = batch_for(game(home=105, away=111))
    async with storage() as session:
        await save_board(
            session,
            item.model_copy(update={"status": GameStatus.LIVE, "home_score": 10}),
            offset=-1000,
        )
        final_id, _, _ = await save_box(session, item)
        _, accepted, reason = await SnapshotPublicationService(session).publish(
            batch_observation(raw)
        )
        assert accepted, reason
        saved = await SyncRepository(session).latest(batch_observation(raw).data_key)
        decision = saved.payload["batch_validation"]["decisions"][0]
        assert decision["status"] == "conflict" and decision["resolved_by_final"]
        assert saved.coverage_status == "complete"
        rows = list(await session.scalars(select(PlayerGameLogRecord)))
        assert len(rows) == 10 and all(row.snapshot_id == final_id for row in rows)
        assert sum(row.entry["pts"] for row in rows) == 249


@pytest.mark.asyncio
async def test_writer_rechecks_changed_reference_and_does_not_trust_supplied_report(
    storage,
):
    item = game()
    raw = batch_for(item)
    async with storage() as session:
        await save_board(session, item)
    stale = await validate_daily_games(raw, storage)
    assert stale.complete
    async with storage() as session:
        await save_board(session, game(home=120, away=119), offset=1)
        observed = batch_observation(
            raw, batch_validation=stale.model_dump(mode="json")
        )
        with pytest.raises(ValueError, match="transactional application"):
            await SyncRepository(session).publish(observed)
        assert (await SnapshotPublicationService(session).publish(observed))[1]
        assert (
            await session.scalar(select(func.count()).select_from(PlayerGameLogRecord))
            == 0
        )
        saved = await SyncRepository(session).latest(observed.data_key)
        assert not saved.payload["batch_validation"]["complete"]
        assert (
            saved.payload["batch_validation"]["references"][0]["snapshot_id"]
            != stale.references[0].snapshot_id
        )


@pytest.mark.asyncio
async def test_batch_projection_failure_rolls_back_snapshot_and_rows(
    storage, monkeypatch
):
    import bot.services.snapshot_publication as publication

    original = publication.apply_accepted_snapshot

    async def failing(*args):
        await original(*args)
        raise RuntimeError("simulated projection failure")

    async with storage() as session:
        await save_board(session, game())
        before = await session.scalar(select(func.count()).select_from(DataSnapshot))
        monkeypatch.setattr(publication, "apply_accepted_snapshot", failing)
        with pytest.raises(RuntimeError, match="simulated"):
            await SnapshotPublicationService(session).publish(
                batch_observation(batch_for(game()))
            )
        assert (
            await session.scalar(select(func.count()).select_from(DataSnapshot))
            == before
        )
        assert (
            await session.scalar(select(func.count()).select_from(PlayerGameLogRecord))
            == 0
        )


@pytest.mark.asyncio
async def test_batch_references_survive_cleanup_even_without_projected_rows(storage):
    async with storage() as session:
        first_id, _, _ = await save_board(session, game(), offset=-100)
        await SnapshotPublicationService(session).publish(
            batch_observation(batch_for(game(home=105)))
        )
        for i in range(3):
            await save_board(session, game(), offset=i)
        await SyncRepository(
            session, RetentionPolicy(ordinary_versions_per_key=1)
        ).cleanup()
        assert await session.get(DataSnapshot, first_id) is not None


@pytest.mark.asyncio
async def test_partial_window_uses_sparse_recovery_and_closes_after_final(storage):
    day = date.today() - timedelta(days=1)
    bad, good = game(day=day), game(3, 100, 99, day=day)
    async with storage() as session:
        for offset in range(3):
            target = day - timedelta(days=offset)
            await save_board(session, *((bad, good) if offset == 0 else ()), day=target)
        raw = batch_for(game(home=105, away=111, day=day), good, day=day)
        await SnapshotPublicationService(session).publish(batch_observation(raw))
    local = LocalStatsProvider(session_factory=storage)
    scheduler = PostGameRefreshScheduler(local)
    assert not await scheduler.schedule(day.isoformat(), delay=0)
    async with storage() as session:
        jobs = list(await session.scalars(select(SyncJob)))
        assert [(row.operation, row.arguments) for row in jobs] == [
            ("get_game_box_score", {"game_id": bad.game_id}),
            ("get_game_box_score", {"game_id": good.game_id}),
        ]
        job = await SyncRepository(session).claim("test")
        await SyncRepository(session).finish(
            job, error_code="conflict", retry_seconds=300, max_attempts=1
        )
        saved_job = await session.get(SyncJob, job.job_id)
        await session.refresh(saved_job)
        deadline = saved_job.next_attempt_at
    assert not await PostGameRefreshScheduler(local).schedule(day.isoformat(), delay=0)
    async with storage() as session:
        assert (await session.get(SyncJob, job.job_id)).next_attempt_at == deadline
        await save_box(session, bad, day=day)
    assert not await scheduler.schedule(day.isoformat(), delay=0)
    async with storage() as session:
        await save_box(session, good, day=day)
    assert await scheduler.schedule(day.isoformat(), delay=0)
    async with storage() as session:
        assert (
            await SyncRepository(session).latest("daily-refresh-v4:" + day.isoformat())
        ).payload["completed"]
        assert await session.scalar(select(func.count()).select_from(SyncJob)) == 2


@pytest.mark.asyncio
async def test_old_cursor_does_not_block_latest_day_or_move_across_gap(storage):
    today = date.today()
    old = today - timedelta(days=10)
    year = today.year if today.month >= 7 else today.year - 1
    key = f"player-day-cursor:{year}-{(year + 1) % 100:02d}"
    async with storage() as session:
        await SyncRepository(session).publish(
            SnapshotInput(
                data_key=key,
                kind="scheduler",
                payload={"next_day": old.isoformat()},
                source="test",
                source_version="1",
                source_family="internal",
                fetched_at=datetime.now(timezone.utc),
            )
        )
        for offset in range(1, 6):
            await save_board(session, day=today - timedelta(days=offset))
    await PostGameRefreshScheduler(
        LocalStatsProvider(session_factory=storage)
    ).catch_up(today)
    async with storage() as session:
        assert (
            await SyncRepository(session).latest(
                "daily-refresh-v4:" + (today - timedelta(days=1)).isoformat()
            )
        ).payload["completed"]
        assert (await SyncRepository(session).latest(key)).payload[
            "next_day"
        ] == old.isoformat()
        assert not list(await session.scalars(select(SyncJob)))


@pytest.mark.asyncio
@pytest.mark.parametrize("loss", ["field", "participant"])
async def test_matching_score_cannot_erase_known_fields_or_zero_point_player(
    storage, loss
):
    item = game()
    original = batch_for(item)
    rows = list(original.rows)
    if loss == "field":
        data = rows[0].model_dump()
        data["entry"]["reb"] = data["statistics"]["reb"] = None
        rows[0] = PlayerGameRow.model_validate(data)
    else:
        rows.pop(1)  # This participant has zero points; team score still matches.
    async with storage() as session:
        await SyncRepository(session).publish(
            batch_observation(original, offset=-1, coverage="complete")
        )
        await save_board(session, item)
        observed = batch_observation(original.model_copy(update={"rows": rows}))
        assert (await SnapshotPublicationService(session).publish(observed))[1]
        saved = await SyncRepository(session).latest(observed.data_key)
        assert saved.coverage_status == "partial"
        assert saved.payload["batch_validation"]["decisions"][0]["reason"] == (
            "lost_known_player_fields" if loss == "field" else "lost_known_participant"
        )
        actual = list(await session.scalars(select(PlayerGameLogRecord)))
        assert len(actual) == 10 and all(row.entry["reb"] == 0 for row in actual)


@pytest.mark.asyncio
async def test_corrected_source_replaces_conflict_without_duplicates(storage):
    item = game()
    async with storage() as session:
        await save_board(session, item)
        observed = batch_observation(batch_for(game(home=105, away=111)))
        assert (await SnapshotPublicationService(session).publish(observed))[1]
        assert (
            await session.scalar(select(func.count()).select_from(PlayerGameLogRecord))
            == 0
        )
        for offset in (1, 2):
            corrected = batch_observation(batch_for(item), offset=offset)
            assert (await SnapshotPublicationService(session).publish(corrected))[1]
        saved = await SyncRepository(session).latest(observed.data_key)
        assert saved.coverage_status == "complete"
        actual = list(await session.scalars(select(PlayerGameLogRecord)))
        assert len(actual) == 10 and sum(row.entry["pts"] for row in actual) == 249


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["identity", "rebounds", "minutes"])
async def test_equal_team_scores_cannot_hide_disagreement_with_final(storage, change):
    item = game()
    raw = batch_for(item)
    data = raw.model_dump()
    if change == "identity":
        data["rows"][0]["player_id"] = 9999999
    elif change == "rebounds":
        data["rows"][0]["entry"]["reb"] = data["rows"][0]["statistics"]["reb"] = 1
    else:
        data["rows"][0]["statistics"]["seconds"] = 2870
    raw = PlayerGameBatch.model_validate(data)
    async with storage() as session:
        await save_board(session, item)
        final_id, _, _ = await save_box(session, item)
        observed = batch_observation(raw)
        assert (await SnapshotPublicationService(session).publish(observed))[1]
        saved = await SyncRepository(session).latest(observed.data_key)
        result = saved.payload["batch_validation"]["decisions"][0]
        assert result["status"] == "conflict" and result["resolved_by_final"]
        assert all(
            row.snapshot_id == final_id
            for row in await session.scalars(select(PlayerGameLogRecord))
        )


def test_duplicate_rows_and_invalid_window_fail_structural_validation():
    from pydantic import ValidationError

    data = batch_for(game()).model_dump()
    with pytest.raises(ValidationError, match="duplicate player game identity"):
        PlayerGameBatch.model_validate(data | {"rows": data["rows"] * 2})
    with pytest.raises(ValidationError, match="one to seven days"):
        PlayerGameBatch.model_validate(data | {"date_to": DAY + timedelta(days=7)})


@pytest.mark.asyncio
async def test_expired_unresolved_day_is_recorded_without_network_jobs(storage):
    day = date.today() - timedelta(days=10)
    scheduler = PostGameRefreshScheduler(LocalStatsProvider(session_factory=storage))
    assert not await scheduler.schedule(day.isoformat(), delay=0)
    assert not await scheduler.schedule(day.isoformat(), delay=0)
    async with storage() as session:
        marker = await SyncRepository(session).latest(
            "daily-refresh-v4:" + day.isoformat()
        )
        assert marker.payload["reason"] == "recovery_window_expired"
        assert not marker.payload["completed"]
        assert not list(await session.scalars(select(SyncJob)))
        assert await session.scalar(select(func.count()).select_from(DataSnapshot)) == 1


def test_inconsistent_duplicate_references_do_not_choose_arbitrary_match():
    raw = batch_for(game())
    refs = (
        BatchGameReference(day=DAY, game=game(), score_confirmed=True),
        BatchGameReference(day=DAY, game=game(home=125), score_confirmed=True),
    )
    report = evaluate_batch(
        raw,
        (BatchDayReference(day=DAY, complete=True, games=refs),),
        checked_at=datetime.now(timezone.utc),
    )
    assert not report.complete and not report.admitted_game_ids
    assert report.decisions[0].reason == "ambiguous_game_reference"


@pytest.mark.asyncio
async def test_short_reads_and_single_writer_do_not_share_batch_decisions(
    tmp_path, monkeypatch
):
    import bot.services.player_batch_validation as validation
    from bot.database import session as application_database
    from bot.database.base import Base
    from bot.database.read_session import ShortReadSession
    from bot.database.writer import AsyncDatabaseWriter
    from sqlalchemy.ext.asyncio import (
        AsyncSession,
        async_sessionmaker,
        create_async_engine,
    )

    url = "sqlite+aiosqlite:///" + (tmp_path / "batch-writer.sqlite").as_posix()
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
    prepare = validation.prepare_batch_publication
    seen = []

    async def record_transaction(session, observation):
        seen.append(session.info.get("writer_transaction"))
        return await prepare(session, observation)

    monkeypatch.setattr(validation, "prepare_batch_publication", record_transaction)
    try:
        async with writer_engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        writer.start()
        async with readers() as session:
            await save_board(session, game())
            bad = batch_observation(batch_for(game(home=105, away=111)))
            assert (await SnapshotPublicationService(session).publish(bad))[1]
            assert not list(await session.scalars(select(PlayerGameLogRecord)))
            good = batch_observation(batch_for(game()), offset=1)
            assert (await SnapshotPublicationService(session).publish(good))[1]
            assert len(list(await session.scalars(select(PlayerGameLogRecord)))) == 10
            assert reader_engine.pool.checkedout() == 0
        assert seen == [True, True]
        assert writer.completed_jobs == 3
    finally:
        await writer.stop()
        await reader_engine.dispose()
        await writer_engine.dispose()


@pytest.mark.asyncio
async def test_worker_completes_partial_processing_without_retrying_whole_batch(
    storage,
):
    from bot.services.background_sync import BackgroundSyncWorker

    raw = batch_for(game(home=105, away=111), game(3, 100, 99))
    observed = batch_observation(raw)
    args = raw.model_dump(mode="json", exclude={"rows"})
    async with storage() as session:
        await save_board(session, game(), game(3, 100, 99))
        job_id = await SyncRepository(session).enqueue(
            observed.data_key, observed.kind, args
        )

    async def fetch(arguments):
        assert arguments == args
        return observed

    worker = BackgroundSyncWorker({observed.kind: fetch}, session_factory=storage)
    assert await worker.run_once()
    assert not await worker.run_once()
    async with storage() as session:
        job = await session.get(SyncJob, job_id)
        assert job.state == "completed" and job.last_error is None
        saved = await SyncRepository(session).latest(observed.data_key)
        assert (
            saved.coverage_status == "partial"
            and saved.verification_status == "insufficient"
        )
        assert saved.payload["batch_validation"]["decisions"][0]["status"] == "conflict"
        assert len(list(await session.scalars(select(PlayerGameLogRecord)))) == 10


@pytest.mark.parametrize(
    "competition,prefix",
    [("Pre Season", "001"), ("Regular Season", "002"), ("Playoffs", "004")],
)
def test_isolation_rule_is_shared_by_all_supported_competitions(competition, prefix):
    raw = batch_for(game(home=105, away=111)).model_dump()
    raw["competition"] = competition
    gid = prefix + game().game_id[3:]
    for row in raw["rows"]:
        row["competition"] = row["entry"]["season_type"] = competition
        row["entry"]["game_id"] = gid
    reference = game().model_copy(update={"game_id": gid})
    report = evaluate(PlayerGameBatch.model_validate(raw), reference)
    assert not report.complete and not report.admitted_game_ids
    assert report.decisions[0].reason == "final_points_mismatch"


@pytest.mark.asyncio
async def test_external_preseason_rows_are_checked_but_not_projected_by_new_path(
    storage,
):
    reference = game().model_copy(update={"away_team_id": 50015})
    raw = batch_for(game()).model_dump()
    for row in raw["rows"]:
        if row["team_id"] == AWAY:
            row["team_id"] = 50015
    batch = PlayerGameBatch.model_validate(raw)
    async with storage() as session:
        await save_board(session, reference)
        observed = batch_observation(batch)
        assert (await SnapshotPublicationService(session).publish(observed))[1]
        saved = await SyncRepository(session).latest(observed.data_key)
        assert saved.coverage_status == "complete"
        rows = list(await session.scalars(select(PlayerGameLogRecord)))
        assert len(rows) == 5
        assert {row.player_id for row in rows} == {
            item.player_id for item in batch.rows if item.team_id == HOME
        }
