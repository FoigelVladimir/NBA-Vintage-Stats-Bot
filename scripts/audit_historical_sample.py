"""Bounded reproducible external-document comparison; no network or DB writes."""
import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nba_bot"))


def audit(database):
    reference = ROOT / "docs/historical_reference_facts.json"
    facts = json.loads(reference.read_text(encoding="utf-8"))
    if len(facts["sets"]) > 21:
        raise ValueError("bounded audit selection exceeded")
    standings = json.loads((ROOT / "nba_bot/bot/analytics/rules/data/all_historical_standings.json").read_text(encoding="utf-8"))
    results = []
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for item in facts["sets"]:
            result = {"key": item["key"], "source": item.get("url"), "rule": "exact value; names case-insensitive",
                      "status": "insufficient_data", "fields": [], "reason": item.get("reason")}
            actual = None
            if item["kind"] == "season":
                row = db.execute("SELECT * FROM season_archives WHERE season_id=?", (item["season"],)).fetchone()
                actual = dict(row) if row else None
            elif item["kind"] == "standing":
                actual = next((r for group in standings.get(item["season"], {}).values()
                               for r in group if r["abbreviation"] == item["team"]), None)
            elif item["kind"] == "participation":
                row = db.execute("SELECT * FROM team_season_appearances WHERE season=? AND season_type='Regular Season' AND player_id=? AND team_id=?",
                                 (item["season"], item["player_id"], item["team_id"])).fetchone()
                actual = dict(row) if row else None
            if actual:
                for field, expected in item["values"].items():
                    value = actual.get(field)
                    equal = str(value).casefold() == str(expected).casefold()
                    result["fields"].append({"field": field, "bot": value, "reference": expected,
                                             "status": "source_matched" if equal else "discrepancy"})
                result["status"] = "source_matched" if all(r["status"] == "source_matched" for r in result["fields"]) else "discrepancy"
                result["verification_scope"] = "Comparison against separately inspected primary publication. Independence of all upstream source lineages is not established."
                if item["kind"] == "season":
                    from bot.handlers.archive import format_season_card_text
                    from bot.analytics.rules.awards_history import get_season_awards
                    screen = format_season_card_text(item["season"], actual["champion_name"], actual["runner_up_name"], actual["finals_score"],
                        season_mvp=actual["season_mvp"], finals_mvp=actual["finals_mvp"], awards=get_season_awards(item["season"]))
                    result["screen_values_present"] = all(str(v).casefold() in screen.casefold() for v in item["values"].values())
                    if not result["screen_values_present"]:
                        result["status"] = "discrepancy"
            results.append(result)
    return {"generated_at": datetime.now(timezone.utc).isoformat(), "database": str(database),
            "reference_sha256": hashlib.sha256(reference.read_bytes()).hexdigest(),
            "archive_certified": False, "status_counts": dict(Counter(r["status"] for r in results)), "results": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.database)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result["status_counts"]))
