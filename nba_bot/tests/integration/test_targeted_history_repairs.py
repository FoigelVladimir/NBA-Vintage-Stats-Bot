"""Addressed repairs commit atomically and preserve changed user rows."""
import importlib.util
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

import pytest
from sqlalchemy.ext.asyncio import create_async_engine
from bot.database.base import Base
from bot.database.models import TeamSeasonAppearance


def module():
    path = Path(__file__).resolve().parents[3] / "scripts/apply_targeted_history_repairs.py"
    spec = importlib.util.spec_from_file_location("targeted_repairs", path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


async def prepare(path, *, changed=False):
    engine = create_async_engine("sqlite+aiosqlite:///" + path.as_posix())
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        for repair in module().REPAIRS:
            await conn.execute(TeamSeasonAppearance.__table__.insert().values(
                season="1950-51", season_type="Regular Season", team_id=repair["team_id"],
                team_name="Reference team", team_tri="MNL" if repair["player_id"] == 600012 else "ROC",
                player_id=repair["player_id"], player_name=repair["player_name"],
                games_played=repair["expected_gp"],
                points=99 if changed and repair["player_id"] == 77590 else repair["expected_points"],
                source="kaggle:eoinamoore/PlayerStatistics.csv", source_version="515",
                fetched_at=datetime.now(timezone.utc), coverage_status="partial"))
    await engine.dispose()


@pytest.mark.asyncio
async def test_repair_commit_evidence_idempotence_and_backup(tmp_path):
    path = tmp_path / "copy.sqlite"
    await prepare(path)
    repairs = module()
    saved = repairs.backup(path, tmp_path / "backups")
    assert len(await repairs.apply(path)) == 2
    assert await repairs.apply(path) == []
    with sqlite3.connect(path) as db:
        assert db.execute("select games_played,points,fgm,fga from team_season_appearances where player_id=600012").fetchone() == (68,None,678,1584)
        assert db.execute("select games_played,points,fgm,fga from team_season_appearances where player_id=77590").fetchone() == (10,43,17,62)
        assert db.execute("select count(*) from source_issues").fetchone()[0] == 2
        assert db.execute("pragma quick_check").fetchone()[0] == "ok"
    with sqlite3.connect(saved) as db:
        assert db.execute("select games_played from team_season_appearances where player_id=600012").fetchone()[0] == 49


@pytest.mark.asyncio
async def test_second_conflict_rolls_back_first_repair(tmp_path):
    path = tmp_path / "changed.sqlite"
    await prepare(path, changed=True)
    with pytest.raises(ValueError, match="precondition differs"):
        await module().apply(path)
    with sqlite3.connect(path) as db:
        assert db.execute("select games_played from team_season_appearances where player_id=600012").fetchone()[0] == 49
        assert db.execute("select points from team_season_appearances where player_id=77590").fetchone()[0] == 99
        assert db.execute("select count(*) from source_issues").fetchone()[0] == 0
