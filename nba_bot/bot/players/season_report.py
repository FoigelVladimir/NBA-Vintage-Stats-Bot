"""Pure, typed season report sections: no storage or transport access."""

from collections.abc import Sequence
from html import escape

from bot.analytics.feature_extractor import FeatureExtractor
from bot.domain.metric_bands import metric_band
from bot.schemas.operations import current_season
from bot.schemas.stats import PlayerAdvancedStatsDTO, PlayerBioDTO, PlayerSeasonStatsDTO
from bot.schemas.team import TeamSeasonAppearanceDTO
from bot.schemas.missed_games import MissedGamesCount

SECTION_TITLES = (
    "Основное",
    "Броски и эффективность",
    "Роль и владения",
    "Влияние",
    "Команды и сезоны",
)


def display_number(
    value: float | int | None,
    percent: bool = False,
    fraction: bool = False,
    precision: int = 2,
) -> str:
    if value is None:
        return "—"
    number = float(value) * (100 if fraction else 1)
    rounded = round(number, precision)
    if rounded == 0:
        rounded = 0.0
    return f"{rounded:.{precision}f}".rstrip("0").rstrip(".") + ("%" if percent else "")


def season_sections(
    bio: PlayerBioDTO,
    season: PlayerSeasonStatsDTO | None,
    advanced: PlayerAdvancedStatsDTO | None,
    rows: Sequence[TeamSeasonAppearanceDTO],
    period: str,
    missed_games: MissedGamesCount | None = None,
) -> tuple[str, ...]:
    if advanced is not None and advanced.season not in (None, period):
        advanced = None
    metrics = FeatureExtractor.extract_available_metrics(season, advanced)
    bodies: list[list[str]] = [[] for _ in SECTION_TITLES]
    reference = advanced if advanced and advanced.benchmarks else season
    benchmarks = reference.benchmarks if reference else {}
    position = reference.season_position if reference else None
    missed_line = None
    if missed_games is not None:
        missed_line = f"• Пропущено матчей: <b>{missed_games.count}</b>"
        if period >= current_season():
            missed_line += f" (данные по {missed_games.through:%d.%m.%Y})"

    def add(
        section: int,
        label: str,
        value: float | int | None,
        *,
        percent: bool = False,
        fraction: bool = False,
    ) -> None:
        code = {
            "Матчи (GP)": "GP",
            "Минуты": "MIN",
            "Очки": "PTS",
            "Подборы": "REB",
            "Передачи": "AST",
            "Перехваты": "STL",
            "Блоки": "BLK",
            "Подборы в нападении": "OREB",
            "Подборы в защите": "DREB",
            "Фолы": "PF",
            "Потери за матч": "TOV",
        }.get(label, label)
        comparisons = benchmarks.get(code, {})
        suffix = ""
        if comparisons:
            suffix = (
                f" (лига: {display_number(comparisons.get('league'), percent, fraction)}; "
                f"{escape(position or 'позиция')}: {display_number(comparisons.get('position'), percent, fraction)})"
            )
        if value is not None:
            band_value = (
                float(value) * 100 if code == "USG%" and fraction else float(value)
            )
            # Archive percentage distributions use published 0..100 units.
            if advanced is not None and code in advanced.archive_metrics:
                band_value = float(value)
            band = metric_band(code, band_value, comparisons)
            if band:
                suffix += f" · {band}"
        bodies[section].append(
            f"• {escape(label)}: <b>{display_number(value, percent, fraction, 3 if label == 'WS/48' else 2)}</b>{suffix}"
        )

    if season is not None:
        add(0, "Матчи (GP)", season.gp)
        if missed_line is not None:
            bodies[0].append(missed_line)
        for field, label in (
            ("min_per_game", "Минуты"),
            ("pts_per_game", "Очки"),
            ("reb_per_game", "Подборы"),
            ("ast_per_game", "Передачи"),
            ("stl_per_game", "Перехваты"),
            ("blk_per_game", "Блоки"),
            ("oreb_per_game", "Подборы в нападении"),
            ("dreb_per_game", "Подборы в защите"),
            ("pf_per_game", "Фолы"),
        ):
            value = getattr(season, field)
            add(0, label, value if isinstance(value, (float, int)) else None)
        for field, label in (("fg_pct", "FG%"), ("fg3_pct", "3PT%"), ("ft_pct", "FT%")):
            value = getattr(season, field)
            add(
                1,
                label,
                value if isinstance(value, (float, int)) else None,
                percent=True,
                fraction=True,
            )
        for field, label in (
            ("fgm_per_game", "FGM"),
            ("fga_per_game", "FGA"),
            ("fg3m_per_game", "3PM"),
            ("fg3a_per_game", "3PA"),
            ("ftm_per_game", "FTM"),
            ("fta_per_game", "FTA"),
        ):
            value = getattr(season, field)
            add(1, label, value if isinstance(value, (float, int)) else None)
        add(2, "Потери за матч", season.tov_per_game)
    else:
        bodies[0].append(
            "Подтверждённые полные показатели сезона отсутствуют. Участие по клубам доступно в разделе «Команды и сезоны»."
        )
        if missed_line is not None:
            bodies[0].append(missed_line)
    for section, label, field, pct in (
        (1, "TS%", "true_shooting_pct", True),
        (1, "eFG%", "effective_fg_pct", True),
        (1, "3PAr", "three_point_attempt_rate", True),
        (1, "FTr", "free_throw_attempt_rate", True),
        (2, "USG%", "usage_pct", True),
        (2, "AST/TOV", "ast_to_tov_ratio", False),
        (2, "GmSc", "game_score", False),
        (2, "Stocks", "stocks_per_game", False),
        (3, "± за матч", "plus_minus_per_game", False),
        (3, "On-Court Net Rating", "on_court_net_rating", False),
        (3, "Off-Court Net Rating", "off_court_net_rating", False),
        (3, "On/Off Differential", "on_off_differential", False),
    ):
        value = getattr(metrics, field)
        add(
            section,
            label,
            value if isinstance(value, (float, int)) else None,
            percent=pct,
            fraction=pct,
        )
    if advanced:
        for label, value, percent in (
            ("PIE", advanced.pie_pct, True),
            ("Offensive Rating", advanced.off_rating, False),
            ("Defensive Rating", advanced.def_rating, False),
            ("Net Rating", advanced.net_rating, False),
        ):
            if value is not None:
                add(3, label, value, percent=percent)
        for code, value in advanced.archive_metrics.items():
            section = 2 if code.endswith("%") else 3
            if code == "PER":
                section = 1
            add(section, code, value, percent=code.endswith("%"))
    for row in rows:
        shooting = ""
        if row.fgm is not None and row.fga is not None and row.fga > 0:
            shooting += f" · FG {display_number(row.fgm / row.fga, True, True, 1)}"
        if row.ftm is not None and row.fta is not None and row.fta > 0:
            shooting += f" · FT {display_number(row.ftm / row.fta, True, True, 1)}"
        bodies[4].append(
            f"• {escape(row.team_tri)}: {row.games_played} игр · {display_number(row.points)} очков{shooting}"
        )
    if rows and len({row.team_id for row in rows}) == len(rows) and all(row.points is not None for row in rows):
        bodies[4].append(f"Очки за перечисленные команды: {display_number(sum(row.points or 0 for row in rows))}.")
    if not rows:
        splits = getattr(season, "splits", ()) if season is not None else ()
        if splits:
            for split in splits:
                bodies[4].append(
                    f"• {escape(split.team_abbreviation)}: {split.games_played} игр"
                )
        else:
            teams = tuple(getattr(season, "traded_teams", ()) or ()) if season is not None else ()
            abbreviation = getattr(season, "team_abbreviation", None) if season is not None else None
            if teams:
                bodies[4].append("• Команды сезона: " + ", ".join(escape(team) for team in teams))
            elif abbreviation and abbreviation not in {"TOT", "NBA", "—"}:
                gp = getattr(season, "gp", None)
                games = f": {gp} игр" if gp is not None else ""
                bodies[4].append(f"• {escape(abbreviation)}{games}")
            else:
                bodies[4].append("Сведения о командах за этот сезон пока недоступны.")
    bodies[4].append("Регулярный сезон. «—» означает, что показатель недоступен.")
    explanations = (
        "Показатели за матч, кроме GP — числа сыгранных матчей. Оценка относится к отдельному показателю, а не к игроку целиком; границы — 25-й и 75-й перцентили среди квалифицированных игроков этого сезона. Лига и позиция — сезонные ориентиры сравнения; средние за матч взвешены по GP, бросковые проценты — по попыткам, Advanced — по минутам; WS и VORP — среднее по игрокам.",
        "Проценты рассчитываются из попаданий и попыток. TS% учитывает штрафные, eFG% — ценность трёхочковых. 3PAr и FTr — отношения числа попыток.",
        "USG% — оценка доли завершённых владений; AST/TOV — передачи на потерю; GmSc — продуктивность по бокс-скору; Stocks — перехваты и блоки за матч.",
        "On/Off сравнивает командный результат с игроком и без него. Ratings — очки на 100 владений. PIE — доля учтённых действий матча. BPM — модель по бокс-скору; WS — вклад в победы; VORP — вклад относительно замены. Это разные показатели.",
        "Команды, за которые игрок выступал в выбранном сезоне. Числа рядом с клубом относятся к игре за этот клуб.",
    )
    return tuple(
        f"📊 <b>{escape(bio.name)} · Сезон {escape(period)}</b>\n<b>{title}</b>\n\n"
        + explanation
        + "\n\n"
        + "\n".join(body)
        for title, explanation, body in zip(
            SECTION_TITLES, explanations, bodies, strict=True
        )
    )
