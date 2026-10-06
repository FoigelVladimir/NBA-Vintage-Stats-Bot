"""Add a bounded trusted-reading team map to the existing coverage inventory."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys

from sqlalchemy import func, select
from sqlalchemy.dialects import sqlite

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nba_bot"))
from bot.database.models import TeamSeasonAppearance
from bot.database.repositories.season_roster import trusted_participation, participation_exclusions


def update(database, deployed):
    path = ROOT / "docs/coverage_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    inventory = json.loads((ROOT / "nba_bot/bot/analytics/rules/data/all_historical_standings.json").read_text(encoding="utf-8"))
    query = select(TeamSeasonAppearance.season, TeamSeasonAppearance.season_type,
        TeamSeasonAppearance.team_tri, func.count()).where(trusted_participation()).group_by(
        TeamSeasonAppearance.season, TeamSeasonAppearance.season_type, TeamSeasonAppearance.team_tri)
    sql = str(query.compile(dialect=sqlite.dialect(), compile_kwargs={"literal_binds":True}))
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        observed = {}
        trusted_count = 0
        for season, competition, tri, count in db.execute(sql):
            observed.setdefault(season, {}).setdefault(competition, {})[tri] = count
            trusted_count += count
        total = db.execute("SELECT count(*) FROM team_season_appearances").fetchone()[0]
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        storage = {t:db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                   for t in ("data_snapshots","sync_jobs","source_issues") if t in tables}
    seasons = {}
    for season in sorted(set(inventory) | set(observed)):
        expected = sorted({r["abbreviation"] for group in inventory.get(season,{}).values() for r in group})
        regular = observed.get(season,{}).get("Regular Season",{})
        seasons[season] = {"expected_teams_from_local_standings_registry":expected,
            "denominator_verified_independently":False,
            "trusted_participation_by_competition":observed.get(season,{}),
            "missing_regular_teams":sorted(set(expected)-set(regular)),
            "unexpected_regular_teams":sorted(set(regular)-set(expected)),
            "status":"inventory_not_archive_certification"}
    manifest["local_sync_patch"] = {"observed_at":datetime.now(timezone.utc).isoformat(),
        "database":str(database), "deployed":deployed, "physical_appearance_rows":total,
        "trusted_reading_rows":trusted_count, "excluded_original_rows":total-trusted_count,
        "source_conflict_groups":len(participation_exclusions()["exclusions"]),
        "sync_storage_counts":storage, "seasons":seasons,
        "reference_sample":"historical_sample_audit.json", "structure_audit":"archive_structure_audit.json",
        "source_anomaly_baseline":"local_archive_audit.json",
        "limits":["Historic teams use that season's registry; early seasons do not require 30 teams.",
            "Registry denominators are not independently certified for every season.",
            "Source matches and complete response/catalog coverage do not certify all fields."]}
    path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"seasons":len(seasons),"trusted_rows":trusted_count,"excluded_rows":total-trusted_count,"deployed":deployed}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database",type=Path,required=True)
    parser.add_argument("--deployed",action="store_true")
    options = parser.parse_args()
    update(options.database,options.deployed)
