"""Probe NBA endpoints with the bot's headers/proxy, without database writes."""
import asyncio
import json
import logging
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "nba_bot"))

import requests
from nba_api.stats.endpoints import commonteamroster, playercareerstats
from bot.services.nba_api_adapter import NBAApiAdapter, NBA_HEADERS


async def probe(name, fetch):
    started = time.monotonic()
    result = {"source": name}
    try:
        data = await NBAApiAdapter()._execute_with_resilience(fetch)
        if name.startswith("NBA CDN"):
            result["games"] = len(data.get("scoreboard", {}).get("games", []))
        else:
            sets = data.get("resultSets", [])
            result["rows"] = sum(len(item.get("rowSet", [])) for item in sets)
        result["status"] = "OK"
    except Exception as error:
        cause = error.__cause__ or error
        result["status"] = type(cause).__name__
        response = getattr(cause, "response", None)
        if response is not None:
            result["http_status"] = response.status_code
    result["seconds"] = round(time.monotonic() - started, 1)
    return result


async def main():
    logging.disable(logging.CRITICAL)
    adapter = NBAApiAdapter()

    def cdn():
        response = requests.get(
            "https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json",
            headers={key: value for key, value in NBA_HEADERS.items() if key.lower() != "host"}, timeout=10,
            proxies={"http": adapter._proxy, "https": adapter._proxy} if adapter._proxy else None,
        )
        response.raise_for_status()
        return response.json()

    options = dict(headers=NBA_HEADERS, timeout=10, proxy=adapter._proxy)
    results = await asyncio.gather(
        probe("NBA CDN", cdn),
        probe("NBA Stats career", lambda: playercareerstats.PlayerCareerStats(player_id=74, **options).get_dict()),
        probe("NBA Stats roster", lambda: commonteamroster.CommonTeamRoster(team_id=1610612737, season="2026-27", **options).get_dict()),
    )
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
