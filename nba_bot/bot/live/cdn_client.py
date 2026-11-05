"""Async CDN lane, independent of the Stats circuit breaker and worker threads."""
import logging
import time

import aiohttp

from bot.services.source_policy import SourceBackpressure, retry_after_seconds

logger = logging.getLogger(__name__)


async def fetch_json(url, *, proxy=None):
    started = time.monotonic()
    status = None
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as session:
            async with session.get(url, proxy=proxy, headers={
                "Accept": "application/json", "Referer": "https://www.nba.com/",
            }) as response:
                status = response.status
                if status in (403, 429):
                    raise SourceBackpressure(status, 3600 if status == 403 else
                                             retry_after_seconds(response.headers.get("Retry-After")))
                response.raise_for_status()
                value = await response.json(content_type=None)
                logger.info("[CDN REQUEST] resource=%s status=%s duration=%.3f",
                            url.rsplit("/", 1)[-1], status, time.monotonic() - started)
                return value
    except Exception as exc:
        # URLs are official and fixed; never log exception text containing proxy credentials.
        logger.warning("[CDN REQUEST] resource=%s status=%s duration=%.3f error=%s",
                       url.rsplit("/", 1)[-1], status, time.monotonic() - started, type(exc).__name__)
        raise
