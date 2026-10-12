"""Integration tests for UserPreferenceRepository and in-memory L1 cache."""
import pytest
from bot.database.models import Team, UserPreference
from bot.database.repositories.user_preference_repository import UserPreferenceRepository


@pytest.mark.asyncio
async def test_get_user_preference_non_existent(test_session):
    """Verify non-existent user returns None."""
    UserPreferenceRepository.clear_cache()
    repo = UserPreferenceRepository(test_session)
    pref = await repo.get_user_preference(999999)
    assert pref is None


@pytest.mark.asyncio
async def test_set_and_get_favorite_team(test_session):
    """Verify setting a favorite team creates record and populates L1 cache."""
    UserPreferenceRepository.clear_cache()
    # Add dummy team
    team = Team(
        id=1610612738,
        full_name="Boston Celtics",
        abbreviation="BOS",
        conference="East",
        division="Atlantic",
    )
    test_session.add(team)
    await test_session.commit()

    repo = UserPreferenceRepository(test_session)
    dto = await repo.set_favorite_team(user_id=1001, team_id=1610612738)

    assert dto.user_id == 1001
    assert dto.favorite_team_id == 1610612738
    assert dto.tz_offset_hours == 3

    # Fast L1 lookup
    cached_dto = await repo.get_user_preference(user_id=1001)
    assert cached_dto is not None
    assert cached_dto.favorite_team_id == 1610612738


@pytest.mark.asyncio
async def test_update_favorite_team(test_session):
    """Verify updating favorite team modifies existing record."""
    UserPreferenceRepository.clear_cache()
    team1 = Team(id=1610612738, full_name="Boston Celtics", abbreviation="BOS", conference="East", division="Atlantic")
    team2 = Team(id=1610612747, full_name="Los Angeles Lakers", abbreviation="LAL", conference="West", division="Pacific")
    test_session.add_all([team1, team2])
    await test_session.commit()

    repo = UserPreferenceRepository(test_session)
    await repo.set_favorite_team(user_id=1002, team_id=1610612738)
    updated = await repo.set_favorite_team(user_id=1002, team_id=1610612747)

    assert updated.favorite_team_id == 1610612747
    lookup = await repo.get_user_preference(user_id=1002)
    assert lookup.favorite_team_id == 1610612747


@pytest.mark.asyncio
async def test_remove_favorite_team(test_session):
    """Verify removing favorite team sets favorite_team_id to None."""
    UserPreferenceRepository.clear_cache()
    team = Team(id=1610612738, full_name="Boston Celtics", abbreviation="BOS", conference="East", division="Atlantic")
    test_session.add(team)
    await test_session.commit()

    repo = UserPreferenceRepository(test_session)
    await repo.set_favorite_team(user_id=1003, team_id=1610612738)
    removed = await repo.remove_favorite_team(user_id=1003)

    assert removed is not None
    assert removed.favorite_team_id is None

    lookup = await repo.get_user_preference(user_id=1003)
    assert lookup is not None
    assert lookup.favorite_team_id is None


@pytest.mark.asyncio
async def test_set_tz_offset(test_session):
    """Verify custom timezone offset configuration."""
    UserPreferenceRepository.clear_cache()
    repo = UserPreferenceRepository(test_session)
    dto = await repo.set_tz_offset(user_id=1004, tz_offset_hours=5)

    assert dto.user_id == 1004
    assert dto.tz_offset_hours == 5

    lookup = await repo.get_user_preference(user_id=1004)
    assert lookup.tz_offset_hours == 5


@pytest.mark.asyncio
async def test_cache_clear_and_db_reload(test_session):
    """Verify that after clear_cache(), repository fetches fresh record from SQLite."""
    UserPreferenceRepository.clear_cache()
    team = Team(id=1610612744, full_name="Golden State Warriors", abbreviation="GSW", conference="West", division="Pacific")
    test_session.add(team)
    await test_session.commit()

    repo = UserPreferenceRepository(test_session)
    await repo.set_favorite_team(user_id=1005, team_id=1610612744)

    # Invalidate cache
    UserPreferenceRepository.clear_cache()
    assert 1005 not in UserPreferenceRepository._cache

    # Reload from DB
    reloaded = await repo.get_user_preference(1005)
    assert reloaded is not None
    assert reloaded.favorite_team_id == 1610612744
    assert 1005 in UserPreferenceRepository._cache


@pytest.mark.asyncio
async def test_main_keyboard_preserves_favorite_club(test_session):
    """Verify get_main_keyboard and get_main_menu_kb retain dynamic ⭐ Мой клуб button."""
    from bot.keyboards.common import get_main_keyboard, get_main_menu_kb, get_main_menu_kb_for_user

    team = Team(id=1610612738, full_name="Boston Celtics", abbreviation="BOS", conference="East", division="Atlantic")
    test_session.add(team)
    await test_session.commit()

    repo = UserPreferenceRepository(test_session)
    await repo.set_favorite_team(user_id=2001, team_id=1610612738)

    # Synchronous helper with user_id using L1 cache
    kb_sync = get_main_keyboard(favorite_team_tri="BOS", user_id=2001)
    btn_texts = [btn.text for row in kb_sync.keyboard for btn in row if hasattr(btn, "text")]
    assert any("⭐ Мой клуб (BOS)" in text for text in btn_texts)

    # Async helper with user_id
    kb_async = await get_main_menu_kb(user_id=2001)
    btn_texts_async = [btn.text for row in kb_async.keyboard for btn in row if hasattr(btn, "text")]
    assert any("⭐ Мой клуб (BOS)" in text for text in btn_texts_async)

    # Centralized helper get_main_menu_kb_for_user with session
    kb_for_user = await get_main_menu_kb_for_user(user_id=2001, session=test_session)
    btn_texts_for_user = [btn.text for row in kb_for_user.keyboard for btn in row if hasattr(btn, "text")]
    assert any("⭐ Мой клуб (BOS)" in text for text in btn_texts_for_user)


@pytest.mark.asyncio
async def test_get_main_menu_kb_for_user_db_fallback(test_session):
    """Verify get_main_menu_kb_for_user falls back to DB query on L1 cache miss."""
    from bot.keyboards.common import get_main_menu_kb_for_user

    team = Team(id=1610612747, full_name="Los Angeles Lakers", abbreviation="LAL", conference="West", division="Pacific")
    test_session.add(team)
    await test_session.commit()

    repo = UserPreferenceRepository(test_session)
    await repo.set_favorite_team(user_id=2002, team_id=1610612747)

    # Clear L1 cache to simulate cache eviction/restart
    UserPreferenceRepository.clear_cache()
    assert 2002 not in UserPreferenceRepository._cache

    kb = await get_main_menu_kb_for_user(user_id=2002, session=test_session)
    btn_texts = [btn.text for row in kb.keyboard for btn in row if hasattr(btn, "text")]
    assert any("⭐ Мой клуб (LAL)" in text for text in btn_texts)


@pytest.mark.asyncio
async def test_get_main_menu_kb_for_user_without_favorite():
    """Verify get_main_menu_kb_for_user without favorite team returns standard grid."""
    from bot.keyboards.common import get_main_menu_kb_for_user

    kb = await get_main_menu_kb_for_user(user_id=None)
    btn_texts = [btn.text for row in kb.keyboard for btn in row if hasattr(btn, "text")]
    assert not any("⭐ Мой клуб" in text for text in btn_texts)
    assert any("🔍 Поиск игрока" in text for text in btn_texts)
    assert any("🏀 Команды" in text for text in btn_texts)
