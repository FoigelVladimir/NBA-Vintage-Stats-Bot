import asyncio
import sys
from pathlib import Path

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from bot.database.session import get_session
from bot.services.player_search import PlayerSearchService


async def run_tests() -> None:
    print("=" * 60)
    print("🏀 NBA STATS BOT: ТЕСТОВЫЙ ЗАПУСК СЕРВИСА ПОИСКА ИГРОКОВ")
    print("=" * 60)

    service = PlayerSearchService()
    async with get_session() as session:
        count = await service.load_from_db(session)
    print(f"✅ База данных подключена. Загружено игроков: {count}\n")

    test_cases = [
        ("Curry", "Stephen Curry", True),
        ("Леброн", "LeBron James", True),
        ("Jordan", "Michael Jordan", False),
    ]

    all_passed = True
    for query, expected_name, expected_active in test_cases:
        print(f"👉 Ввод пользователя: \"{query}\"")
        results = service.search(query, limit=5)
        print(f"   Результаты (топ-{len(results)}):")
        found = False
        for i, r in enumerate(results, start=1):
            status = "Активен (is_active=True)" if r["is_active"] else "Завершил карьеру (is_active=False)"
            print(f"   {i}. ID: {r['id']} | {r['full_name']} | {status}")
            if r["full_name"] == expected_name:
                found = True
                if expected_active is not None:
                    assert r["is_active"] == expected_active, f"Expected is_active={expected_active}, got {r['is_active']}"

        if found:
            print(f"   ✅ КЕЙС ПРОЙДЕН: результат содержит '{expected_name}' с флагом is_active={expected_active}\n")
        else:
            print(f"   ❌ ОШИБКА: '{expected_name}' не найден в результатах\n")
            all_passed = False

    if all_passed:
        print("=" * 60)
        print("🎉 ВСЕ ТЕСТОВЫЕ КЕЙСЫ УСПЕШНО ПРОЙДЕНЫ!")
        print("=" * 60)
    else:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(run_tests())
