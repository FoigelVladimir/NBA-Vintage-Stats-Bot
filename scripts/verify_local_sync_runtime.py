"""Save a read-only deployment observation, without polling or source requests."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--polling-pid", type=int, action="append", required=True)
    args = parser.parse_args()
    records = []
    database = ROOT / "nba_bot/nba_bot.db"
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        for identity, raw in db.execute("SELECT id,payload FROM data_snapshots WHERE kind=? AND accepted=1 "
            "AND id IN (SELECT max(id) FROM data_snapshots WHERE accepted=1 GROUP BY data_key)", ("get_game_box_score",)):
            payload = json.loads(raw)
            box = payload["value"]
            records.append({"snapshot_id":identity, "game_id":box["game_id"], "status":box["status"],
                "date":box["game_date"], "phase_reference":payload.get("phase_reference"),
                "home_players":len(box["home_team"]["starters"]) + len(box["home_team"]["bench"]),
                "away_players":len(box["away_team"]["starters"]) + len(box["away_team"]["bench"])})
        integrity = db.execute("PRAGMA quick_check").fetchone()[0]
        jobs = db.execute("SELECT operation,state,last_error,count(*) FROM sync_jobs GROUP BY operation,state,last_error").fetchall()
    result = {"observed_at":datetime.now(timezone.utc).isoformat(), "quick_check":integrity,
        "real_protocols":records, "jobs":jobs, "polling_chain":args.polling_pid,
        "live_to_final_observed":False, "telegram_clicks_observed":False}
    (ROOT / "docs/local_sync_runtime_verification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"quick_check":integrity,"real_protocols":len(records),
        "final_protocols":sum(row["status"] == "final" for row in records)}))


if __name__ == "__main__":
    main()
