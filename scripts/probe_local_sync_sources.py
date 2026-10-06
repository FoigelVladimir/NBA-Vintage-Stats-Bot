"""One bounded real-source probe, no polling and no database writes."""
import argparse
import asyncio
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nba_bot"))
from bot.services.nba_api_adapter import NBAApiAdapter, NBA_HEADERS
from bot.services.source_observation import TransportEvidence, transport_evidence


async def probe(include_stats):
    logging.disable(logging.CRITICAL)
    transport = NBAApiAdapter()
    transport.persist_legacy = False
    evidence = TransportEvidence()
    token = transport_evidence.set(evidence)
    result = {"observed_at": datetime.now(timezone.utc).isoformat(), "mode": "no_polling_no_db_writes"}
    try:
        rows = await transport._fetch_cdn_live_scoreboard()
        expected = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        source_date = getattr(transport, "_cdn_board_date", None)
        result["scoreboard"] = {"expected_et_date": expected, "source_date": source_date,
            "available": source_date is not None,
            "date_matches": expected == source_date, "games": len(rows),
            "phases": {gid: row["status_id"] for gid,row in rows.items()}}
        candidate = next((gid for gid,row in rows.items() if row["status_id"] == 2), None)
        if candidate is None:
            candidate = next((gid for gid,row in rows.items() if row["status_id"] == 3), next(iter(rows), None))
        if candidate:
            box = await transport._fetch_cdn_live_box_score(candidate)
            result["box_score"] = {"game_id": candidate, "available": box is not None}
            if box is not None:
                result["box_score"].update({"phase": box.status,
                    "home_players": len(box.home_team.all_players), "away_players": len(box.away_team.all_players),
                    "home_score": box.home_team.total_score, "away_score": box.away_team.total_score})
        if include_stats:
            from nba_api.stats.endpoints import commonteamroster
            try:
                body = await transport._execute_with_resilience(lambda: commonteamroster.CommonTeamRoster(
                    team_id=1610612737, season="2026-27", headers=NBA_HEADERS,
                    timeout=10, proxy=transport._proxy).get_dict())
                result["stats_roster"] = {"status": "ok", "rows": sum(len(s.get("rowSet",[])) for s in body.get("resultSets",[]))}
            except Exception as exc:
                result["stats_roster"] = {"status": type(exc).__name__}
        result["response_evidence"] = evidence.responses
        result["live_to_final_observed"] = False
    finally:
        transport_evidence.reset(token)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-stats", action="store_true")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = asyncio.run(probe(args.include_stats))
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k != "response_evidence"}, ensure_ascii=False))
