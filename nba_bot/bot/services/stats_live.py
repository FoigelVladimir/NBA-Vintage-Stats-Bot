"""Stats-only live transport. HTTP errors are checked before JSON conversion."""
from collections.abc import Mapping
from datetime import datetime
import logging
import time

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter
import requests
from urllib.parse import urlsplit

from bot.schemas.scoreboard import GameScoreEntryDTO, GameStatus, ScoreboardDTO

logger = logging.getLogger(__name__)
JSON_OBJECT = TypeAdapter(dict[str, JsonValue])


class CheckedStatsSession(requests.Session):
    """The SDK normally hides HTTP failures behind a JSON error; preserve the status."""
    def send(self, request: requests.PreparedRequest, **kwargs: object) -> requests.Response:
        started = time.monotonic()
        response = super().send(request, **kwargs)
        endpoint = urlsplit(request.url or "").path.rsplit("/", 1)[-1]
        logger.info("[STATS HTTP] endpoint=%s http=%s duration_ms=%d", endpoint,
            response.status_code, (time.monotonic()-started)*1000)
        response.raise_for_status()
        return response


def install_checked_stats_session() -> None:
    from nba_api.stats.library.http import NBAStatsHTTP
    if not isinstance(NBAStatsHTTP.get_session(), CheckedStatsSession):
        session = CheckedStatsSession()
        session.trust_env = False
        NBAStatsHTTP.set_session(session)


class StatsLiveClient:
    def fetch(self, endpoint: str, parameters: Mapping[str, str | int], *,
              headers: Mapping[str, str], proxy: str | None = None) -> dict[str, JsonValue]:
        if endpoint not in ("scoreboardv3", "boxscoretraditionalv3"):
            raise ValueError("unsupported live endpoint")
        started = time.monotonic()
        try:
            with requests.Session() as session:
                session.trust_env = False
                response = session.get("https://stats.nba.com/stats/" + endpoint,
                    params=dict(parameters), headers=dict(headers), timeout=(5, 10),
                    proxies={"http": proxy, "https": proxy} if proxy else None)
                logger.info("[STATS HTTP] endpoint=%s http=%s duration_ms=%d response_date=%s",
                    endpoint, response.status_code, (time.monotonic()-started)*1000,
                    response.headers.get("Date", "unknown"))
                response.raise_for_status()
                body = JSON_OBJECT.validate_python(response.json())
                from bot.services.source_observation import observe_response
                observe_response("nba_stats:" + endpoint, body)
                return body
        except Exception as exc:
            logger.warning("[STATS HTTP] endpoint=%s error=%s duration_ms=%d",
                endpoint, type(exc).__name__, (time.monotonic()-started)*1000)
            raise


class StatsTeam(BaseModel):
    model_config = ConfigDict(frozen=True)
    teamId: int = Field(gt=0)
    teamCity: str = ""
    teamName: str
    teamTricode: str
    score: int | None = Field(default=None, ge=0)
    periods: list[dict[str, JsonValue]] = Field(default_factory=list)


class StatsGame(BaseModel):
    model_config = ConfigDict(frozen=True)
    gameId: str = Field(pattern=r"^\d{10}$")
    gameStatus: int = Field(ge=1, le=3)
    gameStatusText: str = ""
    gameClock: str = ""
    period: int = Field(default=0, ge=0)
    gameTimeUTC: datetime | None = None
    homeTeam: StatsTeam
    awayTeam: StatsTeam


class StatsBoard(BaseModel):
    model_config = ConfigDict(frozen=True)
    gameDate: str
    games: list[StatsGame]


def parse_stats_board(body: dict[str, JsonValue], requested_date: str) -> ScoreboardDTO:
    from bot.services.nba_response_parsers import format_game_clock, _parse_cdn_periods
    board = StatsBoard.model_validate(body.get("scoreboard"))
    if board.gameDate[:10] != requested_date:
        raise ValueError("scoreboard date mismatch")
    games: list[GameScoreEntryDTO] = []
    for game in board.games:
        if game.homeTeam.teamId == game.awayTeam.teamId:
            raise ValueError("duplicate scoreboard teams")
        status = {1: GameStatus.SCHEDULED, 2: GameStatus.LIVE, 3: GameStatus.FINAL}[game.gameStatus]
        hp, ho = _parse_cdn_periods(game.homeTeam.periods)
        ap, ao = _parse_cdn_periods(game.awayTeam.periods)
        games.append(GameScoreEntryDTO(game_id=game.gameId, status=status,
            home_team_id=game.homeTeam.teamId, away_team_id=game.awayTeam.teamId,
            home_team_name=f"{game.homeTeam.teamCity} {game.homeTeam.teamName}".strip(),
            away_team_name=f"{game.awayTeam.teamCity} {game.awayTeam.teamName}".strip(),
            home_team_tri=game.homeTeam.teamTricode, away_team_tri=game.awayTeam.teamTricode,
            home_score=game.homeTeam.score if status != GameStatus.SCHEDULED else None,
            away_score=game.awayTeam.score if status != GameStatus.SCHEDULED else None,
            start_time_utc=game.gameTimeUTC,
            game_clock=(None if status == GameStatus.SCHEDULED else format_game_clock(game.gameClock, game.period,
                game.gameStatusText, game.gameStatus)),
            home_periods=hp, away_periods=ap, home_ot=ho, away_ot=ao))
    if len({game.game_id for game in games}) != len(games):
        raise ValueError("duplicate scoreboard games")
    return ScoreboardDTO(date_str=requested_date, games=games)
