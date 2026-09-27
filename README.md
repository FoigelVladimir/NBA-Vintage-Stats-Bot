# 🏀 NBA Stats Telegram Bot

Высокопроизводительный асинхронный Telegram-бот на Python 3.13 и `aiogram 3.x`, предоставляющий мгновенный доступ к исторической и актуальной статистике Национальной Баскетбольной Ассоциации (NBA).

Архитектура системы спроектирована по канонам **Clean Architecture**, **SOLID**, **DRY** и **KISS** с расчетом на B2B-модель (кобрендинг для спортивных медиа и каналов), научные исследования и интеграцию собственной ML/LLM-модели оценки силы игроков (Power & Impact Rating).

---

## 🚀 Ключевые особенности

* **Локальный мгновенный доступ (<150 мс для поиска, <1 мс для архивов):** База данных SQLite хранит полный реестр (5 103 игрока, 30 франшиз) и историческую летопись из 78 сезонов NBA (1946–2024). 
* **Интеллектуальный Fuzzy Matching:** Алгоритмический движок `rapidfuzz` поддерживает транслитерацию («Леброн» $\to$ «LeBron»), очистку европейской диакритики (Dončić $\to$ Doncic) и ранжирование суперзвезд.
* **Архитектурный паттерн «Адаптер» (DIP):** Бизнес-логика абстрагирована от `nba_api` контрактом `BaseStatsProvider`, что обеспечивает нулевую связность со сторонними библиотеками.
* **Сетевая устойчивость (Resilience):** Защита от блокировок серверов NBA через глобальный Rate Limiter (семафор на 1 поток, пауза $\ge$ 1.0–1.5 с), Exponential Backoff с Jitter при кодах 429/504 и Graceful Degradation.
* **Интеллектуальный слой (Official NBA Metrics & AI Extension):** Модуль `bot/analytics/` и `bot/services/` вычисляет 100% официальные метрики лиги (Game Score Холлинджера, TS%, eFG%, AST/TOV, Shot Selection Rates) и формирует векторы признаков (`PlayerFeatureVectorDTO`). Архитектурный контракт `BaseAIAnalyticsService` с заглушкой `StubAIAnalyticsService` полностью изолирован и готов к интеграции собственной обученной LLM (AI Lab).
* **Моноширинная адаптивная UI-сетка:** Жесткая верстка без переносов на смартфонах (Standings строго 28 знаков, Head-to-Head 30 знаков), сегментация матчей 🏀 РЕГ / 🏆 ПО.
* **Сравнение игроков (Head-to-Head):** Прямой сопоставительный анализ двух баскетболистов с индикатором преимущества 🟢 и компактной сводкой.
* **Двухуровневое кэширование:** Отклик из памяти занимает **<1 мс**. Динамические данные (сезон, ростеры, логи) кэшируются на 2–12 часов, статика и исторические сезоны — перманентно (`ttl=None`).
* **Сквозное связывание сущностей (Cross-Linking):** Бесшовный переход в профиль игрока из ростера команды или символической сборной All-NBA с контекстным возвратом назад в 1 клик без сброса меню.
* **Автоматизированное тестирование:** 155 тестов (Unit, Integration, E2E) со 100% успешным прохождением за ~3.5 секунды.

---

## 🛠 Технологический стек

* **Рантайм:** Python 3.13 / 3.11+
* **Фреймворк бота:** `aiogram` >= 3.4.0 (Router, Filters, Middlewares, FSM, Typed CallbackData)
* **Слой базы данных:** SQLite + `SQLAlchemy 2.0` (asyncio) + `aiosqlite` + `greenlet`
* **Валидация и DTO:** `Pydantic v2` (`ConfigDict(frozen=True)`), `pydantic-settings`
* **Интеллектуальный слой (Официальные метрики & AI):** `bot/analytics/` и `bot/services/` (`OfficialAnalyticsService`, `StubAIAnalyticsService`, Game Score, TS%, eFG%, AST/TOV)
* **Внешняя статистика:** `nba_api` (с безопасным извлечением `safe_extract_result_set`, защитой WAF и опциональным прокси)
* **Поисковый движок:** `rapidfuzz` (WRatio, токенизация)
* **Тестирование:** `pytest` >= 8.0, `pytest-asyncio`

---

## 🏛 Архитектура проекта

```text
nba_bot/
├── bot/
│   ├── analytics/             # Интеллектуальный слой: официальные метрики NBA
│   │   ├── __init__.py        # Экспорт FeatureExtractor
│   │   └── feature_extractor.py # Официальные метрики: Game Score, TS%, eFG%, AST/TOV
│   ├── database/              # Слой базы данных SQLite / SQLAlchemy
│   │   ├── repositories/      # BaseRepository, PlayerRepository, TeamRepository, ArchiveRepository
│   │   ├── models.py          # ORM-модели: Player, Team, SeasonArchive
│   │   ├── session.py         # AsyncEngine, sessionmaker
│   │   ├── seed_archive_data.py # 78 исторических сезонов NBA (1946–2024)
│   │   └── seed_all_nba_data.py # Составы сборных All-NBA и All-Star
│   ├── presentation/          # UI/UX дизайн-система и адаптивная сетка
│   │   ├── __init__.py        # Экспорт grid_formatter
│   │   └── grid_formatter.py  # Моноширинная сетка: Standings (28 зн.), H2H (30 зн.), bar-графики
│   ├── schemas/               # Строгие Pydantic v2 frozen DTO
│   │   ├── player.py          # DTO игроков и результатов поиска
│   │   ├── team.py            # DTO команд: Roster, Standings, AdvancedStats
│   │   ├── stats.py           # DTO статистики: био, сезоны, карьера, gamelog, advanced
│   │   ├── archive.py         # DTO архива: SeasonArchiveDTO, AllNBATeamDTO, AllStarGameSummaryDTO
│   │   ├── compare.py         # DTO прямого сравнения игроков (Head-to-Head)
│   │   └── ml_features.py     # DTO Feature Store: OfficialMetricsDTO, PlayerFeatureVectorDTO
│   ├── services/              # Бизнес-логика и изоляция I/O
│   │   ├── base_stats_provider.py  # Абстрактный контракт провайдера статистики
│   │   ├── nba_api_adapter.py      # Адаптер nba_api с защитой от сбоев (safe_extract, WAF bypass, proxy)
│   │   ├── cache_service.py        # Двухуровневый кэш (TTL 2-12ч + Permanent)
│   │   ├── player_search.py        # Сервис нечеткого поиска игроков
│   │   ├── base_ai_analytics.py    # ABC контракт AI аналитического сервиса
│   │   ├── official_analytics_service.py # Сервис официальных аналитических расчетов
│   │   └── stub_ai_analytics_service.py # Изолированная заглушка под будущую LLM (AI Lab)
│   ├── handlers/              # Обработчики Aiogram: common.py, player.py, team.py, archive.py, compare.py
│   ├── keyboards/             # Клавиатуры, пагинаторы и CallbackData
│   ├── middlewares/           # Внедрение сессий базы данных
│   ├── utils/                 # Транслитерация, нормализация диакритики, конвертеры
│   └── config.py              # Валидация переменных окружения (включая NBA_PROXY)
├── scripts/                   # Сидинг базы (seed_database.py)
├── tests/                     # 155 тестов: unit (89), integration (21), e2e (45)
├── tgbot.py                   # Корневой шорткат-лаунчер
└── main.py                    # Точка входа в приложение
```
