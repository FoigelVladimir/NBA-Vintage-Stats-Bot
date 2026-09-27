# 🏀 NBA Stats Telegram Bot

Высокопроизводительный асинхронный Telegram-бот на Python 3.13 и `aiogram 3.x`, предоставляющий мгновенный доступ к исторической и актуальной статистике Национальной Баскетбольной Ассоциации (NBA).

Проект спроектирован по канонам **Clean Architecture**, **SOLID**, **DRY** и **KISS** с расчетом на B2B-модель (кобрендинг для спортивных каналов и медиа) и нулевую задержку интерфейса за счет локального реестра и двухуровневого кэша.

---

## 🚀 Ключевые особенности

* **Локальный мгновенный поиск (<150 мс):** Предзагруженная база данных SQLite содержит 5 103 игрока и 30 клубов NBA. Поиск не зависит от доступности внешних серверов.
* **Интеллектуальный Fuzzy Matching:** Движок `rapidfuzz` поддерживает транслитерацию («Леброн» $\to$ «LeBron»), очистку европейской диакритики (Dončić $\to$ Doncic) и ранжирование звезд лиги.
* **Архитектурный паттерн «Адаптер» (DIP):** Бизнес-логика абстрагирована от библиотеки `nba_api` контрактом `BaseStatsProvider`. Это позволяет быстро подключить альтернативные API (Sportradar, RapidAPI) или другие лиги.
* **Сетевая устойчивость (Resilience):** Глобальный Rate Limiter (семафор на 1 поток, пауза $\ge$ 1.0–1.5 с), Exponential Backoff с Jitter при кодах 429/504 и мягкая деградация сервиса (Graceful Degradation).
* **Двухуровневое кэширование:** Отклик из памяти занимает **<1 мс**. Динамика (сезон, логи, ростеры) кэшируется на 2–12 часов, архивы — перманентно.
* **Сквозное связывание сущностей (Cross-Linking):** Переход в один клик из состава команды в профиль игрока и контекстный возврат обратно в ростер без сброса меню.
* **Плавный кроссплатформенный UI:** Верстка карточек псевдографикой с анти-спам стратегией обновления сообщений (`edit_message_caption` / `edit_message_text`).
* **Пирамида тестирования:** 89 автоматических тестов (Unit, Integration, E2E) выполняются за ~2.3 секунды со 100% покрытием бизнес-сценариев.

---

## 🛠 Технологический стек

* **Рантайм:** Python 3.13 / 3.11+
* **Фреймворк:** `aiogram` >= 3.4.0 (Router, Filters, Middlewares, FSM, Typed CallbackData)
* **Слой данных:** SQLite + `SQLAlchemy 2.0` (asyncio) + `aiosqlite` + `greenlet`
* **Валидация:** `Pydantic v2` (`ConfigDict(frozen=True)`), `pydantic-settings`
* **Провайдер данных:** `nba_api` (официальные эндпоинты статистики)[cite: 4]
* **Поисковый движок:** `rapidfuzz` (WRatio, токенизация)[cite: 4]
* **Тестирование:** `pytest` >= 8.0, `pytest-asyncio`[cite: 4]

---

## 🏛 Архитектура проекта

```text
nba_bot/
├── bot/
│   ├── database/          # Слой базы данных: SQLAlchemy 2.0[cite: 4]
│   │   ├── repositories/  # BaseRepository, PlayerRepository, TeamRepository[cite: 4]
│   │   ├── models.py      # Модели: Player, Team, SeasonArchive[cite: 4]
│   │   └── session.py     # Асинхронные сессии[cite: 4]
│   ├── schemas/           # Pydantic v2 DTO (player, team, stats)[cite: 4]
│   ├── services/          # Бизнес-логика и изоляция I/O[cite: 4]
│   │   ├── base_stats_provider.py  # Абстрактный контракт провайдера[cite: 4]
│   │   ├── nba_api_adapter.py      # Адаптер nba_api с защитой от сбоев[cite: 4]
│   │   ├── cache_service.py        # Двухуровневый кэш (TTL 2-12ч + Permanent)[cite: 4]
│   │   └── player_search.py        # Нечеткий поиск игроков[cite: 4]
│   ├── handlers/          # Обработчики Aiogram: common.py, player.py, team.py[cite: 4]
│   ├── keyboards/         # Клавиатуры, пагинаторы и CallbackData[cite: 4]
│   ├── middlewares/       # Внедрение сессий базы данных[cite: 4]
│   ├── utils/             # Транслитерация, нормализация диакритики, конвертеры[cite: 4]
│   └── config.py          # Валидация переменных окружения[cite: 4]
├── scripts/               # Сидинг базы (seed_database.py)[cite: 4]
├── tests/                 # 89 тестов: unit (51), integration (12), e2e (26)[cite: 4]
├── nba_bot.db             # Локальная база SQLite (352 КБ)[cite: 4]
└── main.py                # Точка входа в приложение[cite: 4]
