"""Domain Registry and Knowledge Hub for Official NBA Analytics and Metrics."""
from typing import Final, Optional
from bot.schemas.glossary import MetricExplanationDTO

METRIC_GLOSSARY: Final[dict[str, MetricExplanationDTO]] = {
    "TS%": MetricExplanationDTO(
        code="TS%",
        title="True Shooting Percentage (Истинный процент попаданий)",
        formula="PTS / (2 * (FGA + 0.44 * FTA))",
        benchmark="Средний уровень лиги ~57-58%, элитный уровень >= 62%, выдающийся >= 65%",
        short_desc=(
            "Комплексная метрика эффективности бросков, учитывающая разную ценность "
            "двухочковых, трехочковых и штрафных бросков. Дает наиболее объективную оценку скоринга."
        ),
        era_note="Требуются очки и бросковые попытки; введение трёхочковой линии не является условием расчёта TS%.",
    ),
    "eFG%": MetricExplanationDTO(
        code="eFG%",
        title="Effective Field Goal Percentage (Эффективный процент с игры)",
        formula="(FGM + 0.5 * FG3M) / FGA",
        benchmark="Средний уровень лиги ~53-54%, элитный уровень >= 58%",
        short_desc=(
            "Корректирует стандартный процент попаданий с игры с учетом того, что трехочковый "
            "бросок приносит на 50% больше очков, чем двухочковый."
        ),
        era_note="Применяется с сезона 1979-80 после появления трехочковой дуги.",
    ),
    "GmSc": MetricExplanationDTO(
        code="GmSc",
        title="Hollinger Game Score (Рейтинг продуктивности Джона Холлинджера)",
        formula=(
            "PTS + 0.4*FGM - 0.7*FGA - 0.4*(FTA - FTM) + 0.7*OREB + 0.3*DREB "
            "+ STL + 0.7*AST + 0.7*BLK - 0.4*PF - TOV"
        ),
        benchmark="10.0 — средняя игра игрока ротации, 20.0 — отличная игра, 30.0+ — уровень суперзвезды",
        short_desc=(
            "Универсальный числовой эквивалент полезности игрока в конкретном матче или в среднем за сезон. "
            "Шкала откалибрована аналогично набранным очкам (20+ считается великолепным результатом)."
        ),
        era_note="Полный расчет доступен с сезона 1977-78 (фиксация потерь и раздельных подборов).",
    ),
    "AST/TOV": MetricExplanationDTO(
        code="AST/TOV",
        title="Assist to Turnover Ratio (Соотношение передач к потерям)",
        formula="AST / TOV",
        benchmark=">= 2.0 — надежный плеймейкер, >= 3.0 — элитный контроль мяча, ниже 1.5 — повышенный риск потерь",
        short_desc=(
            "Показывает надежность и аккуратность игрока при созидании и передачах мяча. "
            "Критически важный показатель для разыгрывающих и боллхэндлеров."
        ),
        era_note="Официально рассчитывается с сезона 1977-78 после начала учета потерь (TOV).",
    ),
    "3PAr": MetricExplanationDTO(
        code="3PAr",
        title="3-Point Attempt Rate (Частота трехочковых попыток)",
        formula="FG3A / FGA",
        benchmark="Средний уровень современной НБА ~40-42%, снайперы/шутеры >= 55-65%",
        short_desc=(
            "Доля всех бросков с игры, приходящаяся на трехочковые попытки. "
            "Отражает бросковый профиль и спейсинг игрока или команды."
        ),
        era_note="Показатель актуален с сезона 1979-80.",
    ),
    "FTr": MetricExplanationDTO(
        code="FTr",
        title="Free Throw Attempt Rate (Частота штрафных попыток)",
        formula="FTA / FGA",
        benchmark="Средний уровень ~24-26%, агрессивные слашеры и центровые >= 35-45%",
        short_desc=(
            "Отношение попыток штрафных бросков к броскам с игры. Отражает умение провоцировать фолы "
            "и зарабатывать легкие очки с линии штрафного броска."
        ),
        era_note="Доступен во всех сезонах НБА с 1946 года.",
    ),
    "Stocks": MetricExplanationDTO(
        code="Stocks",
        title="Stocks per Game (Перехваты + Блок-шоты за матч)",
        formula="STL + BLK",
        benchmark="1.5-2.0 — активный защитник, >= 3.0 — претендент на All-Defensive команду",
        short_desc=(
            "Суммарное количество разрушительных оборонительных действий игрока за матч. "
            "Позволяет комплексно оценить активность в защите периметра и краски."
        ),
        era_note="Официально регистрируется с сезона 1973-74.",
    ),
    "+/-": MetricExplanationDTO(
        code="+/-",
        title="Plus-Minus (+/- за матч)",
        formula="Сумма разницы набранных и пропущенных очков команды во время нахождения игрока на паркете / GP",
        benchmark="Положительный (+3...+7) — устойчивое преимущество, > +8.0 — доминирующий импакт",
        short_desc=(
            "Чистая разница очков команды при данном игроке на паркете. "
            "Отражает реальный суммарный баланс игры команды в его игровые минуты."
        ),
        era_note="Официально отслеживается с сезона 1996-97 (эра Play-by-Play данных).",
    ),
    "On/Off Diff": MetricExplanationDTO(
        code="On/Off Diff",
        title="On/Off Court Net Rating Differential (Дифференциал присутствия на паркете)",
        formula="On-Court Net Rating - Off-Court Net Rating",
        benchmark="> +5.0 — ключевой системообразующий игрок, > +10.0 — незаменимый лидер команды",
        short_desc=(
            "Разница в эффективности команды (на 100 владений), когда игрок находится на паркете "
            "по сравнению с отрезками, когда он сидит на скамейке запасных."
        ),
        era_note="Рассчитывается на базе Play-by-Play трекинга с сезона 1996-97.",
    ),
    "Pace": MetricExplanationDTO(
        code="Pace",
        title="Pace (Темп игры / Количество владений за 48 минут)",
        formula="48 * ((Tm Poss + Opp Poss) / (2 * (Tm MP / 5)))",
        benchmark="Современная норма ~98-101 владений, 1960-е годы ~125-130 владений, конец 1990-х ~90-92 владения",
        short_desc=(
            "Количество игровых владений, которое команда или матч генерирует за 48 минут чистого времени. "
            "Позволяет сопоставлять результативность команд и игроков из разных эпох."
        ),
        era_note="Оценка темпа применяется ко всем эпохам через формулы владения.",
    ),
    "ORTG/DRTG": MetricExplanationDTO(
        code="ORTG/DRTG",
        title="Offensive & Defensive Rating (Атакующий и защитный рейтинги)",
        formula="100 * (PTS / Possessions) и 100 * (Opp PTS / Opp Possessions)",
        benchmark="ORTG >= 118 — элитная атака; DRTG ≤ 110 — элитная оборона лиги",
        short_desc=(
            "Эффективность набора и пропуска очков в пересчете на 100 игровых владений. "
            "Исключает искажение статистики от быстрого или медленного темпа игры."
        ),
        era_note="Официальный расчет на базе расширенных протоколов доступен с 1973-1977 годов.",
    ),
}


# Every abbreviation displayed by player reports and comparisons is discoverable.
# Avoid universal player thresholds: competition, period and coverage matter.
_REPORT_METRICS = {
    "PTS": ("Очки", "Набранные очки; за матч — сумма / число участий"),
    "REB": ("Подборы", "OREB + DREB; за матч — сумма / число участий"),
    "AST": ("Результативные передачи", "Число передач, засчитанных результативными"),
    "STL": ("Перехваты", "Засчитанные перехваты мяча"),
    "BLK": ("Блок-шоты", "Засчитанные блокированные броски"),
    "TOV": ("Потери", "Число потерянных владений"),
    "FG%": ("Попадания с игры", "100 × FGM / FGA"),
    "3P%": ("Трёхочковые попадания", "100 × FG3M / FG3A"),
    "FT%": ("Штрафные попадания", "100 × FTM / FTA"),
    "OREB": ("Подборы в нападении", "Подборы после промаха атакующей команды"),
    "DREB": ("Подборы в защите", "Подборы после промаха соперника"),
    "PF": ("Персональные фолы", "Число засчитанных персональных фолов"),
    "USG%": ("Задействование игрока", "100 × (FGA + 0.44 × FTA + TOV) × (TmMP / 5) / (MP × (TmFGA + 0.44 × TmFTA + TmTOV))"),
    "PER": ("Player Efficiency Rating", "Источник нормализует вклад действий бокс-скора по минутам и темпу"),
    "ORB%": ("Доля подборов в нападении", "Оценка доли доступных подборов в нападении, взятых игроком"),
    "DRB%": ("Доля подборов в защите", "Оценка доли доступных подборов в защите, взятых игроком"),
    "TRB%": ("Доля всех подборов", "Оценка доли доступных подборов обоих типов"),
    "AST%": ("Доля результативных передач", "Оценка доли попаданий партнёров, которым ассистировал игрок"),
    "STL%": ("Доля перехватов", "Оценка перехватов относительно владений соперника"),
    "BLK%": ("Доля блок-шотов", "Оценка блоков относительно доступных двухочковых попыток соперника"),
    "TOV%": ("Доля потерь", "100 × TOV / (FGA + 0.44 × FTA + TOV)"),
    "OWS": ("Offensive Win Shares", "Оценённый источником вклад атакующей игры в победы"),
    "DWS": ("Defensive Win Shares", "Оценённый источником вклад защитной игры в победы"),
    "WS": ("Win Shares", "OWS + DWS"),
    "WS/48": ("Win Shares за 48 минут", "48 × WS / MP"),
    "OBPM": ("Offensive Box Plus/Minus", "Модельная оценка атаки по бокс-скору на 100 владений"),
    "DBPM": ("Defensive Box Plus/Minus", "Модельная оценка защиты по бокс-скору на 100 владений"),
    "BPM": ("Box Plus/Minus", "OBPM + DBPM; модель бокс-скора, не измеренный On/Off"),
    "VORP": ("Value Over Replacement Player", "Оценка вклада сверх уровня игрока замены с учётом игрового времени"),
}
for _code, (_title, _formula) in _REPORT_METRICS.items():
    METRIC_GLOSSARY[_code] = MetricExplanationDTO(
        code=_code, title=_title, formula=_formula,
        benchmark="Сравнивайте одинаковые периоды и сопоставимое покрытие; универсального порога нет.",
        short_desc=_title + ". Значение и доступность относятся к указанному периоду.",
        era_note="Отсутствующая метрика не считается нулём. Для производных показателей нужны все исходные компоненты.",
    )


def get_metric_explanation(code: str) -> Optional[MetricExplanationDTO]:
    """Retrieve detailed knowledge hub explanation for given metric code."""
    clean = (code or "").strip()
    if clean == "AST/TO":
        clean = "AST/TOV"
    if clean in ("ORTG_DRTG", "ortg_drtg"):
        return METRIC_GLOSSARY.get("ORTG/DRTG")
    # Direct match or case-insensitive search
    if clean in METRIC_GLOSSARY:
        return METRIC_GLOSSARY[clean]
    normalized_code = clean.upper()
    if normalized_code == "ORTG_DRTG":
        return METRIC_GLOSSARY.get("ORTG/DRTG")
    for key, dto in METRIC_GLOSSARY.items():
        if key.upper() == normalized_code:
            return dto
    return None


def get_all_explanations() -> list[MetricExplanationDTO]:
    """Return all available metric explanations from glossary registry."""
    return list(METRIC_GLOSSARY.values())
