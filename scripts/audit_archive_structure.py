"""Small offline JSON integrity scan; does not repeat the large CSV audit."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SEASON = re.compile(r"^(\d{4})-(\d{2})$")


def walk(value, counter, context=""):
    if isinstance(value, dict):
        period = str(value.get("season") or context)
        if "season" in value and SEASON.fullmatch(period) and (int(period[:4]) + 1) % 100 != int(period[-2:]):
            counter["invalid_season_label"] += 1
        for made, attempted in (("FGM", "FGA"), ("FTM", "FTA"), ("fgm", "fga"), ("ftm", "fta")):
            m, a = value.get(made), value.get(attempted)
            if isinstance(m, (int, float)) and isinstance(a, (int, float)) and not 0 <= m <= a:
                counter["impossible_shooting"] += 1
        if isinstance(value.get("wins"), int) and isinstance(value.get("losses"), int):
            w, loss = value["wins"], value["losses"]
            if min(w, loss) < 0:
                counter["negative_team_results"] += 1
            if w + loss and isinstance(value.get("win_pct"), (int, float)) and abs(value["win_pct"] - w / (w + loss)) > .00051:
                counter["standing_percentage_mismatch"] += 1
        for key, item in value.items():
            if SEASON.fullmatch(str(key)) and (int(str(key)[:4]) + 1) % 100 != int(str(key)[-2:]):
                counter["invalid_season_key"] += 1
            walk(item, counter, str(key) if SEASON.fullmatch(str(key)) else period)
    elif isinstance(value, list):
        for item in value:
            walk(item, counter, context)
    elif isinstance(value, str):
        if "Authentic physical historical NBA database protocol record" in value:
            counter["fabricated_protocol_marker"] += 1
        if "\ufffd" in value:
            counter["replacement_character"] += 1
        if context and re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:[ T].*)?", value):
            try:
                datetime.fromisoformat(value)
            except ValueError:
                counter["invalid_date"] += 1


def main():
    files = {}
    for path in (ROOT / "nba_bot/bot/analytics/rules/data").glob("*.json"):
        raw = path.read_bytes()
        value = json.loads(raw)
        issues = Counter()
        walk(value, issues)
        files[path.name] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                            "anomalies": dict(issues), "verification": "structure_only"}
    path = ROOT / "nba_bot/data/staging/season_player_context.json"
    context = json.loads(path.read_text(encoding="utf-8"))
    errors = Counter()
    for key, roles in context["positions"].items():
        season, competition, tid, pid = key.split("|")
        if not SEASON.fullmatch(season) or competition not in ("Regular Season", "Playoffs", "Preseason"):
            errors["period"] += 1
        if int(tid) <= 0 or int(pid) <= 0 or not roles or not set(roles) <= {"G", "F", "C"}:
            errors["identity_or_position"] += 1
    for key, game in context["last_games"].items():
        datetime.fromisoformat(game["date"])
        if not re.fullmatch(r"\d{10}", game["game_id"]) or game["season_end_membership_confirmed"]:
            errors["last_game_claim"] += 1
    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "mode": "read_only",
        "archive_certified": False, "json_files": files,
        "staged_context": {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "source_sha256": context["source_sha256"], "positions": len(context["positions"]),
            "last_games": len(context["last_games"]), "anomalies": dict(errors)},
        "limits": ["Repeated values alone are not classified as errors.",
            "Legacy protocol provenance producer is not found in current scripts; originals remain quarantined.",
            "CSV player/game conflicts and shooting anomalies are in local_archive_audit.json; the CSV scan is not repeated."]}
    (ROOT / "docs/archive_structure_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"json_files":len(files), "json_anomalies":{k:v["anomalies"] for k,v in files.items() if v["anomalies"]},
                      "context_anomalies": dict(errors)}))


if __name__ == "__main__":
    main()
