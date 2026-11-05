"""Read official V3 JSON without the SDK's eager, nullable table conversion."""
from collections.abc import Mapping
from typing import Any

from nba_api.stats.library.http import NBAStatsHTTP


class BoxScoreResponseError(ValueError):
    """The source did not provide a usable V3 game object."""


class IncompleteBoxScoreError(BoxScoreResponseError):
    """A started game has no observed player statistics on either side."""


class BoxScoreReferencePendingError(BoxScoreResponseError):
    """A current scoreboard observation is needed before publishing this box."""


class RawBoxScoreClient:
    endpoint = "boxscoretraditionalv3"

    def fetch(self, game_id: str, *, headers: Mapping[str, str],
              proxy: str | None = None, timeout: float = 10) -> dict[str, Any]:
        response = NBAStatsHTTP().send_api_request(
            endpoint=self.endpoint,
            parameters={"GameID": game_id, "StartPeriod": 0, "EndPeriod": 0,
                        "StartRange": 0, "EndRange": 0, "RangeType": 0},
            headers=dict(headers), proxy=proxy, timeout=timeout,
        )
        body = response.get_dict()
        if not isinstance(body, dict):
            raise BoxScoreResponseError("V3 root must be an object")
        return body

    @staticmethod
    def game(body: dict[str, Any], game_id: str) -> dict[str, Any]:
        game = body.get("boxScoreTraditional")
        if not isinstance(game, dict):
            raise BoxScoreResponseError("V3 game object is missing")
        if str(game.get("gameId")) != game_id:
            raise BoxScoreResponseError("V3 game identity mismatch")
        for side in ("homeTeam", "awayTeam"):
            team = game.get(side)
            if not isinstance(team, dict) or not team.get("teamId"):
                raise BoxScoreResponseError("V3 team identity is missing")
            players = team.get("players")
            if not isinstance(players, list) or not players:
                raise BoxScoreResponseError("V3 players are unavailable")
            for player in players:
                if not isinstance(player, dict):
                    raise BoxScoreResponseError("V3 player must be an object")
                stats = player.get("statistics")
                if stats is not None and not isinstance(stats, dict):
                    raise BoxScoreResponseError("V3 statistics must be an object")
                if not stats and not (player.get("notPlayingReason") or
                                      str(player.get("played")) == "0"):
                    raise BoxScoreResponseError("V3 player statistics are unavailable")
                if not (player.get("notPlayingReason") or str(player.get("played")) == "0"):
                    required = ("minutes", "points", "reboundsTotal", "assists")
                    if any(stats.get(field) is None for field in required):
                        raise BoxScoreResponseError("V3 player statistics are incomplete")
        return game
