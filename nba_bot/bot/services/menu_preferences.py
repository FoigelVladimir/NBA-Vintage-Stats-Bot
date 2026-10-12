"""Application coordination of user preferences; keyboard rendering stays pure."""
from typing import Optional

from aiogram.types import ReplyKeyboardMarkup
from sqlalchemy.ext.asyncio import AsyncSession


def _resolve_tri_by_team_id(team_id: int) -> Optional[str]:
    """Resolve 3-letter team abbreviation by team ID using domain registries."""
    try:
        from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
        ident = FranchiseLineageRegistry.get_team_identity(team_id)
        if ident and ident.abbreviation:
            return ident.abbreviation
    except Exception:
        pass
    return None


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
    from bot.keyboards.common import get_main_keyboard
    if not user_id:
        return get_main_keyboard()

    # 1. Fast L1 In-Memory Cache Lookup
    from bot.database.repositories.user_preference_repository import (
        UserPreferenceRepository,
    )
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
    from bot.keyboards.common import get_main_keyboard
    if favorite_team_tri:
        return get_main_keyboard(favorite_team_tri=favorite_team_tri, user_id=user_id)
    return await get_main_menu_kb_for_user(user_id=user_id, session=session)
