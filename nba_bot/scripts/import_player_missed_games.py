"""Import reviewed season participation into an existing SQLite database offline."""

import argparse
from pathlib import Path
import sys

from pydantic import TypeAdapter
from sqlalchemy import URL, create_engine, inspect
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import SQLAlchemyError

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bot.database.models import PlayerSeasonMissedGames
from bot.schemas.missed_games import ReviewedSeasonParticipation

_INPUT = TypeAdapter(list[ReviewedSeasonParticipation])


def import_missed_games(database: Path, evidence: Path) -> int:
    reviews = _INPUT.validate_json(evidence.read_bytes())
    keys = {(review.player_id, review.season, review.phase) for review in reviews}
    if not reviews or len(keys) != len(reviews):
        raise ValueError("expected a nonempty list with one entry per player, season and phase")
    database = database.resolve(strict=True)
    if not database.is_file() or not database.stat().st_size:
        raise ValueError("expected an existing nonempty application database")

    table = PlayerSeasonMissedGames.__table__
    upsert = insert(table)
    upsert = upsert.on_conflict_do_update(
        index_elements=[table.c.player_id, table.c.season, table.c.phase],
        set_={
            "through": upsert.excluded.through,
            "missed_games": upsert.excluded.missed_games,
            "evidence": upsert.excluded.evidence,
        },
        where=upsert.excluded.through >= table.c.through,
    )
    engine = create_engine(URL.create("sqlite", database=str(database)))
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            if not inspect(connection).has_table("players"):
                raise ValueError("application database has no player catalog")
            table.create(connection, checkfirst=True)
            for review in reviews:
                result = connection.execute(upsert, {
                    "player_id": review.player_id,
                    "season": review.season,
                    "phase": review.phase,
                    "through": review.through,
                    "missed_games": review.missed_games,
                    "evidence": review.model_dump(mode="json"),
                })
                if result.rowcount != 1:
                    raise ValueError("import would replace newer coverage")
    finally:
        engine.dispose()
    return len(reviews)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="Existing offline application SQLite database")
    parser.add_argument("evidence", type=Path, help="Reviewed participation JSON")
    options = parser.parse_args()
    try:
        count = import_missed_games(options.database, options.evidence)
    except (OSError, ValueError, SQLAlchemyError) as exc:
        parser.exit(1, f"Import rejected ({type(exc).__name__}). No changes committed.\n")
    print(f"Imported {count} reviewed player-season phases.")


if __name__ == "__main__":
    main()
