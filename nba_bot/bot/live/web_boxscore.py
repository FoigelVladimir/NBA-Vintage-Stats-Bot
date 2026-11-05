"""Official NBA.com game-page source for all Box Score phases."""
from datetime import datetime
from html.parser import HTMLParser
import json
import logging
import re
import time

import asyncio
import aiohttp
from pydantic import JsonValue, TypeAdapter

from bot.live.boxscore_contract import BoxScoreResponseError, RawBoxScoreClient
from bot.services.source_observation import observe_response, transport_evidence
from bot.services.source_policy import SourceBackpressure, retry_after_seconds

logger = logging.getLogger(__name__)
JSON_OBJECT = TypeAdapter(dict[str, JsonValue])


class UnsynchronizedBoxScoreError(BoxScoreResponseError):
    """The page's team score and player totals have not converged yet."""


class _NextDataParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.active = False
        self.chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script" and dict(attrs).get("id") == "__NEXT_DATA__":
            self.active = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self.active = False

    def handle_data(self, data: str) -> None:
        if self.active:
            self.chunks.append(data)


def parse_game_page(html: str, game_id: str) -> dict[str, JsonValue]:
    parser = _NextDataParser()
    parser.feed(html)
    if not parser.chunks:
        raise BoxScoreResponseError("NBA game page has no embedded game data")
    root = JSON_OBJECT.validate_python(json.loads("".join(parser.chunks)))
    props = root.get("props")
    page = props.get("pageProps") if isinstance(props, dict) else None
    game = page.get("game") if isinstance(page, dict) else None
    if not isinstance(game, dict):
        raise BoxScoreResponseError("NBA game page is missing its game")
    if game.get("gameStatus") not in (1, 2, 3):
        raise BoxScoreResponseError("NBA game page has an invalid phase")
    date = game.get("gameEt")
    if not isinstance(date, str):
        raise BoxScoreResponseError("NBA game page is missing its NBA date")
    parsed_date = datetime.fromisoformat(date.replace("Z", "+00:00"))
    if parsed_date.tzinfo is None:
        raise BoxScoreResponseError("NBA game page date has no timezone")
    RawBoxScoreClient.game({"boxScoreTraditional": game}, game_id)
    # Store/attest the game, without unrelated HTML, tracking or page metadata.
    return game


class NBAWebBoxScoreClient:
    def __init__(self) -> None:
        self._session: aiohttp.ClientSession | None = None
        self.paused_until = 0.0
        self.paused_status: int | None = None
        self._failures = 0

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None

    async def fetch(self, game_id: str, *, proxy: str | None = None) -> dict[str, JsonValue]:
        if not re.fullmatch(r"\d{10}", game_id):
            raise BoxScoreResponseError("Invalid NBA game identity")
        remaining = self.paused_until - time.monotonic()
        if remaining > 0:
            raise SourceBackpressure(self.paused_status, max(1, int(remaining)),
                                     attempted=False, origin="nba_web")
        started = time.monotonic()
        status = None
        try:
            if self._session is None or self._session.closed:
                self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10))
            if self._session is not None:
                async with self._session.get(f"https://www.nba.com/game/{game_id}/box-score",
                        proxy=proxy, allow_redirects=False, headers={
                            "User-Agent": "Mozilla/5.0", "Accept": "text/html",
                        }) as response:
                    status = response.status
                    if status in (403, 429):
                        delay = 3600 if status == 403 else retry_after_seconds(response.headers.get("Retry-After"))
                        self.paused_until = time.monotonic() + delay
                        self.paused_status = status
                        raise SourceBackpressure(status, delay, origin="nba_web")
                    response.raise_for_status()
                    if status != 200:
                        raise BoxScoreResponseError("NBA game page did not return HTTP 200")
                    content = bytearray()
                    async for chunk in response.content.iter_chunked(65536):
                        content.extend(chunk)
                        if len(content) > 2_000_000:
                            raise BoxScoreResponseError("NBA game page exceeds the response limit")
                    game = parse_game_page(content.decode("utf-8"), game_id)
                    observe_response("nba_web_boxscore", game)
                    evidence = transport_evidence.get()
                    if evidence is not None:
                        evidence.responses[-1].update({
                            "http_status": status, "http_date": response.headers.get("Date"),
                            "http_age": response.headers.get("Age"),
                            "game_period": game.get("period"), "game_clock": game.get("gameClock")})
                    logger.info("[NBA WEB BOXSCORE] game=%s http=%s duration_ms=%d phase=%s players=%s/%s score=%s/%s period=%s clock=%s",
                        game_id, status, (time.monotonic()-started)*1000, game["gameStatus"],
                        len(game["homeTeam"]["players"]), len(game["awayTeam"]["players"]),
                        game["homeTeam"].get("score"), game["awayTeam"].get("score"),
                        game.get("period"), game.get("gameClock"))
                    self._failures = 0
                    return game
        except Exception as exc:
            if not isinstance(exc, SourceBackpressure) and isinstance(exc, (aiohttp.ClientError, asyncio.TimeoutError)):
                self._failures += 1
                if self._failures >= 3:
                    self.paused_until = time.monotonic() + 120
                    self.paused_status = status
                    raise SourceBackpressure(status, 120, origin="nba_web") from exc
            logger.warning("[NBA WEB BOXSCORE] game=%s http=%s duration_ms=%d error=%s",
                game_id, status, (time.monotonic()-started)*1000, type(exc).__name__)
            raise
