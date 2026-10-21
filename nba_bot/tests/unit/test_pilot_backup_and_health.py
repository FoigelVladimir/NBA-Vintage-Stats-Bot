import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from bot.services.process_identity import process_identity
from scripts.backup_primary import backup, verify_restore
from scripts.check_runtime_health import check


def test_backup_sees_wal_and_restores_with_bounded_retention(tmp_path):
    source = tmp_path / "source.sqlite"
    db = sqlite3.connect(source)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE players(id INTEGER PRIMARY KEY)")
    db.execute("CREATE TABLE season_archives(season_id TEXT)")
    db.execute("INSERT INTO players VALUES(42)")
    db.execute("INSERT INTO season_archives VALUES('2024-25')")
    db.commit()
    directory = tmp_path / "copies"
    for number in range(35):
        result = backup(
            source,
            directory,
            datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=number),
        )
    assert len(list(directory.glob("daily-*.sqlite"))) == 7
    assert len(list(directory.glob("weekly-*.sqlite"))) == 4
    assert verify_restore(result["backup"], directory) == dict(
        integrity="ok", foreign_key_errors=0, players=1, seasons=1
    )
    db.close()


def test_health_rejects_stale_heartbeat_and_failed_writer(tmp_path):
    path = tmp_path / "health.json"
    state = dict(
        heartbeat=datetime.now(timezone.utc).isoformat(),
        writer_running=True,
        worker_running=True,
        free_bytes=10 * 1024**3,
    )
    state.update(pid=os.getpid(), process_identity=process_identity(os.getpid()))
    state["polling"] = {"ready": True}
    path.write_text(json.dumps(state))
    assert check(path)[0]
    state["writer_running"] = False
    path.write_text(json.dumps(state))
    assert not check(path)[0]
    state["writer_running"] = True
    state["heartbeat"] = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    path.write_text(json.dumps(state))
    assert not check(path)[0]


def test_process_health_is_distinct_from_refresh_health(tmp_path):
    path = tmp_path / "health.json"
    state = dict(
        heartbeat=datetime.now(timezone.utc).isoformat(),
        writer_running=True,
        worker_running=True,
        free_bytes=10 * 1024**3,
        refresh_health="degraded",
    )
    state.update(pid=os.getpid(), process_identity=process_identity(os.getpid()))
    state["polling"] = {"ready": True}
    path.write_text(json.dumps(state))
    assert check(path)[0]
    assert not check(path, require_refresh=True)[0]


@pytest.fixture(
    params=[
        datetime(2026, 10, 14, 1, tzinfo=timezone.utc),
        datetime(2026, 10, 14, 12, tzinfo=timezone.utc),
    ],
    ids=["utc_day_ahead_of_nba", "same_utc_and_nba_day"],
)
def health_clock(request, monkeypatch):
    from bot.services import operational_monitor

    now = request.param

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz is not None else now.replace(tzinfo=None)

    monkeypatch.setattr(operational_monitor, "datetime", FixedDatetime)
    return now


def test_source_health_rejects_expired_current_board_but_not_old_live_day(
    tmp_path, health_clock
):
    from bot.services.operational_monitor import storage_health

    path = tmp_path / "source.sqlite"
    now = health_clock
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE sync_jobs(state TEXT,last_error TEXT,created_at TEXT)")
        db.execute(
            'CREATE TABLE data_snapshots(id INTEGER PRIMARY KEY,source TEXT,fetched_at TEXT,accepted INTEGER,data_key TEXT,kind TEXT,payload TEXT,fresh_until TEXT,game_status TEXT,source_version TEXT DEFAULT "")'
        )
        payload = {
            "value": {
                "date_str": now.astimezone(ZoneInfo("America/New_York"))
                .date()
                .isoformat(),
                "games": [],
            }
        }
        db.execute(
            "INSERT INTO data_snapshots(id,source,fetched_at,accepted,data_key,kind,payload,fresh_until,game_status) VALUES(1,?,?,?,?,?,?,?,?)",
            (
                "nba",
                (now - timedelta(minutes=5)).isoformat(),
                1,
                "board",
                "get_scoreboard",
                json.dumps(payload),
                (now - timedelta(minutes=4)).isoformat(),
                None,
            ),
        )
    state = storage_health(path)
    assert state["local_data_available"] and state["refresh_health"] == "degraded"
    with sqlite3.connect(path) as db:
        payload["value"]["date_str"] = (now - timedelta(days=4)).date().isoformat()
        payload["value"]["games"] = [{"status": "live"}]
        db.execute(
            "UPDATE data_snapshots SET payload=?,game_status=?",
            (json.dumps(payload), "live"),
        )
    state = storage_health(path)
    assert state["refresh_health"] == "unknown"
    assert state["operations"]["get_scoreboard"]["overdue_live_keys"] == 0


def test_backup_low_space_creates_no_partial(tmp_path, monkeypatch):
    from types import SimpleNamespace

    import pytest

    from scripts import backup_primary as module

    source = tmp_path / "source.sqlite"
    with sqlite3.connect(source) as db:
        db.execute("CREATE TABLE sample(id INTEGER)")
    monkeypatch.setattr(
        module.shutil, "disk_usage", lambda path: SimpleNamespace(free=0)
    )
    with pytest.raises(OSError, match="Insufficient free space"):
        module.backup(source, tmp_path / "copies")
    assert not list((tmp_path / "copies").glob("*.partial*"))


def test_cancelled_backup_removes_own_partial_and_preserves_daily(
    tmp_path, monkeypatch
):
    import threading
    from types import SimpleNamespace

    import pytest

    from scripts import backup_primary as module

    source = tmp_path / "source.sqlite"
    with sqlite3.connect(source) as db:
        db.execute("CREATE TABLE sample(id INTEGER)")
    monkeypatch.setattr(
        module.shutil, "disk_usage", lambda path: SimpleNamespace(free=20 * 1024**3)
    )
    result = module.backup(source, tmp_path / "copies")
    from pathlib import Path

    daily = Path(result["backup"])
    previous = daily.read_bytes()
    stop = threading.Event()
    stop.set()
    with pytest.raises(RuntimeError, match="cancelled"):
        module.backup(source, tmp_path / "copies", stop_event=stop)
    assert daily.read_bytes() == previous
    assert not list((tmp_path / "copies").glob("*.partial*"))


def test_scheduled_backup_reuses_verified_day_after_restart(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from scripts import backup_primary as module

    monkeypatch.setattr(
        module.shutil, "disk_usage", lambda path: SimpleNamespace(free=20 * 1024**3)
    )
    source = tmp_path / "source.sqlite"
    with sqlite3.connect(source) as db:
        db.execute("CREATE TABLE sample(id INTEGER)")
        db.execute("INSERT INTO sample VALUES(1)")
    first = module.backup(source, tmp_path / "copies")
    with sqlite3.connect(source) as db:
        db.execute("INSERT INTO sample VALUES(2)")
    repeated = module.backup(source, tmp_path / "copies", reuse_existing=True)
    assert repeated["reused"] is True
    assert repeated["backup"] == first["backup"]
    with sqlite3.connect(repeated["backup"]) as db:
        assert db.execute("SELECT count(*) FROM sample").fetchone()[0] == 1


def test_expired_final_board_is_not_refresh_failure(tmp_path, health_clock):
    from bot.services.operational_monitor import storage_health

    path = tmp_path / "source.sqlite"
    now = health_clock
    nba_day = now.astimezone(ZoneInfo("America/New_York")).date().isoformat()
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE sync_jobs(state TEXT,last_error TEXT,created_at TEXT)")
        db.execute(
            "CREATE TABLE data_snapshots(id INTEGER PRIMARY KEY,source TEXT,fetched_at TEXT,accepted INTEGER,data_key TEXT,kind TEXT,payload TEXT,fresh_until TEXT,game_status TEXT,source_version TEXT)"
        )
        board = {
            "value": {
                "date_str": nba_day,
                "games": [
                    {
                        "game_id": "1",
                        "status": "live",
                        "home_team_id": 10,
                        "away_team_id": 20,
                    }
                ],
            }
        }
        final = {
            "value": {
                "game_id": "1",
                "game_date": nba_day,
                "status": "final",
                "home_team": {"team_id": 10},
                "away_team": {"team_id": 20},
            }
        }
        for key, kind, payload, phase, version in [
            ("board", "get_scoreboard", board, None, ""),
            ("box", "get_game_box_score", final, "final", "stats-web-v3"),
        ]:
            db.execute(
                "INSERT INTO data_snapshots(source,fetched_at,accepted,data_key,kind,payload,fresh_until,game_status,source_version) VALUES(?,?,1,?,?,?,?,?,?)",
                (
                    "nba",
                    (now - timedelta(hours=2)).isoformat(),
                    key,
                    kind,
                    json.dumps(payload),
                    (now - timedelta(hours=1)).isoformat(),
                    phase,
                    version,
                ),
            )
    state = storage_health(path)
    assert state["refresh_health"] == "ready"
    assert state["operations"]["get_scoreboard"]["overdue_live_keys"] == 0
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE data_snapshots SET accepted=0 WHERE kind='get_game_box_score'"
        )
    assert storage_health(path)["refresh_health"] == "degraded"


def test_future_schedule_ttl_does_not_degrade_current_live_health(tmp_path):
    from bot.services.operational_monitor import storage_health

    path = tmp_path / "future.sqlite"
    now = datetime.now(timezone.utc)
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE sync_jobs(state TEXT,last_error TEXT,created_at TEXT)")
        db.execute(
            "CREATE TABLE data_snapshots(id INTEGER PRIMARY KEY,source TEXT,fetched_at TEXT,accepted INTEGER,data_key TEXT,kind TEXT,payload TEXT,fresh_until TEXT,game_status TEXT,source_version TEXT)"
        )
        payload = {
            "value": {
                "date_str": (now + timedelta(days=2)).date().isoformat(),
                "games": [{"game_id": "future", "status": "scheduled"}],
            }
        }
        db.execute(
            "INSERT INTO data_snapshots VALUES(1,?,?,?,?,?,?,?,?,?)",
            (
                "nba",
                (now - timedelta(hours=2)).isoformat(),
                1,
                "future",
                "get_scoreboard",
                json.dumps(payload),
                (now - timedelta(hours=1)).isoformat(),
                None,
                "",
            ),
        )
    assert storage_health(path)["refresh_health"] == "unknown"
