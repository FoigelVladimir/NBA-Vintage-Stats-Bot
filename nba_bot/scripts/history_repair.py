"""Read-only addressed repair planning over immutable historical source rows."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.database.archive_identity import resolve_archive_player_id
from bot.domain.historical_evidence import historical_number

KEYS = {
    "player_status_evidence": ("player_id",),
    "archive_team_season_identity": ("season", "team_tricode"),
    "archive_team_season_metadata": ("season", "team_id"),
    "team_ratings": ("id",),
    "historical_standings": ("id",),
    "team_season_appearances": ("id",),
    "section_import_issues": ("section", "season", "source_key", "reason"),
    "section_import_coverage": ("section", "season"),
    "archive_roster_coverage": ("season", "team_id"),
    "section_import_evidence": ("target_table", "target_key", "field"),
}


def build_history_plan(database: Path, city_evidence: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Never infer an NBA identity or a championship from regular-season membership."""
    changes: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    stamp = datetime.now(timezone.utc).isoformat()
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        version = db.execute("PRAGMA schema_version").fetchone()[0]
        staged: dict[tuple[str, tuple[Any, ...]], dict[str, Any] | None] = {}
        checked_assets: set[str] = set()

        def add(table: str, after: dict[str, Any] | None, before: dict[str, Any] | None = None, *, group: str | None = None) -> None:
            subject = after if after is not None else before
            assert subject is not None
            key = {k: subject[k] for k in KEYS[table]}
            token = table, tuple(key.values())
            old = db.execute(f'SELECT * FROM "{table}" WHERE ' + ' AND '.join(f'"{k}"=?' for k in key), tuple(key.values())).fetchone()
            original = dict(old) if old else None
            if token in staged:
                if staged[token] != after:
                    raise ValueError("conflicting repair proposals: " + str(token))
                return
            staged[token] = after
            if original != after:
                change = dict(table=table, key=key, before=original, after=after)
                if group is not None:
                    change["group"] = group
                changes.append(change)

        def proof(table: str, key: str, field: str, value: Any, source: dict[str, Any], rule: str) -> None:
            add("section_import_evidence", dict(target_table=table, target_key=key, field=field,
                value_json=json.dumps(value, ensure_ascii=False), source_table=source["source_table"],
                source_rows_json=json.dumps([source["source_row"]]), source_file=source["source_file"],
                source_sha256=source["source_sha256"], rule=rule))

        teams = {(r["season"], r["team_tricode"]): dict(r) for r in db.execute("SELECT * FROM archive_team_season_identity")}
        # Clubs that withdrew during a season still have dated archive entries.
        # Reuse a unique source-qualified franchise, not today's namesake.
        for raw in db.execute("SELECT * FROM bref_team_abbrev WHERE lg IN ('NBA','BAA') AND abbreviation NOT IN ('NA','')"):
            r = dict(raw)
            year = int(r["season"])
            season = f"{year-1}-{year%100:02d}"
            if (season, r["abbreviation"]) in teams:
                continue
            subjects = db.execute("SELECT team_id FROM archive_team_identity WHERE team_name=? AND team_tricode=? UNION SELECT team_id FROM archive_team_season_identity WHERE team_name=? AND team_tricode=?", (r["team"], r["abbreviation"], r["team"], r["abbreviation"])).fetchall()
            ids = {s["team_id"] for s in subjects}
            if len(ids) == 1:
                team_row = dict(season=season, team_id=next(iter(ids)), team_name=r["team"], team_tricode=r["abbreviation"],
                    conference="", source_file=r["source_file"], source_sha256=r["source_sha256"])
                add("archive_team_season_identity", team_row)
                teams[(season, r["abbreviation"])] = team_row
                proof("archive_team_season_identity", season + "|" + r["abbreviation"], "team_id", team_row["team_id"],
                    dict(r, source_table="bref_team_abbrev"), "explicit dated league entry and unique exact source franchise name/tricode; no conference inferred")
        for issue in db.execute("SELECT * FROM section_import_issues WHERE section='team_identity'"):
            if (issue["season"], issue["source_key"]) in teams:
                add("section_import_issues", None, dict(issue))
        cities = city_evidence or []
        for team in teams.values():
            if db.execute("SELECT 1 FROM archive_team_season_metadata WHERE season=? AND team_id=?", (team["season"], team["team_id"])).fetchone():
                continue
            matches = [r for r in cities if r["team_name"] == team["team_name"] and r["first_season"] <= team["season"] <= r["last_season"]]
            if len(matches) != 1:
                unresolved.append(dict(section="city", season=team["season"], team_id=team["team_id"], reason="dated_city_evidence_missing_or_ambiguous"))
                continue
            source = matches[0]
            artifact = Path(source["artifact_path"])
            if str(artifact) not in checked_assets:
                with artifact.open("rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != source["sha256"]:
                        raise ValueError("city artifact hash changed")
                checked_assets.add(str(artifact))
            add("archive_team_season_metadata", dict(season=team["season"], team_id=team["team_id"], team_name=team["team_name"],
                city=source["city"], source_file=str(artifact), source_sha256=source["sha256"], source_row=source["source_row"], rule=source["rule"]))

        summaries = {(int(r["season"]), r["abbreviation"]): dict(r) for r in db.execute("SELECT * FROM bref_team_summaries WHERE lg IN ('NBA','BAA') AND abbreviation NOT IN ('NA','')")}
        own = {(int(r["season"]), r["abbreviation"]): dict(r) for r in db.execute("SELECT * FROM bref_team_stats_per_game WHERE lg IN ('NBA','BAA')")}
        opp = {(int(r["season"]), r["abbreviation"]): dict(r) for r in db.execute("SELECT * FROM bref_opponent_stats_per_game WHERE lg IN ('NBA','BAA')")}
        rating_id = db.execute("SELECT coalesce(max(id),0) FROM team_ratings").fetchone()[0]
        ratings_missing = 0
        rating_counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for (season, code), team in teams.items():
            year = int(season[:4]) + 1
            origin = summaries.get((year, code))
            if origin is None or origin["team"] != team["team_name"]:
                unresolved.append(dict(section="team_ratings", season=season, team_id=team["team_id"], reason="exact_source_summary_missing"))
                continue
            metrics = {k: historical_number(origin[v]) for k, v in (("pace", "pace"), ("ortg", "o_rtg"), ("drtg", "d_rtg"), ("net_rating", "n_rtg"))}
            pg, opposing = own.get((year, code)), opp.get((year, code))
            # Exact season and published club identity required for both datasets.
            pg = pg if pg and pg["team"] == team["team_name"] else None
            opposing = opposing if opposing and opposing["team"] == team["team_name"] else None
            metrics["pts_per_game"] = historical_number(pg["pts_per_game"]) if pg else None
            metrics["opp_pts_per_game"] = historical_number(opposing["opp_pts_per_game"]) if opposing else None
            rating_counts[season][0] += 1
            rating_counts[season][1] += int(all(v is not None for v in metrics.values()))
            old_issue = db.execute("SELECT * FROM section_import_issues WHERE section='team_ratings' AND season=? AND source_key=? AND reason='identity_or_required_metric_missing'", (season, code)).fetchone()
            if old_issue:
                add("section_import_issues", None, dict(old_issue))
            if any(v is None for v in metrics.values()):
                add("section_import_issues", dict(section="team_ratings", season=season, source_key=code, reason="published_rating_metrics_missing"))
            current = db.execute("SELECT * FROM team_ratings WHERE season=? AND team_id=?", (season, team["team_id"])).fetchone()
            if current is None:
                ratings_missing += 1
                if any(v is not None for v in metrics.values()):
                    rating_id += 1
                    after = dict(id=rating_id, season=season, team_id=team["team_id"], team_name=team["team_name"], team_abbreviation=code,
                        **metrics, pace_rank=None, ortg_rank=None, drtg_rank=None, is_preseason_empty=0, updated_at=stamp)
                    add("team_ratings", after)
                    source = dict(origin, source_table="bref_team_summaries")
                    for field, value in metrics.items():
                        if value is not None:
                            metric_source = pg if field == "pts_per_game" else opposing
                            src = dict(metric_source or {}, source_table="bref_team_stats_per_game" if field == "pts_per_game" else "bref_opponent_stats_per_game") if field.endswith("pts_per_game") else source
                            proof("team_ratings", season + "|" + str(team["team_id"]), field, value, src, "exact dated published field; null metrics and unknown rank retained")
            if any(metrics[k] is None for k in ("pace", "ortg", "drtg")):
                unresolved.append(dict(section="rating_metrics", season=season, team_id=team["team_id"], reason="source_does_not_publish_possession_ratings"))
            standing = db.execute("SELECT * FROM historical_standings WHERE season=? AND team_id=?", (season, team["team_id"])).fetchone()
            if standing:
                after = dict(standing)
                for field, point_source, srcfield, table in (("points_pg", pg, "pts_per_game", "bref_team_stats_per_game"), ("opp_points_pg", opposing, "opp_pts_per_game", "bref_opponent_stats_per_game")):
                    value = historical_number(point_source[srcfield]) if point_source else None
                    if after[field] is None and value is not None:
                        after[field] = value
                        proof("historical_standings", season + "|" + str(team["team_id"]), field, value, dict(point_source or {}, source_table=table), "published season per-game value; no partial game-log calculation")
                add("historical_standings", after)

        for season, (expected, complete) in rating_counts.items():
            add("section_import_coverage", dict(section="team_ratings", season=season, source_rows=expected, imported_rows=complete,
                unresolved_rows=expected-complete, status="source_complete" if expected == complete else "partial"))

        appearance_id = db.execute("SELECT coalesce(max(id),0) FROM team_season_appearances").fetchone()[0]
        counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        roster_ids: dict[tuple[str, int], set[int]] = defaultdict(set)
        roster_counts: dict[tuple[str, int], list[int]] = defaultdict(lambda: [0, 0])
        roster_origins: dict[tuple[str, int], dict[str, Any]] = {}
        identities: dict[str, int] = {}
        identity_errors: dict[str, str] = {}
        for raw in db.execute("SELECT * FROM candidate_player_season_stats WHERE league IN ('NBA','BAA') AND games>0 AND team_code!='TOT' AND team_code NOT GLOB '[0-9]*TM'"):
            r = dict(raw)
            year = int(r["season_end_year"])
            season = f"{year-1}-{year%100:02d}"
            counts[season][0] += 1
            appearance_team = teams.get((season, r["team_code"]))
            reason = None
            if appearance_team is None:
                reason = "dated_team_identity_missing"
            else:
                roster_counts[(season, appearance_team["team_id"])][0] += 1
                subject = r["bref_player_id"]
                if subject not in identities and subject not in identity_errors:
                    try:
                        identities[subject] = resolve_archive_player_id(db, subject)
                    except ValueError as exc:
                        identity_errors[subject] = str(exc)
                reason = identity_errors.get(subject)
                if reason is None:
                    pid = identities[subject]
                    key = season, appearance_team["team_id"]
                    roster_ids[key].add(pid)
                    roster_origins[key] = r
                    existing = db.execute("SELECT * FROM team_season_appearances WHERE season=? AND team_id=? AND season_type='Regular Season' AND player_id=?", (season, appearance_team["team_id"], pid)).fetchone()
                    if existing is None:
                        # Older imports kept name candidates as positive IDs. Use
                        # the archived source subject without touching NBA rows.
                        legacy = db.execute("SELECT * FROM team_season_appearances WHERE season=? AND team_id=? AND season_type='Regular Season' AND source='bref_v56' AND player_name=?", (season, appearance_team["team_id"], r["player_name"])).fetchall()
                        had_legacy = bool(legacy)
                        if len(legacy) > 1:
                            legacy = [old for old in legacy if all(old[field] == r[column] for field, column in
                                (("games_played", "games"), ("points", "points"), ("fgm", "field_goals"), ("fga", "field_goal_attempts"), ("ftm", "free_throws"), ("fta", "free_throw_attempts")))]
                        if len(legacy) == 1:
                            row = dict(legacy[0])
                            if any(row[field] != r[column] for field, column in
                                   (("games_played", "games"), ("points", "points"), ("fgm", "field_goals"), ("fga", "field_goal_attempts"))):
                                reason = "existing_source_counts_conflict"
                            else:
                                row["player_id"] = pid
                                add("team_season_appearances", row)
                                existing = row
                        elif not legacy and not had_legacy:
                            appearance_id += 1
                            row = dict(id=appearance_id, season=season, season_type="Regular Season", team_id=appearance_team["team_id"], team_name=appearance_team["team_name"], team_tri=r["team_code"],
                                player_id=pid, player_name=r["player_name"], games_played=int(r["games"]), points=r["points"], fgm=r["field_goals"], fga=r["field_goal_attempts"], ftm=r["free_throws"], fta=r["free_throw_attempts"],
                                source="bref_v56", source_version="addressed_history_v2", fetched_at=stamp, coverage_status="partial")
                            add("team_season_appearances", row)
                            existing = row
                        else:
                            reason = "multiple_or_conflicting_existing_source_subjects"
                    if existing is not None:
                        subject_key = f"{season}|Regular Season|{appearance_team['team_id']}|{pid}"
                        # Previous imports can already contain the archive subject
                        # beside an obsolete positive name candidate. Remove only
                        # identical rows from this source, never an NBA source row
                        # or another namesake with different dated statistics.
                        duplicates = db.execute("SELECT * FROM team_season_appearances WHERE season=? AND team_id=? AND season_type='Regular Season' AND source='bref_v56' AND player_name=? AND player_id!=?", (season, appearance_team['team_id'], r['player_name'], pid)).fetchall()
                        removed = []
                        for old in duplicates:
                            if old['id'] == existing['id']:
                                continue
                            if all(old[field] == r[column] for field, column in
                                   (("games_played", "games"), ("points", "points"), ("fgm", "field_goals"), ("fga", "field_goal_attempts"), ("ftm", "free_throws"), ("fta", "free_throw_attempts"))):
                                add("team_season_appearances", None, dict(old), group="team_season_appearances/" + subject_key)
                                removed.append(old['id'])
                        if removed:
                            proof("team_season_appearances", subject_key, "removed_duplicate_row_ids", removed, r,
                                  "same source, dated team, name and six exact totals; canonical source identity retained; NBA source records untouched")
                        counts[season][1] += 1
                        roster_counts[key][1] += 1
                        old_issue = db.execute("SELECT * FROM section_import_issues WHERE section='appearances' AND season=? AND source_key=? AND reason='unresolved_player_or_team_identity'", (season, r["bref_player_id"] + "/" + r["team_code"])).fetchone()
                        if old_issue:
                            add("section_import_issues", None, dict(old_issue))
                        if isinstance(existing, dict):
                            proof("team_season_appearances", f"{season}|Regular Season|{appearance_team['team_id']}|{pid}", "player_id", pid, r,
                                "explicit archive subject; independently proved NBA link or stable archive ID; regular season only")
            if reason:
                unresolved.append(dict(section="appearance", season=season, source_key=r["bref_player_id"] + "/" + r["team_code"], reason=reason))
        for season, (expected, accepted) in counts.items():
            add("section_import_coverage", dict(section="appearances", season=season, source_rows=expected, imported_rows=accepted, unresolved_rows=expected-accepted,
                status="source_complete" if expected == accepted else "partial"))
        for (season, tid), ids in roster_ids.items():
            r = roster_origins[(season, tid)]
            # Only source-relative completeness, never a full roster certificate.
            expected, accepted = roster_counts[(season, tid)]
            old = db.execute("SELECT * FROM archive_roster_coverage WHERE season=? AND team_id=?", (season, tid)).fetchone()
            if old and old["source_rows"] == expected and old["imported_rows"] == accepted:
                continue
            add("archive_roster_coverage", dict(season=season, team_id=tid, source_rows=expected, imported_rows=accepted, source_file=r["source_file"], source_sha256=r["source_sha256"], checked_at=stamp))
        for raw in db.execute("SELECT * FROM section_import_issues WHERE section='player_catalogue'"):
            if db.execute("SELECT 1 FROM players WHERE id=?", (raw["source_key"],)).fetchone():
                add("section_import_issues", None, dict(raw))
    return dict(database=str(database.resolve()), schema_version=version, created_at=stamp, changes=changes, unresolved=unresolved,
                source_appearance_counts=dict(counts), missing_rating_rows_before=ratings_missing)
