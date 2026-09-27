# 🏀 NBA Stats Telegram Bot

Высокопроизводительный асинхронный Telegram-бот на Python 3.13 и `aiogram 3.x`, предоставляющий мгновенный доступ к исторической и актуальной статистике Национальной Баскетбольной Ассоциации (NBA).

Архитектура системы спроектирована по канонам **Clean Architecture**, **SOLID**, **DRY** и **KISS** с расчетом на B2B-модель (кобрендинг для спортивных медиа и каналов), научные исследования и интеграцию собственной ML/LLM-модели оценки силы игроков (Power & Impact Rating).

---

## 🚀 Ключевые особенности

* **Локальный мгновенный доступ (<150 мс для поиска, <1 мс для архивов):** База данных SQLite хранит полный реестр (5 103 игрока, 30 франшиз) и историческую летопись из 78 сезонов NBA (1946–2024). 
* **Интеллектуальный Fuzzy Matching:** Алгоритмический движок `rapidfuzz` поддерживает транслитерацию («Леброн» $\to$ «LeBron»), очистку европейской диакритики (Dončić $\to$ Doncic) и ранжирование суперзвезд.
* **Архитектурный паттерн «Адаптер» (DIP):** Бизнес-логика абстрагирована от `nba_api` контрактом `BaseStatsProvider`, что обеспечивает нулевую связность со сторонними библиотеками.
* **Сетевая устойчивость (Resilience):** Защита от блокировок серверов NBA через глобальный Rate Limiter (семафор на 1 поток, пауза $\ge$ 1.0–1.5 с), Exponential Backoff с Jitter при кодах 429/504 и Graceful Degradation.
* **Интеллектуальный слой (Feature Store для ML/LLM):** Модуль `bot/analytics/` вычисляет векторы признаков (`PlayerFeatureVectorDTO`), математический скор атаки/защиты и классифицирует тактические архетипы («Elite Two-Way», «Offensive Engine», «Rim Protector»). Архитектурный контракт `BaseAIAnalyticsService` полностью готов к интеграции собственной обученной LLM в Спринте 6.
* **Двухуровневое кэширование:** Отклик из памяти занимает **<1 мс**. Динамические данные (сезон, ростеры, логи) кэшируются на 2–12 часов, статика и исторические сезоны — перманентно (`ttl=None`).
* **Сквозное связывание сущностей (Cross-Linking):** Бесшовный переход в профиль игрока из ростера команды или символической сборной All-NBA с контекстным возвратом назад в 1 клик без сброса меню.
* **Автоматизированное тестирование:** 110 тестов (Unit, Integration, E2E) со 100% успешным прохождением за ~2.7 секунды.

---

## 🛠 Технологический стек

* **Рантайм:** Python 3.13 / 3.11+
* **Фреймворк бота:** `aiogram` >= 3.4.0 (Router, Filters, Middlewares, FSM, Typed CallbackData)
* **Слой базы данных:** SQLite + `SQLAlchemy 2.0` (asyncio) + `aiosqlite` + `greenlet`
* **Валидация и DTO:** `Pydantic v2` (`ConfigDict(frozen=True)`), `pydantic-settings`
* **Интеллектуальный слой (Feature Store):** `bot/analytics/` (FeatureExtractor, TS%, USG%, BaselinePowerService)
* **Внешняя статистика:** `nba_api` (официальные эндпоинты статистики)
* **Поисковый движок:** `rapidfuzz` (WRatio, токенизация)
* **Тестирование:** `pytest` >= 8.0, `pytest-asyncio`

---

## 🏛 Архитектура проекта

```text
nba_bot/
├── bot/
│   ├── analytics/             # Интеллектуальный слой и Feature Store
│   │   ├── __init__.py        # Экспорт FeatureExtractor
│   │   └── feature_extractor.py # Расчет фичей TS%, USG%, Playmaking, Impact Score[cite: 5]
│   ├── database/              # Слой базы данных SQLite / SQLAlchemy[cite: 5]
│   │   ├── repositories/      # BaseRepository, PlayerRepository, TeamRepository, ArchiveRepository[cite: 5]
│   │   ├── models.py          # ORM-модели: Player, Team, SeasonArchive[cite: 5]
│   │   ├── session.py         # AsyncEngine, sessionmaker[cite: 5]
│   │   ├── seed_archive_data.py # 78 исторических сезонов NBA (1946–2024)[cite: 5]
│   │   └── seed_all_nba_data.py # Составы сборных All-NBA и All-Star[cite: 5]
│   ├── schemas/               # Строгие Pydantic v2 frozen DTO[cite: 5]
│   │   ├── player.py          # DTO игроков и результатов поиска[cite: 5]
│   │   ├── team.py            # DTO команд: Roster, Standings, AdvancedStats[cite: 5]
│   │   ├── stats.py           # DTO статистики: био, сезоны, карьера, gamelog, advanced[cite: 5]
│   │   ├── archive.py         # DTO архива: SeasonArchiveDTO, AllNBATeamDTO, AllStarGameSummaryDTO[cite: 5]
│   │   └── ml_features.py     # DTO Feature Store: Offensive, Defensive, PlayerVector, MLInference[cite: 5]
│   ├── services/              # Бизнес-логика и изоляция I/O[cite: 5]
│   │   ├── base_stats_provider.py  # Абстрактный контракт провайдера статистики[cite: 5]
│   │   ├── nba_api_adapter.py      # Адаптер nba_api с защитой от сбоев[cite: 5]
│   │   ├── cache_service.py        # Двухуровневый кэш (TTL 2-12ч + Permanent)[cite: 5]
│   │   ├── player_search.py        # Сервис нечеткого поиска игроков[cite: 5]
│   │   ├── base_ai_analytics.py    # ABC контракт AI аналитического сервиса[cite: 5]
│   │   └── baseline_power_service.py # Baseline-модель рейтинга силы игрока (ML Extension Point)[cite: 5]
│   ├── handlers/              # Обработчики Aiogram: common.py, player.py, team.py, archive.py[cite: 5]
│   ├── keyboards/             # Клавиатуры, пагинаторы и CallbackData[cite: 5]
│   ├── middlewares/           # Внедрение сессий базы данных[cite: 5]
│   ├── utils/                 # Транслитерация, нормализация диакритики, конвертеры[cite: 5]
│   └── config.py              # Валидация переменных окружения[cite: 5]
├── scripts/                   # Сидинг базы (seed_database.py)[cite: 5]
├── tests/                     # 110 тестов: unit (58), integration (17), e2e (35)[cite: 5]
├── nba_bot.db                 # Локальная база SQLite (352 КБ)[cite: 5]
└── main.py                    # Точка входа в приложение[cite: 5]
