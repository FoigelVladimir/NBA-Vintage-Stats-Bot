import json
import sqlite3

import pytest
from pydantic import ValidationError

from bot.schemas.missed_games import ReviewedSeasonParticipation
from scripts.import_player_missed_games import import_missed_games


@pytest.fixture
def regular_review():
    return {
        "player_id": 2544,
        "season": "2024-25",
        "phase": "regular",
        "through": "2025-04-13",
        "complete": True,
        "roster_source": "reviewed membership",
        "schedule_source": "reviewed calendar",
        "participation_source": "reviewed finals",
        "games": [
            {"game_id": "0022400001", "game_date": "2024-10-25", "team_id": 1, "played": True},
            {"game_id": "0022400212", "game_date": "2024-11-25", "team_id": 2, "played": False},
        ],
    }


def test_counts_only_explicit_nonparticipation_in_complete_coverage(regular_review):
    assert ReviewedSeasonParticipation.model_validate(regular_review).missed_games == 1
    regular_review["games"][1]["played"] = None
    assert ReviewedSeasonParticipation.model_validate(regular_review).missed_games is None
    regular_review["games"] = []
    with pytest.raises(ValidationError, match="needs an explicit reason"):
        ReviewedSeasonParticipation.model_validate(regular_review)
    regular_review["no_eligible_games_reason"] = "Verified absence of eligible games"
    assert ReviewedSeasonParticipation.model_validate(regular_review).missed_games == 0


def test_rejects_duplicate_and_misclassified_games(regular_review):
    regular_review["games"].append(regular_review["games"][0])
    with pytest.raises(ValidationError, match="duplicate game"):
        ReviewedSeasonParticipation.model_validate(regular_review)
    regular_review["games"].pop()
    regular_review["games"][0]["game_id"] = "0052400001"
    with pytest.raises(ValidationError, match="does not match season and phase"):
        ReviewedSeasonParticipation.model_validate(regular_review)


def test_import_is_atomic_and_allows_corrected_evidence(tmp_path, regular_review):
    db = tmp_path / "primary.sqlite"
    source = tmp_path / "evidence.json"
    with sqlite3.connect(db) as connection:
        connection.execute("CREATE TABLE players(id INTEGER PRIMARY KEY)")
        connection.execute("INSERT INTO players VALUES (2544)")

    def write_reviews(*reviews):
        source.write_text(json.dumps(reviews), encoding="utf-8")
        return import_missed_games(db, source)

    assert write_reviews(regular_review) == 1
    assert write_reviews(regular_review) == 1
    playoffs = dict(
        regular_review, phase="playoffs", games=[],
        through="2025-06-22", no_eligible_games_reason="Verified nonqualification",
    )
    with pytest.raises(ValueError, match="newer coverage"):
        write_reviews(playoffs, dict(regular_review, through="2025-04-12"))
    with sqlite3.connect(db) as connection:
        assert connection.execute(
            "SELECT phase, missed_games FROM player_season_missed_games"
        ).fetchall() == [("regular", 1)]

    assert write_reviews(playoffs, dict(regular_review, complete=False)) == 2
    with sqlite3.connect(db) as connection:
        assert connection.execute(
            "SELECT phase, missed_games FROM player_season_missed_games ORDER BY phase"
        ).fetchall() == [("playoffs", 0), ("regular", None)]
