"""Player search service module with fuzzy string matching and transliteration."""
import asyncio
from collections import OrderedDict
from typing import Any, Final, Optional, Sequence
from rapidfuzz import fuzz

from bot.database.repositories.player import FORCED_RETIRED_PLAYER_IDS, PlayerRepository
from bot.schemas.player import PlayerSearchResult
from bot.utils.transliteration import (
    has_cyrillic,
    normalize_diacritics,
    transliterate_cyrillic,
)

# Legendary and superstar player IDs to prioritize when names match closely
LEGENDARY_PLAYER_IDS: Final[set[int]] = {
    893,     # Michael Jordan
    2544,    # LeBron James
    201939,  # Stephen Curry
    977,     # Kobe Bryant
    406,     # Shaquille O'Neal
    76003,   # Kareem Abdul-Jabbar
    77142,   # Magic Johnson
    1449,    # Larry Bird
    76375,   # Wilt Chamberlain
    78049,   # Bill Russell
    1495,    # Tim Duncan
    201142,  # Kevin Durant
    201935,  # James Harden
    201566,  # Russell Westbrook
    1629029, # Luka Doncic
    203999,  # Nikola Jokic
    203507,  # Giannis Antetokounmpo
    1628369, # Jayson Tatum
    1641705, # Victor Wembanyama
    1717,    # Dirk Nowitzki
    947,     # Allen Iverson
    708,     # Kevin Garnett
    101108,  # Chris Paul
    2548,    # Dwyane Wade
}


class PlayerSearchService:
    """Service providing fast fuzzy search with Cyrillic transliteration and ranking."""

    def __init__(self, players: Optional[Sequence[Any]] = None) -> None:
        """Initialize the player search service.

        Args:
            players: Optional initial sequence of players (dicts or models).
        """
        self._lock = asyncio.Lock()
        self.players: list[dict[str, Any]] = []
        self._cached_records: list[dict[str, Any]] = []
        self._search_results: OrderedDict[tuple, tuple[tuple, ...]] = OrderedDict()
        if players:
            self.set_players(players)

    def set_players(self, players: Sequence[Any]) -> None:
        """Cache list of player records and pre-normalize search attributes.

        Args:
            players: Sequence of dicts, Player models, or Pydantic schemas.
        """
        raw_list: list[dict[str, Any]] = []
        cached: list[dict[str, Any]] = []

        for p in players:
            # Normalize access whether dict or ORM object
            if isinstance(p, dict):
                p_id = p["id"]
                full_name = p["full_name"]
                first_name = p.get("first_name", "")
                last_name = p.get("last_name", "")
                is_active = p.get("is_active")
                team_id = p.get("team_id")
            else:
                p_id = getattr(p, "id")
                full_name = getattr(p, "full_name")
                first_name = getattr(p, "first_name", "")
                last_name = getattr(p, "last_name", "")
                is_active = getattr(p, "is_active", None)
                team_id = getattr(p, "team_id", None)

            if p_id in FORCED_RETIRED_PLAYER_IDS:
                is_active = False

            record = {
                "id": p_id,
                "full_name": full_name,
                "first_name": first_name,
                "last_name": last_name,
                "is_active": is_active,
                "team_id": team_id,
            }
            raw_list.append(record)

            fn = normalize_diacritics(first_name).lower()
            ln = normalize_diacritics(last_name).lower()
            full = normalize_diacritics(full_name).lower()
            tokens = set(full.split())

            cached.append({
                "player": record,
                "first_name_norm": fn,
                "last_name_norm": ln,
                "full_name_norm": full,
                "tokens": tokens,
                "is_legend": p_id in LEGENDARY_PLAYER_IDS,
                "is_active": is_active,
            })

        self.players = raw_list
        self._cached_records = cached
        self._search_results.clear()

    async def load_from_repository(self, repository: PlayerRepository) -> int:
        """Asynchronously load all players from database repository.

        Args:
            repository: PlayerRepository instance.

        Returns:
            Number of players loaded into memory.
        """
        async with self._lock:
            db_players = await repository.get_search_catalog()
            self.set_players(db_players)
            return len(self._cached_records)

    async def load_from_db(self, session: Any) -> int:
        """Backward-compatible loader using an active session.

        Args:
            session: AsyncSession instance.

        Returns:
            Number of players loaded into memory.
        """
        repo = PlayerRepository(session)
        return await self.load_from_repository(repo)

    def search(
        self,
        query: str,
        limit: int = 5,
        score_cutoff: float = 60.0
    ) -> list[dict[str, Any]]:
        """Perform fuzzy search on cached player dataset.

        Args:
            query: User input search string (supports Russian or English).
            limit: Maximum number of results to return (default 5).
            score_cutoff: Minimum similarity score threshold (default 50.0).

        Returns:
            List of dictionaries containing 'id', 'full_name', 'is_active'.
        """
        if not query or not self._cached_records:
            return []

        # Transliterate Cyrillic input if needed
        if has_cyrillic(query):
            clean_query = transliterate_cyrillic(query)
        else:
            clean_query = query.strip()

        clean_query = normalize_diacritics(clean_query).lower().strip()
        if not clean_query:
            return []

        cache_key = (clean_query, limit, score_cutoff)
        cached_result = self._search_results.get(cache_key)
        if cached_result is not None:
            self._search_results.move_to_end(cache_key)
            return [dict(zip(("id", "full_name", "is_active"), row)) for row in cached_result]

        scored_candidates = []

        for item in self._cached_records:
            full = item["full_name_norm"]
            fn = item["first_name_norm"]
            ln = item["last_name_norm"]

            # Multi-level rapidfuzz scoring
            s_full = fuzz.WRatio(clean_query, full)
            s_first = fuzz.WRatio(clean_query, fn)
            s_last = fuzz.WRatio(clean_query, ln)
            base_score = max(s_full, s_first, s_last)

            # Boost exact matches and token containment
            is_exact_full = (clean_query == full)
            is_exact_last = (clean_query == ln)
            is_exact_first = (clean_query == fn)
            is_exact_token = clean_query in item["tokens"]

            if is_exact_full:
                base_score = max(base_score, 100.0)
            elif is_exact_last:
                base_score = max(base_score, 98.0)
            elif is_exact_first:
                base_score = max(base_score, 97.0)
            elif is_exact_token:
                base_score = max(base_score, 95.0)

            if base_score < score_cutoff:
                continue

            legend_boost = 1 if item["is_legend"] else 0
            active_boost = 1 if item["is_active"] else 0
            last_name_boost = 1 if is_exact_last else 0

            scored_candidates.append((
                base_score,
                legend_boost,
                active_boost,
                last_name_boost,
                -len(full),
                item["player"]
            ))

        # Hierarchical sorting: score -> legend -> active -> exact last name -> shorter length
        scored_candidates.sort(
            key=lambda x: (x[0], x[1], x[2], x[3], x[4]),
            reverse=True
        )

        results: list[dict[str, Any]] = []
        seen_ids = set()

        for *_, player in scored_candidates:
            if player["id"] in seen_ids:
                continue
            seen_ids.add(player["id"])
            results.append({
                "id": player["id"],
                "full_name": player["full_name"],
                "is_active": player["is_active"],
            })
            if len(results) >= limit:
                break

        self._search_results[cache_key] = tuple(
            (row["id"], row["full_name"], row["is_active"]) for row in results
        )
        self._search_results.move_to_end(cache_key)
        if len(self._search_results) > 128:
            self._search_results.popitem(last=False)
        return results

    def search_dtos(self, query: str, limit: int = 5) -> list[PlayerSearchResult]:
        """Perform fuzzy search and return typed Pydantic DTOs.

        Args:
            query: User input query string.
            limit: Maximum count.

        Returns:
            List of PlayerSearchResult instances.
        """
        raw_results = self.search(query=query, limit=limit)
        return [PlayerSearchResult.model_validate(r) for r in raw_results]
