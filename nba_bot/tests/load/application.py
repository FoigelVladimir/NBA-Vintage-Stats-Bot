"""Real dispatcher and storage runtime behind loopback IPC, with offline sources."""
import asyncio
import json
import logging
import os
import sqlite3
import sys
import time
from collections import Counter
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.load.safety import install_firewall


def is_screen_error(record: logging.LogRecord) -> bool:
    """Count optional DB failures that a handler catches while rendering a card."""
    if record.levelno >= logging.ERROR:
        return True
    if record.levelno < logging.WARNING:
        return False
    message = record.getMessage().casefold()
    return any(term in message for term in (
        "timeouterror", "operationalerror", "queuepool limit",
        "database is locked", "database table is locked",
    ))


async def serve(run_dir: Path) -> None:
    # Install before application imports or client construction.
    install_firewall()
    from bot.config import config
    from bot.runtime_gc import runtime_gc_policy
    with runtime_gc_policy(config.gc_threshold0):
        await _serve(run_dir)


async def _serve(run_dir: Path) -> None:
    import main
    from aiogram.dispatcher.event.bases import UNHANDLED
    from bot.config import config
    from bot.database import db_writer
    from bot.database.models import DataSnapshot
    from bot.database.repositories.sync import snapshot_dto
    from bot.database.session import (
        async_session_maker,
        engine,
        get_database_file_path,
        get_session,
        write_engine,
    )
    from bot.middlewares.data_status import DataStatusMiddleware
    from bot.middlewares.db import DatabaseSessionMiddleware
    from bot.middlewares.live_view import LiveViewMiddleware
    from bot.middlewares.throttling import ThrottlingMiddleware
    from bot.schemas.operations import RESULT_TYPES, request_key
    from bot.schemas.sync import SnapshotInput
    from bot.services.player_search import PlayerSearchService
    from bot.services.source_policy import SourceBackpressure
    from pydantic import TypeAdapter
    from sqlalchemy import select
    from tests.load.scenarios import Action, make_update
    from tests.load.transport import OfflineTelegramSession, responses

    database = get_database_file_path().resolve()
    if database != (run_dir / "database.sqlite").resolve() or "PLACEHOLDER" not in config.bot_token:
        raise PermissionError("Stand database or placeholder token boundary violated")
    if (Path.cwd() / ".env").exists():
        raise PermissionError("Stand must never load an existing .env")
    rendered_transport = os.environ.get('NBA_LOAD_RENDERED_TRANSPORT') == '1'
    session = OfflineTelegramSession(rendered_transport=rendered_transport)
    await main.bot.session.close()
    main.bot.session = session
    dp = main.dp
    fixtures = {}
    misses = Counter()
    calls = Counter()
    failures = Counter()

    class ScreenErrors(logging.Handler):
        def emit(self, record):
            captured = responses.get()
            if captured is not None and is_screen_error(record):
                captured.append({"application_error": record.name})

    screen_errors = ScreenErrors()
    logging.getLogger().addHandler(screen_errors)

    class WorkerErrors(logging.Handler):
        def emit(self, record):
            if record.levelno >= logging.WARNING:
                failures[record.name + ":" + record.levelname] += 1

    error_handler = WorkerErrors()
    logging.getLogger("bot.services.background_sync").addHandler(error_handler)
    async def replay(operation, arguments):
        await asyncio.sleep(.05)  # Controlled source latency, explicitly recorded.
        key = request_key(operation.removesuffix("_fallback"), arguments)
        fixture = fixtures.get(key)
        if fixture is None:
            misses[key] += 1
            raise SourceBackpressure(None, 3600, attempted=False, origin="load_fixture_missing")
        base = operation.removesuffix("_fallback")
        if base in RESULT_TYPES:
            TypeAdapter(RESULT_TYPES[base]).validate_python(fixture.payload.get("value"))
        calls[base] += 1
        now = datetime.now(timezone.utc)
        # Replay observations belong only to this disposable DB. They are not
        # new NBA observations and are recorded as such in the run evidence.
        return SnapshotInput(**fixture.model_dump(exclude={"snapshot_id", "content_sha256"})).model_copy(
            update={"fetched_at": now, "fresh_until": now + timedelta(seconds=60)})

    worker = None
    main_profiler = None
    cpu_profiler = None
    profiler_started = False
    if os.environ.get("NBA_LOAD_PROFILE_MAIN") == "1":
        import cProfile
        main_profiler = cProfile.Profile()
    if os.environ.get("NBA_LOAD_PROFILE_CPU") == "1":
        from tests.load.cpu_profile import CPUProfile
        cpu_profiler = CPUProfile()
    if os.environ.get("NBA_LOAD_PROFILE_WALL") == "1":
        from tests.load.wall_profile import WallProfile
        cpu_profiler = WallProfile()
    stopped = asyncio.Event()
    started = time.monotonic()
    db_initial_jobs = None
    try:
        search = PlayerSearchService()
        from bot.database.native_reads import activate_native_reads
        activate_native_reads(engine)
        await main.on_startup(search)
        async with get_session() as sql:
            rows = (await sql.scalars(select(DataSnapshot).where(DataSnapshot.accepted.is_(True)).order_by(
                DataSnapshot.fetched_at, DataSnapshot.id))).all()
            for row in rows:
                if "::" in row.data_key and row.kind in RESULT_TYPES:
                    fixtures[row.data_key] = snapshot_dto(row)
            # Fixtures own their values. Do not retain every superseded ORM
            # observation for the lifetime of the dispatcher benchmark.
            rows.clear()
            row = None
        # Same composition root as production, with registered source functions
        # replaced at the external dependency boundary only.
        from functools import partial

        from bot.services.nba_api_adapter import NBAApiAdapter
        source = NBAApiAdapter()
        worker = main.configure_stats_provider(source, search)
        worker.handlers = {operation: partial(replay, operation) for operation in worker.handlers}
        dp.callback_query.outer_middleware(ThrottlingMiddleware(max_clicks=3, window_seconds=1.0))
        dp.callback_query.outer_middleware(LiveViewMiddleware())
        db_middleware = DatabaseSessionMiddleware(async_session_maker)
        dp.message.middleware(db_middleware)
        dp.callback_query.middleware(db_middleware)
        from bot.handlers import (
            archive_router,
            common_router,
            compare_router,
            glossary_router,
            player_router,
            scoreboard_router,
            team_router,
        )
        from bot.filters import install_callback_prefix_gates
        install_callback_prefix_gates((compare_router, player_router, team_router,
                                      scoreboard_router, archive_router, glossary_router, common_router))
        for router in (compare_router, player_router, team_router, scoreboard_router, archive_router, glossary_router, common_router):
            dp.include_router(router)
        session.middleware(DataStatusMiddleware())
        worker.start()
        # Continuous external discovery/monitor backups are excluded. Requests
        # still exercise real local refresh routing and the durable worker.
        writer_initial = db_writer.completed_jobs
        db_initial_jobs = job_stats(database)
        clients = set()

        async def request(reader, writer):
            nonlocal profiler_started
            clients.add(asyncio.current_task())
            previous_message = None
            try:
                while line := await reader.readline():
                    command = json.loads(line)
                    kind = command["type"]
                    if kind == "stop":
                        stopped.set()
                        response = {"ok": True}
                    elif kind == "metrics":
                        response = {"writer_running": db_writer.is_running, "writer_queue": db_writer._queue.qsize(),
                                    "writer_completed": db_writer.completed_jobs - writer_initial,
                                    "worker_running": worker._running and all(not task.done() for task in worker._tasks),
                                    "source_replays": dict(calls), "fixture_misses": dict(misses),
                                    "background_warnings": dict(failures), "elapsed": time.monotonic()-started,
                                    "wal_bytes": Path(str(database)+"-wal").stat().st_size if Path(str(database)+"-wal").exists() else 0}
                        response["read_pool_checkedout"] = engine.pool.checkedout()
                        response["read_pool_capacity"] = engine.pool.size() + engine.pool._max_overflow
                        from bot.database.native_reads import native_read_metrics
                        response.update(native_read_metrics(engine))
                        response['read_pool_scope'] = 'async_fallback'
                    else:
                        if cpu_profiler is not None and not cpu_profiler.started:
                            cpu_profiler.start()
                        if main_profiler is not None and not profiler_started:
                            main_profiler.enable()
                            profiler_started = True
                        captured = []
                        token = responses.set(captured)
                        before = time.monotonic()
                        try:
                            action = Action(**command["action"])
                            update = make_update(action, command["user_id"], command["update_id"], bot=main.bot,
                                                 previous_message=previous_message)
                            result = await dp.feed_update(main.bot, update)
                            text = "\n".join(row.get("text", "") for row in captured)
                            alerts = "\n".join(row.get("alert", "") for row in captured)
                            buttons = [value for row in captured for value in row.get("buttons", [])]
                            error = None
                            if result is UNHANDLED:
                                error = "unhandled_update"
                            elif not text and not alerts:
                                error = "no_rendered_response"
                            elif action.expected and action.expected not in buttons and action.expected.casefold() not in text.casefold():
                                error = "semantic_expectation_failed"
                            elif any(term in (text+alerts).casefold() for term in ("произошла ошибка", "непредвиденная ошибка")):
                                error = "handled_application_error"
                            elif any(row.get("application_error") for row in captured):
                                error = "handled_application_error"
                            response = {"ok": error is None, "error": error, "elapsed": time.monotonic()-before,
                                        "throttled": "подожд" in alerts.casefold(),
                                        "data_gap": any(term in (text+alerts).casefold() for term in ("нет данных", "не найдены", "не найден", "недоступн", "не удалось")),
                                        "diagnostic": (text+alerts)[:400] if error else None}
                        except Exception as exc:
                            logging.exception("Offline action failed")
                            response = {"ok": False, "error": type(exc).__name__, "elapsed": time.monotonic()-before}
                        finally:
                            if rendered_transport:
                                for item in captured:
                                    if 'message' in item:
                                        previous_message = item['message']
                            responses.reset(token)
                    response["request_id"] = command.get("request_id")
                    writer.write((json.dumps(response)+"\n").encode())
                    await writer.drain()
            finally:
                clients.discard(asyncio.current_task())
                writer.close()
                await writer.wait_closed()

        # Profiling can delay accept callbacks while the generator ramps 1000
        # persistent IPC clients. These sockets are stand transport, not Telegram.
        server = await asyncio.start_server(request, "127.0.0.1", 0, backlog=2048)
        ready = {"port": server.sockets[0].getsockname()[1], "pid": os.getpid(),
                 "fixture_keys": len(fixtures), "initial_jobs": db_initial_jobs,
                 "source_latency_seconds": .05, "polling": False, "network": "loopback_only",
                 "event_loop": type(asyncio.get_running_loop()).__module__,
                 "rendered_transport": rendered_transport,
                 "configured_native_read_workers": config.native_read_workers}
        (run_dir / "ready.json").write_text(json.dumps(ready, indent=2), encoding="utf-8")
        print("READY", flush=True)
        async with server:
            await stopped.wait()
        server.close()
        await server.wait_closed()
        if clients:
            _, pending = await asyncio.wait(clients, timeout=90)
            for client in pending:
                client.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
    finally:
        if cpu_profiler is not None:
            await cpu_profiler.stop()
        if main_profiler is not None:
            main_profiler.disable()
        if worker is not None:
            await worker.shutdown()
        from bot.database.native_reads import shutdown_native_reads
        await shutdown_native_reads(engine)
        await db_writer.stop(timeout=60)
        await main.bot.session.close()
        if "source" in locals():
            await source.close()
        await asyncio.gather(engine.dispose(), write_engine.dispose())
        (run_dir / "shutdown.json").write_text(json.dumps({
            "writer_stopped": not db_writer.is_running, "writer_queue": db_writer._queue.qsize(),
            "initial_jobs": db_initial_jobs, "final_jobs": job_stats(database),
            "fixture_misses": dict(misses), "source_replays": dict(calls),
            "background_warnings": dict(failures), "quick_check": quick_check(database),
        }, indent=2), encoding="utf-8")
        if main_profiler is not None:
            main_profiler.dump_stats(str(run_dir / "runtime.pstats"))
        if cpu_profiler is not None:
            cpu_profiler.dump(run_dir)


def job_stats(database):
    with closing(sqlite3.connect(database.as_uri()+"?mode=ro", uri=True)) as sql:
        return dict(sql.execute("SELECT state,COUNT(*) FROM sync_jobs GROUP BY state"))


def quick_check(database):
    with closing(sqlite3.connect(database.as_uri()+"?mode=ro", uri=True)) as sql:
        return {"sqlite": [row[0] for row in sql.execute("PRAGMA quick_check")],
                "foreign_key_errors": len(sql.execute("PRAGMA foreign_key_check").fetchall())}


if __name__ == "__main__":
    run = Path(sys.argv[1]).resolve()
    logging.basicConfig(level=logging.WARNING,
                        filename=run / "application.log", encoding="utf-8")
    from bot.config import config
    from bot.runtime_loop import run as run_application
    run_application(serve(run), backend=config.event_loop)
