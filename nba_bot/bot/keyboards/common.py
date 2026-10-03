"""Common keyboards for bot navigation and main menu."""
from typing import Any, Optional, Sequence
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from sqlalchemy.ext.asyncio import AsyncSession

from bot.schemas.player import PlayerSearchResult


def _resolve_tri_by_team_id(team_id: int) -> Optional[str]:
    """Resolve 3-letter team abbreviation by team ID using domain registries."""
    try:
        from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry, MODERN_FRANCHISE_IDENTITIES
        if team_id in MODERN_FRANCHISE_IDENTITIES:
            return MODERN_FRANCHISE_IDENTITIES[team_id][1]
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


async def get_main_menu_kb_for_user(
    user_id: Optional[int] = None,
    session: Optional[AsyncSession] = None,
) -> ReplyKeyboardMarkup:
    """Centralized async main menu keyboard builder resolving user preference from cache or DB.

    Args:
        user_id: Telegram user ID.
        session: Optional active SQLAlchemy AsyncSession for DB fallback.

    Returns:
        ReplyKeyboardMarkup with standard grid and optional [ ⭐ Мой клуб ({TRI}) ] button.
    """
    if not user_id:
        return get_main_keyboard()

    # 1. Fast L1 In-Memory Cache Lookup
    from bot.database.repositories.user_preference_repository import UserPreferenceRepository
    pref = UserPreferenceRepository._cache.get(user_id)
    if pref and pref.favorite_team_id:
        tri = _resolve_tri_by_team_id(pref.favorite_team_id)
        if tri:
            return get_main_keyboard(favorite_team_tri=tri, user_id=user_id)

    # 2. Database Lookup Fallback
    try:
        if session:
            repo = UserPreferenceRepository(session)
            db_pref = await repo.get_user_preference(user_id)
            if db_pref and db_pref.favorite_team_id:
                tri = _resolve_tri_by_team_id(db_pref.favorite_team_id)
                if tri:
                    return get_main_keyboard(favorite_team_tri=tri, user_id=user_id)
        else:
            from bot.database.session import get_session
            async with get_session() as sess:
                repo = UserPreferenceRepository(sess)
                db_pref = await repo.get_user_preference(user_id)
                if db_pref and db_pref.favorite_team_id:
                    tri = _resolve_tri_by_team_id(db_pref.favorite_team_id)
                    if tri:
                        return get_main_keyboard(favorite_team_tri=tri, user_id=user_id)
    except Exception:
        pass

    return get_main_keyboard(user_id=user_id)


async def get_main_menu_kb(
    favorite_team_tri: Optional[str] = None,
    user_id: Optional[int] = None,
    session: Optional[AsyncSession] = None,
) -> ReplyKeyboardMarkup:
    """Async main menu keyboard builder resolving user preference from cache or DB.

    Args:
        favorite_team_tri: Explicit 3-letter team abbreviation if already resolved.
        user_id: Telegram user ID.
        session: Optional active SQLAlchemy AsyncSession.

    Returns:
        ReplyKeyboardMarkup for main navigation.
    """
    if favorite_team_tri:
        return get_main_keyboard(favorite_team_tri=favorite_team_tri, user_id=user_id)
    return await get_main_menu_kb_for_user(user_id=user_id, session=session)


def get_players_inline_keyboard(
    players: Sequence[PlayerSearchResult | dict[str, Any]]
) -> InlineKeyboardMarkup:
    """Build an inline keyboard presenting search results to the user."""
    from bot.keyboards import get_players_inline_keyboard as _base_get_players
    return _base_get_players(players)


__all__ = [
    "get_main_keyboard",
    "get_main_menu_kb",
    "get_main_menu_kb_for_user",
    "get_players_inline_keyboard",
]
