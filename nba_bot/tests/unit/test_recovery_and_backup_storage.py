import sqlite3
import threading
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from bot.domain.publication import observed_fields, rejection_reason
from bot.schemas.sync import SnapshotInput, StoredSnapshot
from scripts.backup_primary import (
    backup,
    compress_backup_file,
    gzip_facts,
    verify_restore,
)


def database(path):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE players(id INTEGER PRIMARY KEY)")
        db.execute("INSERT INTO players VALUES(1)")
        db.execute("CREATE TABLE season_archives(id TEXT)")
        db.execute("INSERT INTO season_archives VALUES('2026-27')")


def test_compressed_wal_backup_reuse_and_missing_week_repair(tmp_path, monkeypatch):
    source = tmp_path / "primary.sqlite"
    database(source)
    with sqlite3.connect(source) as live:
        live.execute("PRAGMA journal_mode=WAL")
        live.execute("INSERT INTO players VALUES(2)")
        live.commit()
        result = backup(source, tmp_path / "backups", compressed=True)
    artifact = Path(result["backup"])
    assert artifact.name.endswith(".sqlite.gz")
    assert verify_restore(artifact, artifact.parent)["players"] == 2
    for weekly in artifact.parent.glob("weekly-*"):
        weekly.unlink()
    connect = sqlite3.connect

    def guarded(path, *args, **kwargs):
        assert "primary.sqlite" not in str(path)
        return connect(path, *args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", guarded)
    reused = backup(source, artifact.parent, compressed=True, reuse_existing=True)
    assert reused["reused"] and reused["restore"]["integrity"] == "ok"
    assert len(list(artifact.parent.glob("weekly-*.sqlite.gz"))) == 1


def test_compressed_retention_preserves_seven_dates_four_weeks(tmp_path):
    source = tmp_path / "primary.sqlite"
    database(source)
    directory = tmp_path / "backups"
    for i in range(35):
        backup(
            source,
            directory,
            datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=i),
            compressed=i % 2 == 0,
        )
    for prefix, count in (("daily", 7), ("weekly", 4)):
        labels = {
            p.name.removesuffix(".gz").removesuffix(".sqlite")
            for p in directory.glob(prefix + "-*")
        }
        assert len(labels) == count
        assert len(list(directory.glob(prefix + "-*"))) == count


@pytest.mark.parametrize("failure", ["cancel", "mismatch", "low_space"])
def test_compression_failure_keeps_original_and_previous_artifact(
    tmp_path, monkeypatch, failure
):
    from scripts import backup_primary as module

    source = tmp_path / "original.sqlite"
    database(source)
    target = tmp_path / "archive.sqlite.gz"
    target.write_bytes(b"previous")
    stop = threading.Event()
    if failure == "cancel":
        stop.set()
    if failure == "mismatch":
        monkeypatch.setattr(
            module,
            "gzip_facts",
            lambda *args: {"uncompressed_bytes": 0, "uncompressed_sha256": "bad"},
        )
    if failure == "low_space":
        monkeypatch.setattr(
            module.shutil, "disk_usage", lambda *args: SimpleNamespace(free=0)
        )
    with pytest.raises((RuntimeError, OSError)):
        compress_backup_file(source, target, stop)
    assert source.exists() and target.read_bytes() == b"previous"
    assert not list(tmp_path.glob("*.partial"))


def test_corrupt_archive_cannot_restore(tmp_path):
    source = tmp_path / "original.sqlite"
    database(source)
    target = tmp_path / "archive.sqlite.gz"
    facts = compress_backup_file(source, target)
    assert facts["uncompressed_bytes"] == source.stat().st_size
    assert gzip_facts(target)["uncompressed_sha256"] == facts["uncompressed_sha256"]
    target.write_bytes(target.read_bytes()[:-5])
    with pytest.raises((EOFError, OSError)):
        verify_restore(target, tmp_path)
    assert not list(tmp_path.glob("nba-restore-*"))


def test_restore_space_uses_uncompressed_size_above_gzip_four_gib_wrap(
    tmp_path, monkeypatch
):
    from scripts import backup_primary as module

    source = tmp_path / "source.sqlite"
    database(source)
    artifact = tmp_path / "source.sqlite.gz"
    compress_backup_file(source, artifact)
    monkeypatch.setattr(
        module, "gzip_facts", lambda *args: {"uncompressed_bytes": 5 * 1024**3}
    )
    monkeypatch.setattr(
        module.shutil, "disk_usage", lambda *args: SimpleNamespace(free=8 * 1024**3)
    )
    with pytest.raises(OSError, match="Insufficient free space"):
        module.verify_restore(artifact, tmp_path)
    assert not list(tmp_path.glob("nba-restore-*"))


@pytest.mark.parametrize(
    "fault",
    [None, "positive_old", "played_old", "missing_evidence", "missing_response"],
)
def test_no_games_assertion_can_replace_only_legacy_zero_placeholders(fault):
    now = datetime.now(timezone.utc)
    old = {
        "gp_total": 0,
        "ast_total": 0.0,
        "ast_per_game": 0.0,
        "no_regular_season_games": True,
        "data_source": "nba_official",
    }
    new = {
        **old,
        "ast_total": None,
        "ast_per_game": None,
        "no_games_evidence": "official_regular_career_gp_zero",
    }
    if fault == "positive_old":
        old["ast_total"] = 1
    if fault == "played_old":
        old.update(gp_total=1, no_regular_season_games=False)
    if fault == "missing_evidence":
        new.pop("no_games_evidence")

    def snapshot(value, at, stored=False):
        args = dict(
            kind="get_career_stats",
            data_key="career:test",
            payload={
                "value": value,
                "responses": []
                if fault == "missing_response"
                else [{"source": "nba_stats", "sha256": "a" * 64}],
            },
            source="nba:upstream",
            source_family="nba",
            source_version="stats-only-v2",
            coverage_status="complete",
            verification_status="source_matched",
            fetched_at=at,
            known_fields=observed_fields(value),
        )
        return (
            StoredSnapshot(**args, snapshot_id=1, content_sha256="b" * 64)
            if stored
            else SnapshotInput(**args)
        )

    reason = rejection_reason(
        snapshot(new, now), snapshot(old, now - timedelta(minutes=1), True)
    )
    expected = (
        "career_games_regression"
        if fault == "played_old"
        else "lost_known_fields"
        if fault
        else None
    )
    assert reason == expected


@pytest.mark.parametrize(
    "fault",
    [
        None,
        "no_confirmation",
        "positive_assists",
        "positive_attempts",
        "positive_points",
        "short_final",
        "removed_instead_of_dnp",
        "changed_name",
        "invalid_old_minutes",
        "disagreeing_confirmation",
    ],
)
@pytest.mark.parametrize("prior_minutes", ["00:00", "00:49"])
def test_explicit_repeated_dnp_correction_keeps_identity_and_sporting_guards(
    fault, prior_minutes
):
    from test_final_roster_correction import correction_pair

    old, confirm, new = correction_pair("0022600999")
    prior = deepcopy(old.payload)
    for player in prior["value"]["away_team"]["all_players"][:-1]:
        player["minutes"] = "02:00"
    extra = prior["value"]["away_team"]["all_players"][-1]
    extra.update(
        minutes="invalid" if fault == "invalid_old_minutes" else prior_minutes,
        pts=1 if fault == "positive_points" else 0,
        stl=0,
        ast=1 if fault == "positive_assists" else 0,
        fga=1 if fault == "positive_attempts" else 0,
        plus_minus=2,
    )
    old = old.model_copy(
        update={"payload": prior, "known_fields": observed_fields(prior["value"])}
    )
    body = deepcopy(new.payload)
    if fault != "removed_instead_of_dnp":
        body["value"]["away_team"]["all_players"].append(
            dict(
                player_id=999,
                player_name="Other" if fault == "changed_name" else "Removed",
                minutes="DNP",
                is_dnp=True,
                pts=0,
                plus_minus=None,
            )
        )
    if fault == "short_final":
        body["value"]["away_team"]["all_players"][0]["minutes"] = "47:00"
    new = new.model_copy(
        update={"payload": body, "known_fields": observed_fields(body["value"])}
    )
    confirm = confirm.model_copy(
        update={"payload": deepcopy(body), "known_fields": new.known_fields}
    )
    if fault == "no_confirmation":
        confirm = None
    elif fault == "disagreeing_confirmation":
        different = deepcopy(body)
        different["value"]["away_team"]["all_players"][-1]["minutes"] = "00:00"
        confirm = confirm.model_copy(update={"payload": different})
    assert rejection_reason(new, old, final_confirmation=confirm) == (
        "lost_known_fields" if fault else None
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("shape", ["resultSet", "resultSets"])
async def test_qualified_leaders_support_both_official_table_envelopes(
    monkeypatch, shape
):
    from bot.services import league_leaders as module

    class Endpoint:
        def __init__(self, **kwargs):
            self.category = kwargs["stat_category_abbreviation"]

        def get_dict(self):
            table = {
                "name": "LeagueLeaders",
                "headers": ["PLAYER_ID", "PLAYER", "GP", self.category],
                "rowSet": [
                    [1, "Player", 2, 0.5 if self.category.endswith("PCT") else 20]
                ],
            }
            return {shape: table if shape == "resultSet" else [table]}

    monkeypatch.setattr(module.leagueleaders, "LeagueLeaders", Endpoint)

    async def execute(callback):
        return callback()

    result = await module.LeagueLeadersService(
        SimpleNamespace(_proxy=None, _execute_with_resilience=execute)
    ).get("2026-27")
    assert set(result.categories) == set(module.CATEGORIES)
    assert all(rows[0].player_id == 1 for rows in result.categories.values())


@pytest.mark.asyncio
async def test_team_metrics_use_dated_identity_when_endpoint_omits_abbreviation(
    monkeypatch,
):
    from bot.services import team_stats_batch as module

    class Endpoint:
        def __init__(self, **kwargs):
            self.measure = kwargs["measure_type_detailed_defense"]

        def get_dict(self):
            headers = ["TEAM_ID", "TEAM_NAME", "GP", "W", "L"] + (
                ["PACE", "OFF_RATING", "DEF_RATING", "NET_RATING"]
                if self.measure == "Advanced"
                else ["PTS"]
            )
            values = [100, 110, 105, 5] if self.measure == "Advanced" else [115]
            return {
                "resultSets": [
                    {
                        "name": "LeagueDashTeamStats",
                        "headers": headers,
                        "rowSet": [
                            [i, "Team", 2, 1, 1, *values]
                            for i in range(1610612737, 1610612767)
                        ],
                    }
                ]
            }

    monkeypatch.setattr(module.leaguedashteamstats, "LeagueDashTeamStats", Endpoint)

    async def execute(callback):
        return callback()

    rows = await module.fetch_team_season_batch(
        SimpleNamespace(_proxy=None, _execute_with_resilience=execute), "2026-27"
    )
    assert len(rows) == 30 and all(row.team_abbreviation for row in rows)
    assert (
        next(row.team_abbreviation for row in rows if row.team_id == 1610612756)
        == "PHX"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "stale,has_rows", [(False, False), (True, False), (True, True)]
)
async def test_leaders_screen_distinguishes_stale_source_from_no_qualified_players(
    stale, has_rows
):
    from datetime import datetime, timezone
    from unittest.mock import AsyncMock

    from bot.handlers.team import cmd_league_leaders
    from bot.schemas.leaders import LeaderEntryDTO, LeagueLeadersDTO

    dto = LeagueLeadersDTO(
        season="2026-27",
        is_stale=stale,
        fetched_at=datetime(2026, 10, 11, tzinfo=timezone.utc),
        categories={
            "PTS": [
                LeaderEntryDTO(player_id=1, name="<Player>", games_played=2, value=20)
            ]
            if has_rows
            else []
        },
    )
    get = AsyncMock(return_value=dto)
    message = SimpleNamespace(answer=AsyncMock())
    await cmd_league_leaders(
        message, services=SimpleNamespace(teams=SimpleNamespace(get_league_leaders=get))
    )
    body = message.answer.call_args.args[0]
    assert ("Список устарел" in body) == stale
    assert ("Пока нет квалифицированных участников" in body) == (
        not stale and not has_rows
    )
    assert ("Актуальный список участников не подтверждён" in body) == (
        stale and not has_rows
    )
    assert "11.10.2026" in body
    if has_rows:
        assert "&lt;Player&gt;" in body and "<Player>" not in body
    get.assert_awaited_once()
