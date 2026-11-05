"""Archive formatting; compatibility exports live in grid_formatter."""

from bot.schemas.archive import (
    AllStarConferenceRosterDTO,
    AllStarGameFormat,
    AllStarGameSummaryDTO,
    PlayoffsSeriesEntryDTO,
    SeasonDraftDTO,
    SeasonPlayoffsSummaryDTO,
)

_DRAFT_ORG_MAP: dict[str, str] = {
    "kentucky": "UK",
    "uconn": "UCN",
    "connecticut": "UCN",
    "duke": "DUK",
    "north carolina": "UNC",
    "g league ignite": "IGN",
    "ignite": "IGN",
    "france": "FRA",
    "australia": "AUS",
    "jl bourg": "FRA",
    "perth": "AUS",
    "purdue": "PUR",
    "colorado": "COL",
    "houston": "HOU",
    "georgetown": "GTN",
    "villanova": "NOVA",
    "syracuse": "SYR",
    "kansas": "KU",
    "marquette": "MQT",
    "rutgers": "RUT",
    "baylor": "BAY",
    "texas": "TEX",
    "byu": "BYU",
    "indiana": "IND",
    "michigan": "MICH",
    "alabama": "ALA",
    "creighton": "CRE",
    "usc": "USC",
}


def format_playoffs_summary_view(
    playoffs_summary: SeasonPlayoffsSummaryDTO,
    round_filter: str = "finals",
) -> str:
    """Render playoff series under one stage heading, grouped by recorded historic side."""
    from collections import OrderedDict

    from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
    from bot.presentation.playoff_stage import describe_stage, stage_title

    round_label = stage_title(round_filter, playoffs_summary.season)

    header_parts = [
        f"🏆 <b>СЕТКА ПЛЕЙ-ОФФ: СЕЗОН {playoffs_summary.season}</b>",
        f"📍 Раунд: <b>{round_label}</b>",
    ]
    if playoffs_summary.champion and playoffs_summary.champion != "TBD":
        champ = f"🥇 Чемпион: <b>{playoffs_summary.champion}</b>"
        if playoffs_summary.finals_score and playoffs_summary.finals_score != "TBD":
            champ += f" (Финал: {playoffs_summary.finals_score})"
        header_parts.append(champ)

    def _resolve_tri(team_str: str) -> str:
        clean = team_str.strip()
        if len(clean) == 3 and clean.isupper():
            return clean
        t_id = FranchiseLineageRegistry.get_team_id_by_name(clean)
        if t_id:
            ident = FranchiseLineageRegistry.get_team_identity(
                t_id, playoffs_summary.season
            )
            return str(ident.abbreviation)
        return clean[:3].upper()

    filtered_series = [
        s
        for s in playoffs_summary.series
        if round_filter == "all"
        or describe_stage(s.round_name, playoffs_summary.season).key == round_filter
    ]

    def classify(entry: PlayoffsSeriesEntryDTO) -> tuple[str, str, int]:
        descriptor = describe_stage(entry.round_name, playoffs_summary.season)
        return descriptor.title, descriptor.group, descriptor.order

    group_sections = []
    if round_filter in ("group", "all") and playoffs_summary.group_games:
        group_sections.append("<b>Круговой этап</b>")
        for group in dict.fromkeys(g.group for g in playoffs_summary.group_games):
            group_sections.append(f"<i>{group}</i>")
            game_lines = []
            for game in playoffs_summary.group_games:
                if game.group != group:
                    continue
                result = (
                    f"{game.score_1}–{game.score_2}"
                    if game.status == "played"
                    else "отменён"
                )
                game_lines.append(
                    f"{game.date[5:]} {game.team_1} {result} {game.team_2}"
                )
            group_sections.append("<pre>" + "\n".join(game_lines) + "</pre>")
    if not filtered_series and group_sections:
        return "\n".join(header_parts) + "\n\n" + "\n".join(group_sections)
    if not filtered_series:
        header_parts.append(
            f"\nℹ️ Данные официального протокола за сезон {playoffs_summary.season} находятся в архиве лиги."
        )
        table = [
            "┌──────────────────────────┐",
            f"│ {'Нет данных для раунда':^24} │",
            "└──────────────────────────┘",
        ]
        return "\n".join(header_parts) + "\n\n<pre>\n" + "\n".join(table) + "\n</pre>"

    stage_groups: OrderedDict[
        tuple[int, str], OrderedDict[str, list[tuple[int, PlayoffsSeriesEntryDTO]]]
    ] = OrderedDict()
    for original_index, entry in enumerate(filtered_series):
        stage, group, rank = classify(entry)
        stage_groups.setdefault((rank, stage), OrderedDict()).setdefault(
            group, []
        ).append((original_index, entry))

    sections = list(group_sections)
    for (rank, stage), groups in sorted(
        stage_groups.items(), key=lambda item: item[0][0]
    ):
        sections.append(f"<b>{stage}</b>")
        for group, entries in groups.items():
            if group:
                sections.append(f"<i>{group}</i>")
            table_lines = ["┌──────────────────────────┐"]
            for _, entry in entries:
                t1 = _resolve_tri(entry.team_1)
                t2 = _resolve_tri(entry.team_2)
                score = entry.score.strip()
                series_text = (
                    f"{t1} (Bye)"
                    if t2 == "BYE" or score.lower() == "bye"
                    else f"{t1}  {score}  {t2}"
                )
                table_lines.append(f"│ {series_text:^24} │")
            table_lines.append("└──────────────────────────┘")
            sections.append("<pre>\n" + "\n".join(table_lines) + "\n</pre>")

    return "\n".join(header_parts) + "\n\n" + "\n".join(sections)


def _resolve_draft_org(org: str) -> str:
    """Resolve college or overseas club name to recognizable 2-3 char code."""
    clean = str(org).strip()
    if not clean:
        return "---"
    if len(clean) <= 3:
        return clean.upper()
    lower = clean.lower()
    for k, v in _DRAFT_ORG_MAP.items():
        if k in lower:
            return v
    return clean[:3].upper()


def format_draft_page(
    draft: SeasonDraftDTO,
    round_num: int = 1,
    page: int = 1,
    per_page: int = 10,
) -> str:
    """Format draft table for a specific round and page within strict 28-character monospace grid."""
    round_picks = [p for p in draft.picks if (p.round_num or 0) == round_num]
    total_pages = max(1, (len(round_picks) + per_page - 1) // per_page)
    current_page = max(1, min(page, total_pages))

    start_idx = (current_page - 1) * per_page
    end_idx = start_idx + per_page
    page_picks = round_picks[start_idx:end_idx]

    league_label = draft.league or "NBA"
    round_label = f"Раунд {round_num}" if round_num else "Раунд не указан"
    title = f"🎓 <b>ДРАФТ {league_label} {draft.draft_year} ({round_label})</b>"
    if total_pages > 1:
        title += f" │ Стр. {current_page}/{total_pages}"

    table_lines = [
        "┌──────────────────────────┐",
        "│ #  ИГРОК        KOM  КОЛ │",
        "├──────────────────────────┤",
    ]

    if not page_picks:
        table_lines.append(f"│ {'Нет данных':^24} │")
    else:
        for p in page_picks:
            full_name = p.player_name.strip()
            if full_name.lower().startswith("pick #") or full_name.lower().startswith(
                "pick"
            ):
                short_name = full_name
            else:
                parts = full_name.split()
                if len(parts) >= 2 and "." not in parts[0]:
                    short_name = f"{parts[0][0]}.{parts[-1]}"
                else:
                    short_name = full_name
            short_name = short_name[:12]
            team_tri = (p.team_tri or "---")[:3].upper()
            org_str = _resolve_draft_org(p.organization or "")[:3]

            pick_label = (
                str(p.overall_pick)
                if p.overall_pick is not None
                else (str(p.round_pick) if p.round_pick is not None else "—")
            )
            row_line = (
                f"│ {pick_label:<2} {short_name:<12} {team_tri:<3}  {org_str:<3} │"
            )
            if len(row_line) > 28:
                row_line = row_line[:27] + "│"
            table_lines.append(row_line)

    table_lines.append("└──────────────────────────┘")

    return f"{title}\n\n<pre>\n" + "\n".join(table_lines) + "\n</pre>"


def format_all_star_summary_view(summary: AllStarGameSummaryDTO, season_id: str) -> str:
    """Format polymorphic NBA All-Star Game summary view for Telegram messages.

    Supports classic 2-team conference format, captain draft, and 3-team / 4-team tournament formats.
    Dynamically renders all participating teams (2, 3, or more), starters, reserves, injury notes,
    tournament bracket, and contest winners.
    """
    if getattr(summary, "status", "") == "asg_upcoming":
        return (
            f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"⏳ Матч Всех Звёзд сезона {season_id} ещё не состоялся. Составы будут объявлены лигой."
        )

    if getattr(summary, "status", "") == "asg_not_established":
        return (
            f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "ℹ️ <b>Исторический регламент NBA:</b>\n"
            "ℹ️ Матч Всех Звёзд не проводился: первый в истории All-Star Game состоялся в сезоне 1950–51 (2 марта 1951 г., Бостон)."
        )

    if getattr(summary, "status", "") == "unavailable":
        return (
            f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "ℹ️ В новой базе пока нет данных для этого сезона."
        )

    if (
        getattr(summary, "status", "") == "asg_cancelled_lockout"
        or summary.mvp_name == "None (Lockout)"
    ):
        return (
            f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "ℹ️ <b>Исторический регламент NBA:</b>\n"
            "⚠️ Матч Всех Звёзд сезона 1998–99 был отменен ассоциацией из-за локаута НБА."
        )

    format_label = {
        AllStarGameFormat.EAST_VS_WEST: "Классический формат (Восток vs Запад)",
        AllStarGameFormat.CAPTAINS_DRAFT: "Драфт капитанов (Captains Draft / Elam Ending)",
        AllStarGameFormat.TOURNAMENT_4_TEAMS: "Мини-турнир 4 команд (Semifinals + Final)",
        AllStarGameFormat.TOURNAMENT_3_TEAMS: "Круговой турнир 3 команд (Round-Robin) + Финал",
        AllStarGameFormat.UNKNOWN: "Формат ещё не подтверждён",
    }.get(summary.format_type, "All-Star Game")
    if season_id == "2025-26":
        format_label = "Круговой турнир 3 команд (Round-Robin) + Финал"
    elif season_id == "2024-25":
        format_label = "Мини-турнир 4 команд на выбывание до 40 очков"

    lines = [
        f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>",
        f"📋 <b>Формат:</b> {format_label}",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "🏀 <b>Итоговый счет:</b>",
        f"<b>{summary.team_1_name}</b> {summary.team_1_score if summary.team_1_score is not None else '—'} : {summary.team_2_score if summary.team_2_score is not None else '—'} <b>{summary.team_2_name}</b>",
        "",
        f"🏆 <b>MVP Матча Звезд:</b> {summary.mvp_name or 'Нет данных'}",
    ]

    # Tournament bracket block
    if getattr(summary, "tournament_bracket", None):
        lines.append(f"\n📊 <b>Сетка турнира:</b>\n{summary.tournament_bracket}")

    # Weekend contests block
    if getattr(summary, "contest_winners", None):
        lines.append(f"\n🏆 <b>Конкурсы уикенда:</b>\n{summary.contest_winners}")

    # Rosters: loop through all teams in rosters (whether 2, 3, or more)
    if summary.rosters:
        for team_name, roster in summary.rosters.items():
            lines.append(f"\n🌟 <b>Состав {team_name}:</b>")
            if isinstance(roster, AllStarConferenceRosterDTO) and (
                roster.starters
                or roster.reserves
                or roster.selections
                or getattr(roster, "injury_replacements", None)
            ):
                if roster.selections:
                    lines.append("👥 <b>Участники:</b>")
                    for p in roster.selections:
                        lines.append(f"• <b>{p.full_name}</b>")
                if roster.starters:
                    title = (
                        "⭐️ <b>Стартовая пятерка:</b>"
                        if roster.reserves
                        else "⭐️ <b>Состав:</b>"
                    )
                    lines.append(title)
                    for p in roster.starters:
                        pos_str = f" ({p.position})" if p.position else ""
                        pts_str = (
                            f" — {p.pts} PTS"
                            if (p.pts is not None and p.pts > 0)
                            else ""
                        )
                        lines.append(f"• <b>{p.full_name}</b>{pos_str}{pts_str}")
                if roster.reserves:
                    lines.append("🔄 <b>Резервисты:</b>")
                    for p in roster.reserves:
                        pos_str = f" ({p.position})" if p.position else ""
                        pts_str = (
                            f" — {p.pts} PTS"
                            if (p.pts is not None and p.pts > 0)
                            else ""
                        )
                        lines.append(f"• <b>{p.full_name}</b>{pos_str}{pts_str}")
                if getattr(roster, "injury_replacements", None):
                    lines.append("🚑 <b>Замена по травме:</b>")
                    for p in roster.injury_replacements:
                        pos_str = f" ({p.position})" if p.position else ""
                        pts_str = (
                            f" — {p.pts} PTS"
                            if (p.pts is not None and p.pts > 0)
                            else ""
                        )
                        lines.append(f"• <b>{p.full_name}</b>{pos_str}{pts_str}")
                if getattr(roster, "injury_notes", None):
                    lines.append(f"ℹ️ <i>{roster.injury_notes}</i>")
            elif isinstance(roster, list):
                for listed_player in roster:
                    lines.append(
                        f"• {getattr(listed_player, 'full_name', str(p))} ({getattr(listed_player, 'team_name', '')})"
                    )
    else:
        lines.append("\nℹ️ <i>В новой базе нет детального протокола этого матча.</i>")

    if getattr(summary, "injury_notes", None):
        lines.append(f"\n🩹 <b>Примечания о травмах:</b>\n{summary.injury_notes}")

    if summary.box_score:
        lines.append("\n📊 <b>Протокол матча (Box Score):</b>")
        for p in summary.box_score:
            three_pt_str = f" | {p.fg3m} 3PM" if (p.fg3m and p.fg3m > 0) else ""
            lines.append(
                f"• <b>{p.full_name}</b> ({p.team_name}): {p.pts} PTS • {p.reb} REB • {p.ast} AST{three_pt_str}"
            )

    return "\n".join(lines)
