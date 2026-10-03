"""Common keyboards for bot navigation and main menu."""
from typing import Any, Optional, Sequence
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from bot.schemas.player import PlayerSearchResult


def _resolve_tri_by_team_id(team_id: int) -> Optional[str]:
    try:
        from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
        ident = FranchiseLineageRegistry.get_team_identity(team_id)
        if ident and ident.abbreviation:
            return ident.abbreviation
    except Exception:
        pass
    return None


def get_main_keyboard(
    favorite_team_tri: Optional[str] = None,
    user_id: Optional[int] = None,
) -> ReplyKeyboardMarkup:
    """Return the persistent main reply keyboard with navigation hubs and optional favorite team."""
    if not favorite_team_tri and user_id:
        try:
            from bot.database.repositories.user_preference_repository import UserPreferenceRepository
            pref = UserPreferenceRepository._cache.get(user_id)
            if pref and pref.favorite_team_id:
                favorite_team_tri = _resolve_tri_by_team_id(pref.favorite_team_id)
        except Exception:
            pass

    rows: list[list[KeyboardButton]] = [
        [KeyboardButton(text="🔍 Поиск игрока")],
    ]
    if favorite_team_tri:
        rows.append([KeyboardButton(text=f"⭐ Мой клуб ({favorite_team_tri})")])

    rows.extend([
        [KeyboardButton(text="🏀 Команды"), KeyboardButton(text="📦 Архив сезонов")],
        [KeyboardButton(text="📅 Матчи дня"), KeyboardButton(text="💡 Справка по статам")],
    ])

    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
    )


async def get_main_menu_kb(
    favorite_team_tri: Optional[str] = None,
    user_id: Optional[int] = None,
) -> ReplyKeyboardMarkup:
    """Async main menu keyboard builder resolving user preference from cache or DB."""
    if favorite_team_tri:
        return get_main_keyboard(favorite_team_tri=favorite_team_tri, user_id=user_id)
    if user_id:
        from bot.database.repositories.user_preference_repository import UserPreferenceRepository
        pref = UserPreferenceRepository._cache.get(user_id)
        if pref and pref.favorite_team_id:
            tri = _resolve_tri_by_team_id(pref.favorite_team_id)
            if tri:
                return get_main_keyboard(favorite_team_tri=tri, user_id=user_id)
        try:
            from bot.database.session import get_session
            async with get_session() as session:
                repo = UserPreferenceRepository(session)
                db_pref = await repo.get_user_preference(user_id)
                if db_pref and db_pref.favorite_team_id:
                    tri = _resolve_tri_by_team_id(db_pref.favorite_team_id)
                    if tri:
                        return get_main_keyboard(favorite_team_tri=tri, user_id=user_id)
        except Exception:
            pass
    return get_main_keyboard(favorite_team_tri=favorite_team_tri, user_id=user_id)


def get_players_inline_keyboard(
    players: Sequence[PlayerSearchResult | dict[str, Any]]
) -> InlineKeyboardMarkup:
    """Build an inline keyboard presenting search results to the user."""
    from bot.keyboards import get_players_inline_keyboard as _base_get_players
    return _base_get_players(players)


__all__ = [
    "get_main_keyboard",
    "get_main_menu_kb",
    "get_players_inline_keyboard",
]
