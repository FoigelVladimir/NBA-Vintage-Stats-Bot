"""Run one offline dispatcher load test against a disposable SQLite backup.

The generator and the application run in separate processes. No live bot token,
polling, external API, production writes, or deployment changes are involved.
"""
import argparse
import asyncio
import hashlib
import json
import math
import os
import platform
import random
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]


def quantile(values, fraction):
    return sorted(values)[max(0, math.ceil(len(values)*fraction)-1)] if values else None


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def isolated_environment(database, run, *, native_read_workers=0, event_loop='asyncio', rendered_transport=False):
    if type(native_read_workers) is not int or not 0 <= native_read_workers <= 8:
        raise ValueError("Invalid native reader count")
    if event_loop not in ('asyncio', 'uvloop'):
        raise ValueError('Invalid event-loop backend')
    # An allowlist, rather than inherited NBA/Telegram credentials or proxies.
    environment = {key: value for key, value in os.environ.items() if key.upper() in {
        "SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "COMSPEC", "PATHEXT", "LOCALAPPDATA"}}
    environment.update(PYTHONUTF8="1", BOT_TOKEN="123456789:AA_LOAD_PLACEHOLDER_NEVER_POLL",
                       DATABASE_URL="sqlite+aiosqlite:///"+database.as_posix(),
                       BACKUP_DIRECTORY=str(run / "backups"), FINANCE_SOURCE="disabled",
                       NBA_TEST_NO_NETWORK="1", TELEGRAM_PROXY="", NBA_PROXY="", NBA_PROXIES="[]",
                       BOT_NATIVE_READ_WORKERS=str(native_read_workers), BOT_EVENT_LOOP=event_loop,
                       NBA_LOAD_RENDERED_TRANSPORT='1' if rendered_transport else '0')
    return environment


def scoreboard_fixtures(sql):
    """Select publishable heads, preserving an empty latest day as a scenario."""
    rows = sql.execute("""
        WITH ranked AS (
          SELECT s.id, s.payload, s.fetched_at,
            row_number() OVER (PARTITION BY s.data_key ORDER BY s.fetched_at DESC, s.id DESC) AS n
          FROM data_snapshots s
          WHERE s.kind='get_scoreboard' AND s.accepted=1
            AND NOT EXISTS (SELECT 1 FROM source_issues i
              WHERE i.blocks_publication=1 AND i.source=s.source
                AND (i.data_key IS NULL OR i.data_key=s.data_key)))
        SELECT id, payload FROM ranked WHERE n=1 ORDER BY fetched_at DESC, id DESC
    """).fetchall()
    if not rows:
        raise RuntimeError("No accepted, unblocked scoreboard fixtures")
    boards = [(key, json.loads(payload)['value']) for key, payload in rows]
    latest_id, latest = boards[0]
    selected_id, selected = next(((key, board) for key, board in boards if board['games']),
                                 (latest_id, latest))
    return {'board_date': selected['date_str'],
            'game_id': str(selected['games'][0]['game_id']) if selected['games'] else '',
            'empty_board_date': latest['date_str'] if not latest['games'] else None,
            'board_snapshot_id': selected_id, 'latest_board_snapshot_id': latest_id,
            'fixtures_qualified': bool(selected['games'])}


def load_cohort(path, source_sha256, sql):
    body = json.loads(path.read_text(encoding='utf-8'))
    if body.get('source_sha256') != source_sha256:
        raise ValueError('Cohort belongs to a different source database')
    players = body.get('players', [])
    if not 2 <= len(players) <= 512:
        raise ValueError('Cohort must contain 2..512 verified identities')
    seen = set()
    for row in players:
        ident = row.get('player_id')
        if (type(ident) is not int or ident <= 0 or ident in seen
                or not re.fullmatch(r'\d{4}-\d{2}', row.get('season', ''))
                or type(row.get('is_active')) not in (bool, type(None))):
            raise ValueError('Invalid cohort identity, season or activity')
        seen.add(ident)
    count = sql.execute('SELECT count(*) FROM players WHERE id IN (' + ','.join('?' for _ in seen) + ')',
                        tuple(seen)).fetchone()[0]
    if count != len(seen):
        raise ValueError('Cohort identity is absent from the source database')
    return players


def backup(source, destination):
    if destination.exists() or destination.resolve() == source.resolve():
        raise PermissionError("Load backup must be a new, separate file")
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro", uri=True)) as old:
        with closing(sqlite3.connect(destination)) as new:
            old.backup(new)


async def rpc(reader, writer, command):
    writer.write((json.dumps(command)+"\n").encode())
    await writer.drain()
    line = await reader.readline()
    if not line:
        raise ConnectionError("Application IPC closed")
    response = json.loads(line)
    if "request_id" in command and response.get("request_id") != command["request_id"]:
        raise RuntimeError("IPC response does not match the request")
    return response


async def diagnostic_streams(port, count):
    """Connect while the application is idle, before profiling delays accepts."""
    streams = {}
    try:
        for offset in range(0, count, 32):
            batch = await asyncio.gather(*(asyncio.open_connection("127.0.0.1", port)
                for _ in range(min(32, count-offset))), return_exceptions=True)
            failure = None
            for number, result in enumerate(batch, offset):
                if isinstance(result, BaseException):
                    failure = failure or result
                else:
                    streams[number] = result
            if failure is not None:
                raise failure
        return streams
    except BaseException:
        for _, writer in streams.values():
            writer.close()
        await asyncio.gather(*(writer.wait_closed() for _, writer in streams.values()),
                             return_exceptions=True)
        raise


async def generate(args, run, ready):
    # Import only data generation, never the application or its configuration.
    sys.path.insert(0, str(ROOT / "nba_bot"))
    from tests.load.scenarios import flows
    begin = time.monotonic()
    deadline = begin + args.ramp + args.hold
    rows = []
    samples = []
    errors = Counter()
    active = 0
    peak = 0
    peak_inflight = 0
    inflight = 0
    served_users = set()
    process = psutil.Process(ready["pid"])
    generator = psutil.Process()
    process.cpu_percent()
    generator.cpu_percent()
    collecting = True
    update_counter = 0
    action_stream = (run / "actions.jsonl").open("w", encoding="utf-8")
    control_reader, control_writer = await asyncio.open_connection("127.0.0.1", ready["port"])
    preconnected = await diagnostic_streams(ready["port"], args.users) if args.profile_cpu else {}
    begin = time.monotonic()
    deadline = begin + args.ramp + args.hold

    async def sample():
        while collecting:
            tick = time.monotonic()
            metrics = await asyncio.wait_for(rpc(control_reader, control_writer, {"type": "metrics"}), 60)
            samples.append({"elapsed": tick-begin, "active_users": active, "inflight": inflight,
                            "app_rss_mb": process.memory_info().rss/1024**2, "app_cpu_percent": process.cpu_percent(),
                            "generator_rss_mb": generator.memory_info().rss/1024**2,
                            "generator_cpu_percent": generator.cpu_percent(), "metrics": metrics,
                            "free_disk_bytes": shutil.disk_usage(run).free})
            (run / "progress.json").write_text(json.dumps({"elapsed": tick-begin,
                "active_users": active, "inflight": inflight, "actions": len(rows),
                "errors": dict(errors), "latest_sample": samples[-1]}), encoding="utf-8")
            if not metrics["writer_running"] or not metrics["worker_running"]:
                raise RuntimeError("Application background task stopped")
            await asyncio.sleep(2)

    sampler = asyncio.create_task(sample())

    async def user(number):
        nonlocal active, peak, inflight, peak_inflight, update_counter
        rng = random.Random(args.seed+number)
        await asyncio.sleep(max(0, begin+args.ramp*number/args.users-time.monotonic()))
        reader, writer = (preconnected.pop(number) if args.profile_cpu else
                         await asyncio.open_connection("127.0.0.1", ready["port"]))
        active += 1
        peak = max(peak, active)
        try:
            while time.monotonic() < deadline:
                for action in flows(rng, args.board_date, args.game_id, args.empty_board_date,
                                    args.cohort_players):
                    if time.monotonic() >= deadline:
                        break
                    update_counter += 1
                    update_id = update_counter
                    start = time.monotonic()
                    inflight += 1
                    peak_inflight = max(peak_inflight, inflight)
                    try:
                        result = await asyncio.wait_for(rpc(reader, writer, {
                            "type": "action", "request_id": update_id, "action": asdict(action), "user_id": 900000000+number,
                            "update_id": update_id}), 60)
                    except Exception as exc:
                        result = {"ok": False, "error": type(exc).__name__}
                        # A late response must never be attributed to the next
                        # action after a timeout. Use a new stream for the user.
                        writer.close()
                        try:
                            await writer.wait_closed()
                        except OSError:
                            pass
                        reader, writer = await asyncio.open_connection("127.0.0.1", ready["port"])
                    finally:
                        inflight -= 1
                    if not result["ok"]:
                        errors[result.get("error") or "unknown"] += 1
                    if result.get("throttled"):
                        errors["unexpected_throttle"] += 1
                    served_users.add(number)
                    rows.append({"user": number, "group": action.group,
                                 "phase": "hold" if start-begin >= args.ramp else "ramp",
                                 "payload": action.payload, "started": start-begin, "completed": time.monotonic()-begin,
                                 "latency": time.monotonic()-start, **result})
                    action_stream.write(json.dumps(rows[-1])+"\n")
                    action_stream.flush()
                    await asyncio.sleep(rng.uniform(args.think_min, args.think_max))
        finally:
            active -= 1
            writer.close()
            await writer.wait_closed()

    try:
        users = asyncio.gather(*(user(number) for number in range(args.users)))
        done, _ = await asyncio.wait({users, sampler}, return_when=asyncio.FIRST_COMPLETED)
        if sampler in done:
            users.cancel()
            await asyncio.gather(users, return_exceptions=True)
            await sampler  # Preserve the exact failure instead of a green result.
        await users
    finally:
        collecting = False
        sampler.cancel()
        await asyncio.gather(sampler, return_exceptions=True)
        await asyncio.wait_for(rpc(control_reader, control_writer, {"type": "stop"}), 60)
        control_writer.close()
        await control_writer.wait_closed()
        action_stream.close()
        for _, writer in preconnected.values():
            writer.close()
        await asyncio.gather(*(writer.wait_closed() for _, writer in preconnected.values()),
                             return_exceptions=True)
        (run / "samples.json").write_text(json.dumps(samples, indent=2), encoding="utf-8")
    hold = [row for row in rows if row["phase"] == "hold"]
    latency = [row["latency"] for row in hold]
    by_group = defaultdict(list)
    for row in hold:
        by_group[row["group"]].append(row["latency"])
    result = {"peak_active_users": peak, "unique_users_served": len(served_users), "peak_inflight": peak_inflight,
              "total_actions": len(rows), "hold_actions": len(hold), "hold_offered_rps": len(hold)/args.hold,
              "hold_completed_rps": sum(row["completed"] <= args.ramp+args.hold for row in hold)/args.hold,
              "unexpected_errors": dict(errors), "hold_data_gap_responses": sum(row.get("data_gap", False) for row in hold),
              "p50": quantile(latency, .5), "p95": quantile(latency, .95), "p99": quantile(latency, .99),
              "max": max(latency, default=0), "groups": {name: {"count": len(values), "p95": quantile(values, .95),
                      "p99": quantile(values, .99)} for name, values in by_group.items()},
              "app_rss_mb_max": max((sample["app_rss_mb"] for sample in samples), default=0),
              "generator_rss_mb_max": max((sample["generator_rss_mb"] for sample in samples), default=0),
              "writer_queue_max": max((sample["metrics"]["writer_queue"] for sample in samples), default=0),
              "wal_bytes_max": max((sample["metrics"]["wal_bytes"] for sample in samples), default=0),
              "last_metrics": samples[-1]["metrics"] if samples else None}
    result["dispatcher_criteria_met"] = (peak == args.users and len(served_users) == args.users
        and not errors and result["p95"] is not None and result["p95"] <= args.p95 and result["p99"] <= args.p99)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--users", type=int, default=1000)
    parser.add_argument("--ramp", type=float, default=120)
    parser.add_argument("--hold", type=float, default=600)
    parser.add_argument("--think-min", type=float, default=3)
    parser.add_argument("--think-max", type=float, default=7)
    parser.add_argument("--p95", type=float, default=2)
    parser.add_argument("--p99", type=float, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--native-read-workers", type=int, choices=range(9), default=0)
    parser.add_argument('--event-loop', choices=('asyncio', 'uvloop'), default='asyncio')
    parser.add_argument('--cohort', type=Path, help='Source-matched verified player/season manifest')
    parser.add_argument('--rendered-transport', action='store_true',
                        help='Serialize SDK methods and validate callbacks with the previous rendered message')
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument("--profile-runtime", "--profile-main", dest="profile_main", action="store_true",
                        help="Diagnostic runtime cProfile (includes worker threads on Python 3.13); never qualified")
    profiles.add_argument("--profile-cpu", action="store_true",
                          help="Diagnostic Yappi CPU profile with thread tags and greenlet contexts; never qualified")
    profiles.add_argument("--profile-wall", action="store_true",
                          help="Diagnostic read/SQL/loop wall timing without Yappi; never qualified")
    args = parser.parse_args()
    if args.users <= 0 or args.hold <= 0 or args.ramp < 0 or not 0 <= args.think_min <= args.think_max:
        parser.error("Invalid load profile")
    source = args.database.resolve(strict=True)
    if Path(str(source)+"-wal").exists() and Path(str(source)+"-wal").stat().st_size:
        parser.error("Use a closed, consistent snapshot, not an active database")
    staging = ROOT / "nba_bot/data/staging"
    run = staging / "load-tests" / datetime.now(timezone.utc).strftime("run_%Y%m%dT%H%M%S_%f")
    run.mkdir(parents=True, exist_ok=False)
    database = run / "database.sqlite"
    child = None
    runtime = None
    evidence = {"started_utc": datetime.now(timezone.utc).isoformat(), "profile": vars(args).copy(),
                "source_database": str(source), "source_sha256": digest(source),
                "runtime_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                "python": sys.version, "os": platform.platform(), "cpu": platform.processor(),
                "cpu_logical": psutil.cpu_count(), "ram_bytes": psutil.virtual_memory().total,
                "polling": False, "external_network": False,
                "input_validation": "single_validated_mounted_update",
                "diagnostic_profile": args.profile_main or args.profile_cpu or args.profile_wall,
                "diagnostic_transport": "preconnected_loopback" if args.profile_cpu else None,
                "diagnostic_profile_scope": ("cpu_threads_greenlets" if args.profile_cpu else
                                             "read_sql_wall" if args.profile_wall else
                                             "runtime_mixed_threads" if args.profile_main else None),
                "scope": "real dispatcher/read/refresh queue with 50ms snapshot replay; no NBA/Telegram network, continuous daemon or backup scheduling"}
    evidence["profile"]["database"] = str(source)
    evidence['profile']['cohort'] = str(args.cohort) if args.cohort else None
    args.cohort_players = None
    try:
        if shutil.disk_usage(run).free < source.stat().st_size + 5*1024**3:
            raise RuntimeError("Need snapshot size plus 5 GiB free on I:")
        runtime = tempfile.TemporaryDirectory(prefix="load-runtime-", dir=staging)
        tmp = runtime.name
        checkout = Path(tmp) / "project"
        shutil.copytree(ROOT, checkout, ignore=shutil.ignore_patterns(
            ".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", "dist", "build",
            "staging", "backups", "device_transfer", ".env", ".env.*", "*.sqlite*", "*.db*", "*.log", "nba_bot_primary-*.zip"))
        evidence["source_files_sha256"] = {str(path.relative_to(checkout)): digest(path)
            for path in checkout.rglob("*.py")}
        backup(source, database)
        with closing(sqlite3.connect(database)) as sql:
            players = sql.execute("SELECT count(*) FROM players").fetchone()[0]
            seasons = sql.execute("SELECT count(*) FROM season_archives").fetchone()[0]
            fixtures = scoreboard_fixtures(sql)
            args.board_date = fixtures['board_date']
            args.game_id = fixtures['game_id']
            args.empty_board_date = fixtures['empty_board_date']
            if args.cohort:
                args.cohort_players = load_cohort(args.cohort, evidence['source_sha256'], sql)
                evidence['cohort'] = {'file': str(args.cohort), 'sha256': digest(args.cohort),
                    'players': args.cohort_players, 'source_database_sha256': evidence['source_sha256']}
        evidence["initial_database"] = {"players": players, "seasons": seasons, "bytes": database.stat().st_size,
                                       **fixtures}
        with (run / "console.log").open("w", encoding="utf-8") as console:
            environment = isolated_environment(database, run, native_read_workers=args.native_read_workers,
                                               event_loop=args.event_loop, rendered_transport=args.rendered_transport)
            if args.profile_main:
                environment["NBA_LOAD_PROFILE_MAIN"] = "1"
            if args.profile_cpu:
                environment["NBA_LOAD_PROFILE_CPU"] = "1"
            if args.profile_wall:
                environment["NBA_LOAD_PROFILE_WALL"] = "1"
            child = subprocess.Popen([sys.executable, "-X", "faulthandler", "-m", "tests.load.application", str(run)],
                cwd=checkout / "nba_bot", env=environment, stdout=console, stderr=console)
            until = time.monotonic()+600
            while not (run / "ready.json").exists():
                if child.poll() is not None:
                    raise RuntimeError("Application startup failed; inspect isolated console.log")
                if time.monotonic() > until:
                    raise TimeoutError("Application startup exceeded 600 seconds")
                time.sleep(.25)
            ready = json.loads((run / "ready.json").read_text(encoding="utf-8"))
            evidence["ready"] = ready
            print(f"READY: {players} players, {seasons} seasons; {args.users} users, ramp {args.ramp}s, hold {args.hold}s", flush=True)
            evidence["results"] = asyncio.run(generate(args, run, ready))
            child.wait(timeout=600)
            evidence["app_exit_code"] = child.returncode
            evidence["shutdown"] = json.loads((run / "shutdown.json").read_text(encoding="utf-8"))
        evidence["source_unchanged"] = digest(source) == evidence["source_sha256"]
        evidence["background_qualified"] = not evidence["shutdown"]["fixture_misses"] and not evidence["shutdown"]["background_warnings"]
        evidence["passed"] = (fixtures['fixtures_qualified'] and not evidence["diagnostic_profile"] and evidence["results"]["dispatcher_criteria_met"] and evidence["background_qualified"]
                               and evidence["app_exit_code"] == 0 and evidence["source_unchanged"]
                               and evidence["shutdown"]["writer_stopped"] and evidence["shutdown"]["writer_queue"] == 0
                               and evidence["shutdown"]["quick_check"] == {"sqlite": ["ok"], "foreign_key_errors": 0})
    except Exception as exc:
        evidence["failure"] = {"type": type(exc).__name__, "message": str(exc)}
        evidence["passed"] = False
        raise
    finally:
        if child is not None and child.poll() is None and (run / "ready.json").exists():
            # generate's finally already sent stop. Preserve diagnostics from a
            # failed generator rather than immediately killing normal shutdown.
            try:
                child.wait(timeout=240)
            except subprocess.TimeoutExpired:
                pass
        if child is not None and child.poll() is None:
            # Only this child tree, never any existing bot or colleague process.
            process = psutil.Process(child.pid)
            descendants = process.children(recursive=True)
            for descendant in descendants:
                descendant.terminate()
            child.terminate()
            psutil.wait_procs(descendants, timeout=15)
            child.wait(timeout=15)
        if child is not None:
            evidence["app_exit_code"] = child.returncode
        if "source_unchanged" not in evidence:
            evidence["source_unchanged"] = digest(source) == evidence["source_sha256"]
        if "shutdown" not in evidence and database.exists():
            with closing(sqlite3.connect(database.as_uri()+"?mode=ro", uri=True)) as sql:
                evidence["failure_quick_check"] = {
                    "sqlite": [row[0] for row in sql.execute("PRAGMA quick_check")],
                    "foreign_key_errors": len(sql.execute("PRAGMA foreign_key_check").fetchall()),
                }
        if runtime is not None:
            runtime.cleanup()
        if database.resolve().parent != run.resolve() or not run.resolve().is_relative_to(staging.resolve()):
            raise PermissionError("Cleanup target escaped owned staging directory")
        for suffix in ("", "-wal", "-shm"):
            Path(str(database)+suffix).unlink(missing_ok=True)
        evidence["temporary_database_removed"] = not database.exists()
        evidence["finished_utc"] = datetime.now(timezone.utc).isoformat()
        (run / "summary.json").write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Evidence: {run / 'summary.json'}", flush=True)
    print(json.dumps(evidence["results"], indent=2), flush=True)
    return 0 if evidence["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
