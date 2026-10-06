import json
from datetime import datetime
import pytest
from bot.database import season_player_context as ctx
from pathlib import Path


def test_runtime_metadata_path():
    assert ctx.CONTEXT_PATH == Path(ctx.__file__).resolve().parents[2] / "data/season_player_context.json"


@pytest.fixture
def metadata(tmp_path, monkeypatch):
    path = tmp_path / "context.json"
    body = {"source_sha256": ctx.participation_exclusions()["source_sha256"],
        "positions": {"1950-51|Regular Season|1|42": ["C"],
            "1950-51|Regular Season|1610612758|600012": ["C"]},
        "last_games": {"1950-51|Regular Season|42": {"team_tri": "AA", "date": "1951-04-01",
            "season_end_membership_confirmed": False}}}
    path.write_text(json.dumps(body), encoding="utf-8")
    monkeypatch.setattr(ctx, "CONTEXT_PATH", path)
    ctx.context.cache_clear()
    yield path
    ctx.context.cache_clear()


def test_source_position_and_last_game_are_different_claims(metadata):
    assert ctx.position_for(42, 1, "1950-51") == "C"
    assert ctx.position_for(43, 1, "1950-51") is None
    assert ctx.last_game(42, "1950-51")["season_end_membership_confirmed"] is False


def test_disputed_identity_never_gains_a_position(metadata):
    assert ctx.position_for(600012, 1610612758, "1950-51") is None


def test_wrong_source_hash_cannot_be_used(metadata):
    body = json.loads(metadata.read_text())
    body["source_sha256"] = "wrong"
    metadata.write_text(json.dumps(body))
    with pytest.raises(ValueError, match="unrecognized"):
        ctx.position_for(42, 1, "1950-51")
